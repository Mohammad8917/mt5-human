"""Extract text from images with Tesseract OCR.

Responsibility: Perform optical character recognition on image files only.
Dependencies: PIL; logging; mt5_human.contracts.observations; mt5_human.vision.image_preprocessor; pathlib; pytesseract; pytesseract.pytesseract; math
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


class OCRConfigurationError(ValueError):
    """Raised when OCR options are invalid before image processing begins."""


class OCRInputError(ValueError):
    """Raised when the requested image cannot be opened or decoded."""


class OCRExecutionError(RuntimeError):
    """Raised when the OCR engine cannot complete a recognition request."""


class OCREngineUnavailableError(OCRExecutionError):
    """Raised when the Tesseract executable cannot be found."""


class OCRResultError(OCRExecutionError):
    """Raised when Tesseract returns an invalid response structure."""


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
        """Return OCR output or raise a typed error; never disguise failures as empty text."""
        from math import isfinite

        if (
            isinstance(confidence_threshold, bool)
            or not isinstance(confidence_threshold, (int, float))
            or not isfinite(confidence_threshold)
            or not 0.0 <= confidence_threshold <= 1.0
        ):
            raise OCRConfigurationError(
                "confidence_threshold must be a finite number between 0.0 and 1.0"
            )
        if not isinstance(lang, str) or not lang.strip():
            raise OCRConfigurationError("lang must be a non-empty language code")

        try:
            path = Path(image_path)
        except (TypeError, ValueError) as error:
            raise OCRInputError("image_path must identify a readable image") from error
        source = f"ocr:{path.name}"

        try:
            with Image.open(path) as source_image:
                image = source_image.convert("RGB")
        except (OSError, ValueError) as error:
            raise OCRInputError(f"Unable to open a valid image: {path}") from error

        # A uniform image is a successful recognition with no text, not a failure.
        background = Image.new("RGB", image.size, image.getpixel((0, 0)))
        if ImageChops.difference(image, background).getbbox() is None:
            return Observation(
                source=source,
                confidence=0.0,
                data={"status": "success_without_text", "texts": [], "raw_count": 0},
            )

        try:
            image = self._preprocessor.enhance_contrast(
                self._preprocessor.to_grayscale(image)
            )
            if self._binarization_threshold is not None:
                image = self._preprocessor.binarize(
                    image,
                    threshold=self._binarization_threshold,
                )

            result = pytesseract.image_to_data(
                image,
                lang=lang,
                config="--oem 1 --psm 6",
                output_type=Output.DICT,
            )
            raw_texts, raw_confidences = self._validate_result(result)
            if not any(str(token).strip() for token in raw_texts):
                result = pytesseract.image_to_data(
                    image,
                    lang=lang,
                    config="--oem 1 --psm 13",
                    output_type=Output.DICT,
                )
                raw_texts, raw_confidences = self._validate_result(result)
        except TesseractNotFoundError as error:
            logger.exception("Tesseract executable is unavailable for %s", path)
            raise OCREngineUnavailableError(
                "Tesseract executable is not available"
            ) from error
        except TesseractError as error:
            logger.exception("Tesseract failed for %s", path)
            raise OCRExecutionError(
                f"OCR engine could not process image: {path.name}"
            ) from error
        except OCRResultError:
            raise
        except Exception as error:
            logger.exception("OCR processing failed for %s", path)
            raise OCRExecutionError(
                f"OCR processing failed for image: {path.name}"
            ) from error

        texts: list[str] = []
        accepted_confidences: list[float] = []
        word_boxes: list[dict[str, object]] = []
        raw_count = 0
        box_fields = ("left", "top", "width", "height")
        has_geometry = all(field in result for field in box_fields)

        for index, (raw_text, raw_confidence) in enumerate(
            zip(raw_texts, raw_confidences, strict=True)
        ):
            text = str(raw_text).strip()
            if not text:
                continue
            raw_count += 1
            if isinstance(raw_confidence, bool) or not isinstance(
                raw_confidence, (str, int, float)
            ):
                raise OCRResultError(
                    "OCR confidence values must be strings or real numbers"
                )
            try:
                confidence = float(raw_confidence) / 100.0
            except ValueError as error:
                raise OCRResultError("OCR confidence values must be numeric") from error
            if not isfinite(confidence):
                raise OCRResultError("OCR confidence values must be finite")

            if confidence >= confidence_threshold and confidence >= 0.0:
                normalized_confidence = min(confidence, 1.0)
                texts.append(text)
                accepted_confidences.append(normalized_confidence)

                if has_geometry:
                    try:
                        left, top, width, height = (
                            int(result[field][index]) for field in box_fields
                        )
                    except (TypeError, ValueError, IndexError) as error:
                        raise OCRResultError("OCR geometry values must be integers") from error
                    if (
                        left < 0
                        or top < 0
                        or width <= 0
                        or height <= 0
                        or left + width > image.width
                        or top + height > image.height
                    ):
                        raise OCRResultError("OCR geometry is outside the source image")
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
            "status": "success_with_text" if texts else "success_without_text",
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

    @staticmethod
    def _validate_result(result: object) -> tuple[list[object], list[object]]:
        """Validate the Tesseract response shape before interpreting its values."""
        if not isinstance(result, dict):
            raise OCRResultError("OCR output must be a dictionary")
        raw_texts = result.get("text")
        raw_confidences = result.get("conf")
        if not isinstance(raw_texts, (list, tuple)) or not isinstance(
            raw_confidences, (list, tuple)
        ):
            raise OCRResultError("OCR output must contain text and confidence sequences")
        if len(raw_texts) != len(raw_confidences):
            raise OCRResultError("OCR text and confidence lengths must match")
        geometry_fields = ("left", "top", "width", "height")
        present_geometry = [field in result for field in geometry_fields]
        if any(present_geometry) and not all(present_geometry):
            raise OCRResultError("OCR output contains incomplete geometry fields")
        if all(present_geometry):
            for field in geometry_fields:
                values = result[field]
                if not isinstance(values, (list, tuple)) or len(values) != len(raw_texts):
                    raise OCRResultError("OCR geometry lengths must match text length")
        return list(raw_texts), list(raw_confidences)
