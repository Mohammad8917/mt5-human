"""Tests for Tesseract-based image text recognition.

Responsibility: Verify OCR extraction, confidence filtering, and failure handling.
Dependencies: PIL; mt5_human.contracts.observations; mt5_human.desktop.desktop_state; mt5_human.desktop.window_manager; mt5_human.vision.coordinate_mapper; mt5_human.vision.image_preprocessor; mt5_human.vision.text_recognition; pathlib; pytesseract; pytesseract.pytesseract; pytest
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from pathlib import Path

import pytesseract
import pytest
from PIL import Image, ImageDraw, ImageFont
from pytesseract.pytesseract import TesseractNotFoundError

from mt5_human.contracts.observations import Observation
from mt5_human.desktop.desktop_state import DesktopState
from mt5_human.desktop.window_manager import WindowInfo
from mt5_human.vision.coordinate_mapper import CoordinateMapper
from mt5_human.vision.image_preprocessor import ImagePreprocessor
from mt5_human.vision.text_recognition import (
    OCRConfigurationError,
    OCREngineUnavailableError,
    OCRExecutionError,
    OCRInputError,
    OCRResultError,
    TextRecognition,
)


def _require_tesseract(language: str) -> None:
    """Skip integration tests when the required local OCR engine is unavailable."""
    try:
        languages = pytesseract.get_languages(config="")
    except (TesseractNotFoundError, OSError) as error:
        pytest.skip(f"Tesseract is unavailable: {error}")
    if language not in languages:
        pytest.skip(f"Tesseract language data is unavailable: {language}")


def _font_path() -> Path:
    """Find a commonly installed font suitable for generated OCR fixtures."""
    candidates = (
        Path("C:/Windows/Fonts/tahoma.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf"),
        Path("/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    pytest.skip("No suitable TrueType font is installed")


def _make_text_image(
    path: Path,
    text: str,
    *,
    size: int = 100,
    rtl: bool = False,
) -> Path:
    """Create a high-contrast image fixture using a system TrueType font."""
    image = Image.new("RGB", (1800, 360), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(str(_font_path()), size=size)
    if rtl:
        draw.text(
            (1750, 70),
            text,
            fill="black",
            font=font,
            direction="rtl",
            language="fa",
            anchor="rt",
        )
    else:
        draw.text((30, 45), text, fill="black", font=font)
    image.save(path)
    return path


def test_ocr_success(tmp_path: Path) -> None:
    """A simple English image produces recognized text and positive confidence."""
    _require_tesseract("eng")
    image_path = _make_text_image(tmp_path / "english.png", "TEST")
    result = TextRecognition().extract_text(image_path, lang="eng")

    assert isinstance(result, Observation)
    assert result.confidence > 0.0
    assert "TEST" in " ".join(result.data["texts"]).upper()


def test_ocr_nonexistent_file(tmp_path: Path) -> None:
    """A missing image is reported as an input failure."""
    with pytest.raises(OCRInputError, match="valid image"):
        TextRecognition().extract_text(tmp_path / "missing.png")


def test_ocr_empty_image(tmp_path: Path) -> None:
    """A blank image returns no recognized words and zero confidence."""
    _require_tesseract("eng")
    image_path = tmp_path / "blank.png"
    Image.new("RGB", (800, 300), "white").save(image_path)

    result = TextRecognition().extract_text(image_path, lang="eng")

    assert result.confidence == 0.0
    assert result.data["texts"] == []
    assert result.data["raw_count"] == 0


def test_uniform_image_skips_tesseract(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Uniform images are rejected before OCR can hallucinate tokens."""
    image_path = tmp_path / "uniform.png"
    Image.new("RGB", (800, 300), "white").save(image_path)

    def unexpected_ocr(*args: object, **kwargs: object) -> dict[str, list[str]]:
        del args, kwargs
        raise AssertionError("Tesseract must not run on a uniform image")

    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        unexpected_ocr,
    )

    result = TextRecognition().extract_text(image_path, lang="eng")

    assert result.confidence == 0.0
    assert result.data == {"status": "success_without_text", "texts": [], "raw_count": 0}


