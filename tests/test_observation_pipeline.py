"""Integration tests for the visual observation pipeline.

Responsibility: Verify captured-image processing and persistence across components.
Dependencies: mt5_human.contracts.observations; mt5_human.core.observation_pipeline; mt5_human.desktop.window_manager; mt5_human.storage; mt5_human.storage.analysis_repository; mt5_human.storage.observation_repository; mt5_human.storage.screenshot_repository; pathlib; pytest; sqlite3
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import sqlite3
from pathlib import Path

import pytest

from mt5_human.contracts.observations import Observation
from mt5_human.core.observation_pipeline import ObservationPipeline
from mt5_human.desktop.window_manager import WindowInfo
from mt5_human.storage import database
from mt5_human.storage.analysis_repository import AnalysisRepository
from mt5_human.storage.observation_repository import ObservationRepository
from mt5_human.storage.screenshot_repository import ScreenshotRepository


def test_pipeline_extracts_chart_labels_from_verified_window_title(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image_path = tmp_path / "mt5-window-title.png"
    image_path.write_bytes(b"fake-image-content")
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "window-title.db")
    ocr_result = Observation(
        source="ocr:mt5-window-title.png",
        confidence=0.0,
        data={"texts": ["Metagold-Server", "Demo Account", "Hedge"]},
    )

    class FakeTextRecognition:
        def extract_text(
            self,
            path: Path,
            confidence_threshold: float,
            lang: str,
        ) -> Observation:
            assert path == image_path
            return ocr_result

    window = WindowInfo(
        title=(
            "89084716 - Metagold-Server: Demo Account - Hedge - "
            "Metagold LLC - [XAUUSD.,M5]"
        ),
        left=0,
        top=0,
        width=1280,
        height=720,
    )
    pipeline = ObservationPipeline(
        text_recognition=FakeTextRecognition(),  # type: ignore[arg-type]
    )

    report = pipeline.process(image_path, window_info=window)
    chart_observation = report.observations[1]

    assert chart_observation.data["symbol"] == "XAUUSD"
    assert chart_observation.data["timeframe"] == "M5"
    assert chart_observation.data["symbol_source"] == "window_title"
    assert chart_observation.data["timeframe_source"] == "window_title"
    assert "no trading recommendation" in report.conclusion


def test_pipeline_processes_and_persists_image_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    image_path = tmp_path / "mt5.png"
    image_path.write_bytes(b"fake-image-content")
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "pipeline.db")
    ocr_result = Observation(
        source="ocr:mt5.png",
        confidence=0.91,
        data={"texts": ["Metagold-Server", "XAUUSD", "M5"]},
    )

    class FakeTextRecognition:
        def extract_text(
            self,
            path: Path,
            confidence_threshold: float,
            lang: str,
        ) -> Observation:
            assert path == image_path
            assert confidence_threshold == 0.5
            assert lang == "fas+eng"
            return ocr_result

    pipeline = ObservationPipeline(text_recognition=FakeTextRecognition())  # type: ignore[arg-type]
    report = pipeline.process(image_path)

    assert len(report.observations) == 2
    assert report.observations[0] == ocr_result
    assert report.observations[1].data["symbol"] == "XAUUSD"
    assert report.observations[1].data["timeframe"] == "M5"
    assert report.evidence is not None
    assert report.evidence.image_path == image_path
    assert report.evidence.integrity_hash is not None
    assert report.evidence.integrity_hash.startswith("sha256:")
    assert report.evidence_id is not None
    assert "no trading recommendation" in report.conclusion

    stored_observations = ObservationRepository().get_all()
    stored_evidence = ScreenshotRepository().get_all()
    stored_reports = AnalysisRepository().get_all()
    assert stored_observations == list(report.observations)
    assert stored_evidence == [report.evidence]
    assert stored_reports == [report]



@pytest.mark.parametrize(
    "failure_stage",
    ["screenshot", "observation_first", "observation_second", "report"],
)
def test_pipeline_rolls_back_every_persisted_record_after_stage_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure_stage: str,
) -> None:
    image_path = tmp_path / "rollback.png"
    image_path.write_bytes(b"fake-image-content")
    database_path = tmp_path / "rollback.db"
    monkeypatch.setattr(database, "DATABASE_PATH", database_path)

    # Initialize the schema before injecting a failure so independent reads can
    # verify all three persisted tables after the transaction has rolled back.
    ObservationRepository().get_all()
    ScreenshotRepository().get_all()
    AnalysisRepository().get_all()

    ocr_result = Observation(source="ocr:rollback.png", data={"texts": ["XAUUSD"]})

    class FakeTextRecognition:
        def extract_text(self, path: Path, confidence_threshold: float, lang: str) -> Observation:
            return ocr_result

    class FailingScreenshotRepository(ScreenshotRepository):
        def save(self, evidence, *, connection=None) -> int:
            record_id = super().save(evidence, connection=connection)
            if failure_stage == "screenshot":
                raise RuntimeError("injected screenshot failure")
            return record_id

    class FailingObservationRepository(ObservationRepository):
        def __init__(self) -> None:
            self.calls = 0

        def save(self, obs, *, connection=None) -> int:
            record_id = super().save(obs, connection=connection)
            self.calls += 1
            if failure_stage == "observation_first" and self.calls == 1:
                raise RuntimeError("injected first observation failure")
            if failure_stage == "observation_second" and self.calls == 2:
                raise RuntimeError("injected second observation failure")
            return record_id

    class FailingAnalysisRepository(AnalysisRepository):
        def save(self, report, *, connection=None) -> int:
            record_id = super().save(report, connection=connection)
            if failure_stage == "report":
                raise RuntimeError("injected report failure")
            return record_id

    pipeline = ObservationPipeline(
        text_recognition=FakeTextRecognition(),  # type: ignore[arg-type]
        screenshot_repository=FailingScreenshotRepository(),
        observation_repository=FailingObservationRepository(),
        analysis_repository=FailingAnalysisRepository(),
    )
    with pytest.raises(RuntimeError, match="injected"):
        pipeline.process(image_path)

    with sqlite3.connect(database_path) as independent:
        counts = {
            table: independent.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("screenshot_evidence", "observations", "analysis_reports")
        }
    assert counts == {
        "screenshot_evidence": 0,
        "observations": 0,
        "analysis_reports": 0,
    }


def test_pipeline_rolls_back_all_tables_when_commit_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image_path = tmp_path / "commit-failure.png"
    image_path.write_bytes(b"fake-image-content")
    database_path = tmp_path / "commit-failure.db"
    monkeypatch.setattr(database, "DATABASE_PATH", database_path)
    ObservationRepository().get_all()
    ScreenshotRepository().get_all()
    AnalysisRepository().get_all()

    ocr_result = Observation(source="ocr:commit-failure.png", data={"texts": ["XAUUSD"]})

    class FakeTextRecognition:
        def extract_text(self, path: Path, confidence_threshold: float, lang: str) -> Observation:
            return ocr_result

    real_get_connection = database.get_connection

    class CommitFailingConnection:
        def __init__(self, connection: sqlite3.Connection) -> None:
            self._connection = connection

        def __getattr__(self, name: str):
            return getattr(self._connection, name)

        def commit(self) -> None:
            raise sqlite3.OperationalError("injected commit failure")

        def rollback(self) -> None:
            self._connection.rollback()

        def close(self) -> None:
            self._connection.close()

    monkeypatch.setattr(
        database,
        "get_connection",
        lambda: CommitFailingConnection(real_get_connection()),  # type: ignore[arg-type]
    )
    pipeline = ObservationPipeline(text_recognition=FakeTextRecognition())  # type: ignore[arg-type]
    with pytest.raises(database.TransactionCommitError, match="could not commit"):
        pipeline.process(image_path)

    with sqlite3.connect(database_path) as independent:
        counts = [
            independent.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("screenshot_evidence", "observations", "analysis_reports")
        ]
    assert counts == [0, 0, 0]


def test_pipeline_rejects_missing_image(tmp_path: Path) -> None:
    pipeline = ObservationPipeline()
    missing_path = tmp_path / "missing.png"

    with pytest.raises(FileNotFoundError):
        pipeline.process(missing_path)


def test_pipeline_does_not_persist_when_image_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "pipeline.db")
    pipeline = ObservationPipeline()

    with pytest.raises(FileNotFoundError):
        pipeline.process(tmp_path / "missing.png")

    assert ObservationRepository().get_all() == []
    assert ScreenshotRepository().get_all() == []
    assert AnalysisRepository().get_all() == []


@pytest.mark.parametrize(
    ("language", "threshold"),
    [("", 0.5), ("fas+eng", -0.1), ("fas+eng", 1.1), ("fas+eng", True)],
)
def test_pipeline_rejects_invalid_ocr_settings(
    language: str, threshold: float
) -> None:
    with pytest.raises(ValueError):
        ObservationPipeline(
            ocr_language=language,
            confidence_threshold=threshold,
        )

@pytest.mark.parametrize(
    ("texts", "expected_conclusion"),
    [
        (
            ["XAUUSD"],
            "Partial chart labels detected: symbol=XAUUSD, timeframe=unknown.",
        ),
        (
            ["M5"],
            "Partial chart labels detected: symbol=unknown, timeframe=M5.",
        ),
        (
            ["MT5", "THE"],
            "Chart symbol and timeframe could not be identified confidently.",
        ),
    ],
)
def test_pipeline_reports_partial_or_missing_chart_labels(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    texts: list[str],
    expected_conclusion: str,
) -> None:
    image_path = tmp_path / "mt5.png"
    image_path.write_bytes(b"fake-image-content")
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "pipeline.db")
    ocr_result = Observation(
        source="ocr:mt5.png",
        confidence=0.9,
        data={"texts": texts},
    )

    class FakeTextRecognition:
        def extract_text(
            self,
            path: Path,
            confidence_threshold: float,
            lang: str,
        ) -> Observation:
            return ocr_result

    pipeline = ObservationPipeline(text_recognition=FakeTextRecognition())  # type: ignore[arg-type]
    report = pipeline.process(image_path)

    assert report.conclusion.startswith(expected_conclusion)
    assert len(report.observations) == 2
    assert AnalysisRepository().get_all() == [report]



def test_pipeline_maps_ocr_word_boxes_to_physical_screen_coordinates(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image_path = tmp_path / "mt5.png"
    image_path.write_bytes(b"fake-image-content")
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "mapped-pipeline.db")
    window = WindowInfo(
        title="MetaTrader 5",
        left=-1600,
        top=100,
        width=1600,
        height=900,
        dpi_scale=1.5,
    )

    class FakeTextRecognition:
        def extract_text(
            self,
            path: Path,
            confidence_threshold: float,
            lang: str,
        ) -> Observation:
            assert path == image_path
            return Observation(
                source="ocr:mt5.png",
                confidence=0.95,
                data={
                    "texts": ["XAUUSD"],
                    "raw_count": 1,
                    "image_size": [800, 450],
                    "word_boxes": [
                        {
                            "text": "XAUUSD",
                            "confidence": 0.95,
                            "bbox": [100, 50, 200, 100],
                        }
                    ],
                },
            )

    pipeline = ObservationPipeline(
        text_recognition=FakeTextRecognition()  # type: ignore[arg-type]
    )
    report = pipeline.process(image_path, window_info=window)

    ocr_observation = report.observations[0]
    assert ocr_observation.data["screen_coordinate_space"] == "physical_pixels"
    assert ocr_observation.data["screen_boxes"] == [
        {
            "text": "XAUUSD",
            "confidence": 0.95,
            "bbox": [100, 50, 200, 100],
            "screen_bbox": [-1400, 200, 400, 200],
        }
    ]
    assert ObservationRepository().get_all() == list(report.observations)


def test_pipeline_keeps_ocr_observation_when_window_geometry_is_not_supplied(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image_path = tmp_path / "mt5.png"
    image_path.write_bytes(b"fake-image-content")
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "unmapped-pipeline.db")
    ocr_result = Observation(
        source="ocr:mt5.png",
        data={
            "texts": ["XAUUSD"],
            "raw_count": 1,
            "image_size": [800, 450],
            "word_boxes": [
                {"text": "XAUUSD", "confidence": 0.95, "bbox": [10, 10, 40, 12]}
            ],
        },
    )

    class FakeTextRecognition:
        def extract_text(
            self,
            path: Path,
            confidence_threshold: float,
            lang: str,
        ) -> Observation:
            return ocr_result

    report = ObservationPipeline(
        text_recognition=FakeTextRecognition()  # type: ignore[arg-type]
    ).process(image_path)

    assert report.observations[0] == ocr_result
    assert "screen_boxes" not in report.observations[0].data
