"""Integration tests for the visual observation pipeline.

Responsibility: Verify captured-image processing and persistence across components.
Version: v1.00
Python: 3.13.17+
"""

from pathlib import Path

from mt5_human.contracts.observations import Observation
from mt5_human.storage import database
from mt5_human.storage.analysis_repository import AnalysisRepository
from mt5_human.storage.observation_repository import ObservationRepository
from mt5_human.storage.screenshot_repository import ScreenshotRepository
from mt5_human.core.observation_pipeline import ObservationPipeline


def test_pipeline_processes_and_persists_image_end_to_end(
    tmp_path: Path, monkeypatch
) -> None:
    image_path = tmp_path / "mt5.png"
    image_path.write_bytes(b"fake-image-content")
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "pipeline.db")

    pipeline = ObservationPipeline()
    ocr_result = Observation(
        source="ocr:mt5.png",
        confidence=0.91,
        data={"texts": ["Metagold-Server", "XAUUSD", "M5"]},
    )
    pipeline._text_recognition.extract_text = lambda path: ocr_result

    report = pipeline.process(image_path)

    assert len(report.observations) == 2
    assert report.observations[0] == ocr_result
    assert report.observations[1].data["symbol"] == "XAUUSD"
    assert report.observations[1].data["timeframe"] == "M5"
    assert report.evidence is not None
    assert report.evidence.image_path == image_path
    assert report.evidence.integrity_hash is not None
    assert report.evidence.integrity_hash.startswith("sha256:")
    assert "no trading recommendation" in report.conclusion

    stored_observations = ObservationRepository().get_all()
    stored_evidence = ScreenshotRepository().get_all()
    stored_reports = AnalysisRepository().get_all()
    assert stored_observations == list(report.observations)
    assert stored_evidence == [report.evidence]
    assert stored_reports == [report]


def test_pipeline_rejects_missing_image(tmp_path: Path) -> None:
    pipeline = ObservationPipeline()

    missing_path = tmp_path / "missing.png"
    try:
        pipeline.process(missing_path)
    except FileNotFoundError as error:
        assert error.filename is None or str(missing_path) in str(error)
    else:
        raise AssertionError("Missing image must be rejected")


def test_pipeline_does_not_persist_when_image_is_missing(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "pipeline.db")
    pipeline = ObservationPipeline()

    try:
        pipeline.process(tmp_path / "missing.png")
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("Missing image must be rejected")

    assert ObservationRepository().get_all() == []
    assert ScreenshotRepository().get_all() == []
    assert AnalysisRepository().get_all() == []