def test_confidence_threshold_filters(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only words meeting the normalized confidence threshold are returned."""
    image_path = tmp_path / "threshold.png"
    fixture = Image.new("RGB", (100, 50), "white")
    ImageDraw.Draw(fixture).point((10, 10), fill="black")
    fixture.save(image_path)

    def fake_image_to_data(
        image: Image.Image,
        *,
        lang: str,
        config: str,
        output_type: object,
    ) -> dict[str, list[str]]:
        del image, lang, config, output_type
        return {"text": ["LOW", "HIGH", ""], "conf": ["20", "90", "-1"]}

    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        fake_image_to_data,
    )

    result = TextRecognition().extract_text(
        image_path,
        confidence_threshold=0.8,
        lang="eng",
    )

    assert result.data["texts"] == ["HIGH"]
    assert result.data["raw_count"] == 2
    assert result.confidence == pytest.approx(0.9)


def test_ocr_retries_raw_line_segmentation_when_first_pass_is_empty(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An empty page-segmentation pass retries using raw-line segmentation."""
    image_path = tmp_path / "fallback.png"
    fixture = Image.new("RGB", (100, 50), "white")
    ImageDraw.Draw(fixture).point((10, 10), fill="black")
    fixture.save(image_path)
    configs: list[str] = []

    def fake_image_to_data(
        image: Image.Image,
        *,
        lang: str,
        config: str,
        output_type: object,
    ) -> dict[str, list[str]]:
        del image, lang, output_type
        configs.append(config)
        if config.endswith("--psm 6"):
            return {"text": [], "conf": []}
        return {"text": ["فارسی"], "conf": ["85"]}

    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        fake_image_to_data,
    )

    result = TextRecognition().extract_text(
        image_path,
        confidence_threshold=0.1,
        lang="fas",
    )

    assert configs == ["--oem 1 --psm 6", "--oem 1 --psm 13"]
    assert result.data["texts"] == ["فارسی"]
    assert result.data["raw_count"] == 1
    assert result.confidence == pytest.approx(0.85)


def test_observation_source_set(tmp_path: Path) -> None:
    """The observation source identifies the OCR image filename."""
    image_path = tmp_path / "terminal.png"
    Image.new("RGB", (100, 50), "white").save(image_path)

    result = TextRecognition().extract_text(image_path)

    assert result.source == "ocr:terminal.png"


def test_observation_data_structure(tmp_path: Path) -> None:
    """The observation data contains recognized texts and the raw token count."""
    image_path = tmp_path / "structure.png"
    Image.new("RGB", (100, 50), "white").save(image_path)

    result = TextRecognition().extract_text(image_path)

    assert set(result.data) == {"status", "texts", "raw_count"}
    assert isinstance(result.data["texts"], list)
    assert isinstance(result.data["raw_count"], int)


def test_ocr_persian_language(tmp_path: Path) -> None:
    """Persian OCR uses the real Tesseract fas language model."""
    _require_tesseract("fas")
    image_path = _make_text_image(
        tmp_path / "persian.png",
        "سلام دنیا این یک آزمون متن فارسی است",
        size=100,
        rtl=True,
    )

    result = TextRecognition().extract_text(
        image_path,
        confidence_threshold=0.1,
        lang="fas",
    )

    assert result.confidence > 0.0
    assert result.data["texts"]


def test_ocr_success_with_text_has_explicit_status(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image_path = tmp_path / "text-result.png"
    fixture = Image.new("RGB", (100, 50), "white")
    ImageDraw.Draw(fixture).point((10, 10), fill="black")
    fixture.save(image_path)
    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        lambda *args, **kwargs: {
            "text": ["EURUSD"],
            "conf": ["95"],
        },
    )

    result = TextRecognition().extract_text(image_path, lang="eng")

    assert result.data["status"] == "success_with_text"
    assert result.data["texts"] == ["EURUSD"]
    assert result.confidence == pytest.approx(0.95)


