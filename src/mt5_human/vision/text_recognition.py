"""Extract text from images with Tesseract OCR.

Responsibility: Perform optical character recognition on image files only.
Dependencies: PIL; logging; mt5_human.contracts.observations; mt5_human.vision.image_preprocessor; pathlib; pytesseract; pytesseract.pytesseract
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import logging
from pathlib import Path

import pytesseract  # type: ignore[import-untyped]
from PIL import Image, ImageChops
from pytesseract import Output
from pytesseract.pytesseract import (  # type: ignore[import-untyped]
    TesseractError,
    TesseractNotFoundError,
)

from mt5_human.contracts.observations import Observation
from mt5_human.vision.image_preprocessor import ImagePreprocessor

logger = logging.getLogger(__name__)


class OCRExecutionError(RuntimeError):
    """Raised when the OCR engine cannot complete a recognition request."""


class TextRecognition:
    """Extract recognized text and confidence values from an image."""

    def __init__(
        self,
        tesseract_cmd: str | Path | None = None,
        *,
        binarization_threshold: int | None = None,
    ) -> None:
        """Configure Tesseract and an optional grayscale binarization stage.

        pytesseract exposes the executable path as module-level configuration.
        Supplying a path therefore updates that shared setting. Binarization is
        disabled by default because thresholding can remove useful chart detail.
        """
        if binarization_threshold is not None:
            if isinstance(binarization_threshold, bool) or not isinstance(
                binarization_threshold, int
            ):
                raise TypeError("binarization_threshold must be an integer or None")
            if not 0 <= binarization_threshold <= 255:
                raise ValueError("binarization_threshold must be between 0 and 255")
        self._binarization_threshold = binarization_threshold
        self.tesseract_cmd = (
            str(Path(tesseract_cmd)) if tesseract_cmd is not None else None
        )
        self._preprocessor = ImagePreprocessor()
        if self.tesseract_cmd is not None:
            pytesseract.pytesseract.tesseract_cmd = self.tesseract_cmd

    def extract_text(
        self,
        image_path: Path,
        confidence_threshold: float = 0.5,
        lang: str = "fas+eng",
    ) -> Observation:
        """Return recognized words meeting the requested confidence threshold."""
        path = Path(image_path)
        source = f"ocr:{path.name}"

        try:
            if (
                isinstance(confidence_threshold, bool)
                or not isinstance(confidence_threshold, (int, float))
                or not 0.0 <= confidence_threshold <= 1.0
            ):
                raise ValueError(
                    "confidence_threshold must be between 0.0 and 1.0"
                )
            if not isinstance(lang, str) or not lang.strip():
                raise ValueError("lang must be a non-empty language code")

            with Image.open(path) as source_image:
                image = source_image.convert("RGB")

            # A uniform image contains no visual information to recognize.
            # Check this before OCR so aggressive segmentation modes cannot
            # turn blank backgrounds into hallucinated low-confidence tokens.
            background = Image.new("RGB", image.size, image.getpixel((0, 0)))
            if ImageChops.difference(image, background).getbbox() is None:
                return Observation(
                    source=source,
                    confidence=0.0,
                    data={"texts": [], "raw_count": 0},
                )

            # Keep original evidence untouched; preprocess only the in-memory OCR image.
            image = self._preprocessor.enhance_contrast(
                self._preprocessor.to_grayscale(image)
            )
            if self._binarization_threshold is not None:
                image = self._preprocessor.binarize(
                    image,
                    threshold=self._binarization_threshold,
                )

            # PSM 6 is suitable for normal multi-line terminal regions.
            # Some single-line RTL text (notably Persian) is not segmented
            # by that mode at all. Retry with PSM 13 only when segmentation
            # returns no non-empty tokens; do not discard valid first-pass OCR.
            result = pytesseract.image_to_data(
                image,
                lang=lang,
                config="--oem 1 --psm 6",
                output_type=Output.DICT,
            )
            raw_texts = result.get("text", [])
            raw_confidences = result.get("conf", [])

            if not any(str(token).strip() for token in raw_texts):
                result = pytesseract.image_to_data(
                    image,
                    lang=lang,
                    config="--oem 1 --psm 13",
                    output_type=Output.DICT,
                )
                raw_texts = result.get("text", [])
                raw_confidences = result.get("conf", [])

            texts: list[str] = []
            accepted_confidences: list[float] = []
            word_boxes: list[dict[str, object]] = []
            raw_count = 0
            box_fields = ("left", "top", "width", "height")
            has_geometry = all(
                field in result and len(result[field]) == len(raw_texts)
                for field in box_fields
            )

            for index, (raw_text, raw_confidence) in enumerate(
                zip(raw_texts, raw_confidences, strict=False)
            ):
                text = str(raw_text).strip()
                if not text:
                    continue

                raw_count += 1
                try:
                    confidence = float(raw_confidence) / 100.0
                except (TypeError, ValueError):
                    continue

                if confidence >= confidence_threshold and confidence >= 0.0:
                    normalized_confidence = min(confidence, 1.0)
                    texts.append(text)
                    accepted_confidences.append(normalized_confidence)

                    if has_geometry:
                        try:
                            left, top, width, height = (
                                int(result[field][index]) for field in box_fields
                            )
                        except (TypeError, ValueError, IndexError):
                            continue
                        if (
                            left >= 0
                            and top >= 0
                            and width > 0
                            and height > 0
                            and left + width <= image.width
                            and top + height <= image.height
                        ):
                            word_boxes.append(
                                {
                                    "text": text,
                                    "confidence": normalized_confidence,
                                    "bbox": [left, top, width, height],
                                }
                            )

            confidence = (
                sum(accepted_confidences) / len(accepted_confidences)
                if accepted_confidences
                else 0.0
            )
            observation_data: dict[str, object] = {
                "texts": texts,
                "raw_count": raw_count,
            }
            if has_geometry:
                observation_data["image_size"] = [image.width, image.height]
                observation_data["word_boxes"] = word_boxes

            return Observation(
                source=source,
                confidence=confidence,
                data=observation_data,
            )
        except (TesseractError, TesseractNotFoundError) as error:
            logger.exception("OCR engine failed for %s", path)
            raise OCRExecutionError(
                f"OCR engine could not process image: {path.name}"
            ) from error
        except (OSError, ValueError, TypeError) as error:
            logger.error("Unable to prepare OCR input %s: %s", path, error)
            return Observation(
                source=source,
                confidence=0.0,
                data={"texts": [], "raw_count": 0},
            )
