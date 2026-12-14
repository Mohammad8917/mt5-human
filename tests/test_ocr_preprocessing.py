"""Tests for optional OCR binarization wiring.

Responsibility: Verify threshold configuration reaches the OCR preprocessing stage.
Dependencies: PIL; mt5_human.core.observation_pipeline; mt5_human.vision.image_preprocessor; mt5_human.vision.text_recognition; pathlib; pytest
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from mt5_human.core.observation_pipeline import ObservationPipeline
from mt5_human.vision.image_preprocessor import ImagePreprocessor
from mt5_human.vision.text_recognition import TextRecognition


def test_configured_binarization_runs_before_tesseract(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image_path = tmp_path / "binarized.png"
    fixture = Image.new("RGB", (40, 20), "white")
    ImageDraw.Draw(fixture).rectangle((5, 5, 15, 15), fill="black")
    fixture.save(image_path)

    thresholds: list[int] = []
    original_binarize = ImagePreprocessor.binarize

    def track_binarize(
        self: ImagePreprocessor,
        image: Image.Image | Path,
        threshold: int = 128,
    ) -> Image.Image:
        thresholds.append(threshold)
        return original_binarize(self, image, threshold)

    def fake_image_to_data(
        image: Image.Image,
        *,
        lang: str,
        config: str,
        output_type: object,
    ) -> dict[str, list[str]]:
        del lang, config, output_type
        assert set(image.get_flattened_data()) <= {0, 255}
        return {"text": ["XAUUSD"], "conf": ["95"]}

    monkeypatch.setattr(ImagePreprocessor, "binarize", track_binarize)
    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        fake_image_to_data,
    )

    result = TextRecognition(binarization_threshold=137).extract_text(
        image_path,
        confidence_threshold=0.5,
        lang="eng",
    )

    assert thresholds == [137]
    assert result.data["texts"] == ["XAUUSD"]


def test_binarization_is_disabled_by_default(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image_path = tmp_path / "grayscale.png"
    fixture = Image.new("RGB", (40, 20), "white")
    ImageDraw.Draw(fixture).rectangle((5, 5, 15, 15), fill=(120, 130, 140))
    fixture.save(image_path)

    def unexpected_binarize(*args: object, **kwargs: object) -> Image.Image:
        del args, kwargs
        raise AssertionError("Binarization must remain opt-in")

    monkeypatch.setattr(ImagePreprocessor, "binarize", unexpected_binarize)
    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        lambda *args, **kwargs: {"text": ["XAUUSD"], "conf": ["95"]},
    )

    result = TextRecognition().extract_text(image_path, lang="eng")

    assert result.data["texts"] == ["XAUUSD"]


@pytest.mark.parametrize("threshold", [True, 1.5, "128"])
def test_text_recognition_rejects_non_integer_binarization_threshold(
    threshold: object,
) -> None:
    with pytest.raises(
        TypeError,
        match="binarization_threshold must be an integer or None",
    ):
        TextRecognition(binarization_threshold=threshold)  # type: ignore[arg-type]


@pytest.mark.parametrize("threshold", [-1, 256])
def test_text_recognition_rejects_out_of_range_binarization_threshold(
    threshold: int,
) -> None:
    with pytest.raises(
        ValueError,
        match="binarization_threshold must be between 0 and 255",
    ):
        TextRecognition(binarization_threshold=threshold)


def test_pipeline_rejects_invalid_binarization_threshold() -> None:
    with pytest.raises(ValueError, match="between 0 and 255"):
        ObservationPipeline(binarization_threshold=256)


def test_ocr_retains_valid_word_boxes_and_image_dimensions(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image_path = tmp_path / "word-boxes.png"
    fixture = Image.new("RGB", (100, 50), "white")
    ImageDraw.Draw(fixture).rectangle((5, 5, 15, 15), fill="black")
    fixture.save(image_path)

    def fake_image_to_data(
        image: Image.Image,
        *,
        lang: str,
        config: str,
        output_type: object,
    ) -> dict[str, list[str]]:
        del lang, config, output_type
        assert image.size == (100, 50)
        return {
            "text": ["XAUUSD"],
            "conf": ["95"],
            "left": ["10"],
            "top": ["8"],
            "width": ["40"],
            "height": ["12"],
        }

    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        fake_image_to_data,
    )

    result = TextRecognition().extract_text(
        image_path,
        confidence_threshold=0.5,
        lang="eng",
    )

    assert result.data["texts"] == ["XAUUSD"]
    assert result.data["status"] == "success_with_text"
    assert result.data["image_size"] == [100, 50]
    assert result.data["word_boxes"] == [
        {
            "text": "XAUUSD",
            "confidence": 0.95,
            "bbox": [10, 8, 40, 12],
        }
    ]