def test_ocr_engine_success_without_text_has_explicit_status(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image_path = tmp_path / "no-text-result.png"
    fixture = Image.new("RGB", (100, 50), "white")
    ImageDraw.Draw(fixture).point((10, 10), fill="black")
    fixture.save(image_path)
    calls = 0

    def no_text(*args, **kwargs):
        nonlocal calls
        calls += 1
        return {"text": [], "conf": []}

    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        no_text,
    )
    result = TextRecognition().extract_text(image_path, lang="eng")

    assert calls == 2
    assert result.data["status"] == "success_without_text"
    assert result.data["texts"] == []


def test_ocr_rejects_geometry_outside_source_image(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image_path = tmp_path / "invalid-geometry.png"
    fixture = Image.new("RGB", (20, 20), "white")
    ImageDraw.Draw(fixture).point((2, 2), fill="black")
    fixture.save(image_path)
    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        lambda *args, **kwargs: {
            "text": ["EURUSD"],
            "conf": ["95"],
            "left": [19],
            "top": [0],
            "width": [2],
            "height": [1],
        },
    )
    with pytest.raises(OCRResultError, match="outside the source image"):
        TextRecognition().extract_text(image_path, lang="eng")


def test_invalid_confidence_threshold_returns_failure(tmp_path: Path) -> None:
    """Invalid OCR settings raise a typed configuration error."""
    image_path = tmp_path / "invalid-threshold.png"
    Image.new("RGB", (100, 50), "white").save(image_path)
    with pytest.raises(OCRConfigurationError, match="confidence_threshold"):
        TextRecognition().extract_text(image_path, confidence_threshold=1.5)


@pytest.mark.parametrize("threshold", [float("nan"), float("inf"), -0.01, 1.01, True])
def test_ocr_rejects_invalid_confidence_boundaries(threshold: object) -> None:
    with pytest.raises(OCRConfigurationError, match="confidence_threshold"):
        TextRecognition().extract_text(Path("unused.png"), confidence_threshold=threshold)  # type: ignore[arg-type]


@pytest.mark.parametrize("lang", ["", "   ", None, 1])
def test_ocr_rejects_invalid_language_before_opening_image(lang: object) -> None:
    with pytest.raises(OCRConfigurationError, match="lang"):
        TextRecognition().extract_text(Path("unused.png"), lang=lang)  # type: ignore[arg-type]


def test_ocr_rejects_corrupt_image(tmp_path: Path) -> None:
    image_path = tmp_path / "corrupt.png"
    image_path.write_bytes(b"not an image")
    with pytest.raises(OCRInputError, match="valid image"):
        TextRecognition().extract_text(image_path)


def test_ocr_reports_unavailable_engine(tmp_path: Path, monkeypatch) -> None:
    image_path = tmp_path / "engine.png"
    image = Image.new("RGB", (30, 20), "white")
    ImageDraw.Draw(image).point((2, 2), fill="black")
    image.save(image_path)
    from pytesseract.pytesseract import TesseractNotFoundError
    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        lambda *args, **kwargs: (_ for _ in ()).throw(TesseractNotFoundError()),
    )
    with pytest.raises(OCREngineUnavailableError):
        TextRecognition().extract_text(image_path)


def test_ocr_reports_engine_execution_failure(tmp_path: Path, monkeypatch) -> None:
    image_path = tmp_path / "execution.png"
    image = Image.new("RGB", (30, 20), "white")
    ImageDraw.Draw(image).point((2, 2), fill="black")
    image.save(image_path)
    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("engine crash")),
    )
    with pytest.raises(OCRExecutionError, match="processing failed"):
        TextRecognition().extract_text(image_path)


def test_ocr_rejects_invalid_engine_output(tmp_path: Path, monkeypatch) -> None:
    image_path = tmp_path / "output.png"
    image = Image.new("RGB", (30, 20), "white")
    ImageDraw.Draw(image).point((2, 2), fill="black")
    image.save(image_path)
    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        lambda *args, **kwargs: {"text": ["EURUSD"], "conf": []},
    )
    with pytest.raises(OCRResultError, match="lengths must match"):
        TextRecognition().extract_text(image_path)

def test_tesseract_path_is_configurable(monkeypatch: pytest.MonkeyPatch) -> None:
    """An explicit executable path is passed to pytesseract configuration."""
    monkeypatch.setattr(pytesseract.pytesseract, "tesseract_cmd", "tesseract")

    recognizer = TextRecognition(Path("tools") / "tesseract.exe")

    assert recognizer.tesseract_cmd == str(Path("tools") / "tesseract.exe")
    assert pytesseract.pytesseract.tesseract_cmd == recognizer.tesseract_cmd


def test_to_grayscale() -> None:
    """A color image is returned as an independent grayscale image."""
    image = Image.new("RGB", (2, 1))
    image.putdata([(255, 0, 0), (0, 255, 0)])

    result = ImagePreprocessor().to_grayscale(image)

    assert result.mode == "L"
    assert result.size == image.size


def test_enhance_contrast() -> None:
    """Contrast enhancement increases the distance from the midpoint."""
    image = Image.new("L", (2, 1))
    image.putdata([100, 150])

    result = ImagePreprocessor().enhance_contrast(image)

    assert result.getpixel((0, 0)) < 100
    assert result.getpixel((1, 0)) > 150


def test_binarize() -> None:
    """Thresholding maps grayscale pixels to black or white."""
    image = Image.new("L", (3, 1))
    image.putdata([20, 128, 220])

    result = ImagePreprocessor().binarize(image)

    assert result.mode == "L"
    assert list(result.get_flattened_data()) == [0, 255, 255]


def test_original_image_unchanged() -> None:
    """All preprocessing operations leave the caller's image untouched."""
    image = Image.new("RGB", (2, 1))
    image.putdata([(20, 40, 60), (180, 200, 220)])
    original_pixels = list(image.get_flattened_data())
    preprocessor = ImagePreprocessor()

    preprocessor.to_grayscale(image)
    preprocessor.enhance_contrast(image)
    preprocessor.binarize(image)

    assert image.mode == "RGB"
    assert list(image.get_flattened_data()) == original_pixels


def test_preprocessor_init() -> None:
    """The preprocessor can be constructed without configuration."""
    assert isinstance(ImagePreprocessor(), ImagePreprocessor)


def test_preprocessor_accepts_image_path(tmp_path: Path) -> None:
    """A path input is opened safely and returned as a processed image."""
    image_path = tmp_path / "source.png"
    Image.new("RGB", (2, 1), "red").save(image_path)

    result = ImagePreprocessor().to_grayscale(image_path)

    assert result.mode == "L"
    assert result.size == (2, 1)


def test_screen_to_image() -> None:
    """Screen points are translated to coordinates relative to the window."""
    window = WindowInfo(
        title="MetaTrader 5",
        left=100,
        top=200,
        width=800,
        height=600,
    )

    assert CoordinateMapper().screen_to_image(150, 275, window) == (50, 75)


def test_image_to_screen() -> None:
    """Window-relative image points are translated to screen coordinates."""
    window = WindowInfo(
        title="MetaTrader 5",
        left=100,
        top=200,
        width=800,
        height=600,
    )

    assert CoordinateMapper().image_to_screen(50, 75, window) == (150, 275)


def test_coordinate_mapper_round_trip() -> None:
    """Mapping to image space and back preserves the original screen point."""
    window = WindowInfo(
        title="MetaTrader 5",
        left=100,
        top=200,
        width=800,
        height=600,
    )
    mapper = CoordinateMapper()
    screen_point = (437, 519)

    image_point = mapper.screen_to_image(*screen_point, window)

    assert mapper.image_to_screen(*image_point, window) == screen_point


def test_coordinate_mapper_accepts_desktop_state_snapshot() -> None:
    """Desktop snapshots reuse their validated MT5 window geometry."""
    window = WindowInfo("MetaTrader 5", 100, 200, 800, 600)
    desktop = DesktopState(1920, 1080, window_info=window)

    assert CoordinateMapper().screen_to_image(150, 275, desktop) == (50, 75)


def test_coordinate_mapper_rejects_desktop_state_without_window() -> None:
    desktop = DesktopState(1920, 1080)

    with pytest.raises(ValueError, match="does not contain MT5 window metadata"):
        CoordinateMapper().screen_to_image(10, 10, desktop)


def test_coordinate_mapper_rejects_points_outside_window_and_image() -> None:
    """Coordinate conversion cannot silently produce invalid pixel positions."""
    window = WindowInfo("MetaTrader 5", 100, 200, 800, 600)
    mapper = CoordinateMapper()

    with pytest.raises(ValueError, match="screen_x is outside"):
        mapper.screen_to_image(900, 200, window)
    with pytest.raises(ValueError, match="image_y is outside"):
        mapper.image_to_screen(10, 600, window)


def test_coordinate_mapper_rejects_boolean_coordinates() -> None:
    """Boolean values are not accepted as integer pixel coordinates."""
    window = WindowInfo("MetaTrader 5", 100, 200, 800, 600)

    with pytest.raises(TypeError, match="screen_x must be an integer"):
        CoordinateMapper().screen_to_image(True, 200, window)


def test_coordinate_mapper_clamps_scaled_last_pixel() -> None:
    """Rounding at a scaled edge never returns an index past the image."""
    window = WindowInfo("MetaTrader 5", 0, 0, 800, 600)

    assert CoordinateMapper().screen_to_image(
        799, 599, window, image_size=(400, 300)
    ) == (399, 299)


def test_coordinate_mapper_init() -> None:
    """The coordinate mapper can be constructed without configuration."""
    assert isinstance(CoordinateMapper(), CoordinateMapper)


def test_coordinate_mapper_scales_between_window_and_image_dimensions() -> None:
    """Different screenshot dimensions are mapped proportionally."""
    window = WindowInfo("MetaTrader 5", 100, 200, 1600, 900, dpi_scale=1.5)
    mapper = CoordinateMapper()

    assert mapper.screen_to_image(900, 650, window, image_size=(800, 450)) == (400, 225)
    assert mapper.image_to_screen(400, 225, window, image_size=(800, 450)) == (900, 650)


def test_coordinate_mapper_rejects_invalid_image_dimensions() -> None:
    """Zero-sized screenshot dimensions cannot be used for coordinate mapping."""
    window = WindowInfo("MetaTrader 5", 100, 200, 800, 600)

    with pytest.raises(ValueError, match="image dimensions must be positive"):
        CoordinateMapper().screen_to_image(100, 200, window, image_size=(0, 600))



def test_ocr_preprocesses_image_before_calling_tesseract(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """OCR receives a grayscale image while the original evidence stays intact."""
    image_path = tmp_path / "preprocessed.png"
    fixture = Image.new("RGB", (100, 50), "white")
    ImageDraw.Draw(fixture).point((10, 10), fill="black")
    fixture.save(image_path)
    received_modes: list[str] = []

    def fake_image_to_data(
        image: Image.Image,
        *,
        lang: str,
        config: str,
        output_type: object,
    ) -> dict[str, list[str]]:
        del lang, config, output_type
        received_modes.append(image.mode)
        return {"text": ["XAUUSD"], "conf": ["95"]}

    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        fake_image_to_data,
    )

    result = TextRecognition().extract_text(
        image_path,
        confidence_threshold=0.5,
        lang="eng",
    )

    assert received_modes == ["L"]
    assert result.data["texts"] == ["XAUUSD"]
    with Image.open(image_path) as original:
        assert original.mode == "RGB"


def test_ocr_engine_failure_is_not_reported_as_empty_success(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Tesseract execution failures propagate as explicit OCR failures."""
    image_path = tmp_path / "engine-failure.png"
    fixture = Image.new("RGB", (100, 50), "white")
    ImageDraw.Draw(fixture).point((10, 10), fill="black")
    fixture.save(image_path)

    def fail_ocr(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise TesseractNotFoundError()

    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        fail_ocr,
    )

    with pytest.raises(OCREngineUnavailableError, match="Tesseract executable is not available"):
        TextRecognition().extract_text(image_path, lang="eng")



def test_preprocessor_rejects_unsupported_input_type() -> None:
    """Preprocessing accepts only PIL images and pathlib paths."""
    with pytest.raises(TypeError, match="PIL Image or pathlib.Path"):
        ImagePreprocessor().to_grayscale("not-an-image")  # type: ignore[arg-type]


def test_preprocessor_logs_and_reraises_unreadable_path(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An unreadable image path is logged and its I/O error is preserved."""
    missing_path = tmp_path / "missing.png"

    with pytest.raises(OSError):
        ImagePreprocessor().to_grayscale(missing_path)

    assert "Unable to read image" in caplog.text


@pytest.mark.parametrize("threshold", [True, 1.5, "128"])
def test_binarize_rejects_non_integer_threshold(threshold: object) -> None:
    """Boolean and non-integer thresholds are rejected rather than coerced."""
    image = Image.new("L", (1, 1), 128)

    with pytest.raises(TypeError, match="threshold must be an integer"):
        ImagePreprocessor().binarize(image, threshold=threshold)  # type: ignore[arg-type]


@pytest.mark.parametrize("threshold", [-1, 256])
def test_binarize_rejects_threshold_outside_pixel_range(
    threshold: int,
) -> None:
    """Thresholds outside the 8-bit grayscale range are rejected."""
    image = Image.new("L", (1, 1), 128)

    with pytest.raises(ValueError, match="between 0 and 255"):
        ImagePreprocessor().binarize(image, threshold=threshold)


@pytest.mark.parametrize(
    ("threshold", "expected"),
    [(0, [255, 255]), (255, [0, 255])],
)
def test_binarize_accepts_boundary_thresholds(
    threshold: int,
    expected: list[int],
) -> None:
    """The minimum and maximum valid thresholds preserve defined semantics."""
    image = Image.new("L", (2, 1))
    image.putdata([0, 255])

    result = ImagePreprocessor().binarize(image, threshold=threshold)

    assert list(result.get_flattened_data()) == expected


@pytest.mark.parametrize("language", [None, "", "   "])
def test_ocr_rejects_invalid_language_configuration(
    tmp_path: Path,
    language: object,
) -> None:
    """Invalid language settings raise before OCR or image decoding."""
    image_path = tmp_path / "invalid-language.png"
    Image.new("RGB", (20, 20), "white").save(image_path)
    with pytest.raises(OCRConfigurationError, match="lang"):
        TextRecognition().extract_text(
            image_path,
            lang=language,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("raw_confidence", [None, "not-a-number"])
def test_ocr_skips_tokens_with_unparseable_confidence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    raw_confidence: object,
) -> None:
    """Malformed confidence values are rejected as invalid OCR output."""
    image_path = tmp_path / "invalid-confidence.png"
    fixture = Image.new("RGB", (100, 50), "white")
    ImageDraw.Draw(fixture).point((10, 10), fill="black")
    fixture.save(image_path)

    def fake_image_to_data(
        image: Image.Image,
        *,
        lang: str,
        config: str,
        output_type: object,
    ) -> dict[str, list[object]]:
        del image, lang, config, output_type
        return {"text": ["INVALID"], "conf": [raw_confidence]}

    monkeypatch.setattr(
        "mt5_human.vision.text_recognition.pytesseract.image_to_data",
        fake_image_to_data,
    )
    with pytest.raises(OCRResultError, match="confidence values must be numeric"):
        TextRecognition().extract_text(
            image_path,
            confidence_threshold=0.5,
            lang="eng",
        )


@pytest.mark.parametrize(
    "image_size",
    [(True, 300), (400, "300")],
)
def test_coordinate_mapper_rejects_non_integer_image_dimensions(
    image_size: tuple[object, object],
) -> None:
    window = WindowInfo("MetaTrader 5", 100, 200, 800, 600)

    with pytest.raises(TypeError, match="image dimensions must be integers"):
        CoordinateMapper().screen_to_image(
            100, 200, window, image_size=image_size  # type: ignore[arg-type]
        )


def test_coordinate_mapper_rejects_non_positive_window_dimensions() -> None:
    window = WindowInfo("MetaTrader 5", 100, 200, 0, 600)

    with pytest.raises(ValueError, match="window dimensions must be positive"):
        CoordinateMapper().screen_to_image(100, 200, window)


def test_coordinate_mapper_rejects_boolean_image_coordinates() -> None:
    window = WindowInfo("MetaTrader 5", 100, 200, 800, 600)

    with pytest.raises(TypeError, match="image_x must be an integer"):
        CoordinateMapper().image_to_screen(True, 0, window)


def test_coordinate_mapper_rejects_image_x_outside_image() -> None:
    window = WindowInfo("MetaTrader 5", 100, 200, 800, 600)

    with pytest.raises(ValueError, match="image_x is outside"):
        CoordinateMapper().image_to_screen(800, 0, window)

def test_coordinate_mapper_rejects_non_integer_screen_y() -> None:
    window = WindowInfo("MetaTrader 5", 100, 200, 800, 600)

    with pytest.raises(TypeError, match="screen_y must be an integer"):
        CoordinateMapper().screen_to_image(100, "200", window)  # type: ignore[arg-type]


def test_coordinate_mapper_rejects_screen_y_outside_window() -> None:
    window = WindowInfo("MetaTrader 5", 100, 200, 800, 600)

    with pytest.raises(ValueError, match="screen_y is outside"):
        CoordinateMapper().screen_to_image(100, 800, window)


def test_image_rect_to_screen_preserves_scaled_region_bounds() -> None:
    """Image rectangles map to physical pixels without losing thin edge coverage."""
    window = WindowInfo(
        title="MetaTrader 5",
        left=-1600,
        top=100,
        width=1600,
        height=900,
        dpi_scale=1.5,
    )

    assert CoordinateMapper().image_rect_to_screen(
        (100, 50, 200, 100),
        window,
        image_size=(800, 450),
    ) == (-1400, 200, 400, 200)


def test_image_rect_to_screen_rejects_out_of_image_regions() -> None:
    """A malformed OCR region cannot map outside the captured image."""
    window = WindowInfo("MetaTrader 5", 0, 0, 800, 600)

    with pytest.raises(ValueError, match="outside the image bounds"):
        CoordinateMapper().image_rect_to_screen(
            (790, 590, 20, 20),
            window,
        )


def test_image_rect_to_screen_rejects_boolean_geometry() -> None:
    """Boolean values are not accepted as image rectangle coordinates."""
    window = WindowInfo("MetaTrader 5", 0, 0, 800, 600)

    with pytest.raises(TypeError, match="left must be an integer"):
        CoordinateMapper().image_rect_to_screen(
            (True, 0, 10, 10),  # type: ignore[arg-type]
            window,
        )


def test_coordinate_mapper_rejects_window_outside_desktop_snapshot() -> None:
    """A desktop snapshot cannot authorize coordinates for another window."""
    window = WindowInfo("MetaTrader 5", 1800, 900, 800, 600)
    desktop = DesktopState(1920, 1080, window_info=window)

    with pytest.raises(ValueError, match="outside the desktop bounds"):
        CoordinateMapper().screen_to_image(1800, 900, desktop)
