"""Tests for SQLite storage components.

Responsibility: Verify SQLite connections and evidence repository behavior.
Version: v1.00
Python: 3.13.17+
"""

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation
from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport
from mt5_human.storage import database
from mt5_human.storage.analysis_repository import AnalysisRepository
from mt5_human.storage.observation_repository import ObservationRepository
from mt5_human.storage.screenshot_repository import ScreenshotRepository


def test_get_connection_creates_database_directory_and_file(
    tmp_path, monkeypatch
) -> None:
    database_path = tmp_path / "data" / "database" / "mt5.db"
    monkeypatch.setattr(database, "DATABASE_PATH", database_path)

    connection = database.get_connection()

    try:
        assert isinstance(connection, sqlite3.Connection)
        assert database_path.is_file()
        result = connection.execute("SELECT 1").fetchone()
        assert result == (1,)
        assert connection.execute("PRAGMA foreign_keys").fetchone() == (1,)
    finally:
        connection.close()


def test_get_connection_returns_independent_connections(
    tmp_path, monkeypatch
) -> None:
    database_path = tmp_path / "mt5.db"
    monkeypatch.setattr(database, "DATABASE_PATH", database_path)

    first = database.get_connection()
    second = database.get_connection()

    try:
        assert first is not second
    finally:
        first.close()
        second.close()


def test_save_observation(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "observations.db")
    repository = ObservationRepository()
    observation = Observation(source="ocr", confidence=0.95, data={"symbol": "EURUSD"})

    observation_id = repository.save(observation)

    assert isinstance(observation_id, int)
    assert observation_id > 0


def test_get_by_id(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "observations.db")
    repository = ObservationRepository()
    timestamp = datetime(2026, 12, 12, 10, 30, tzinfo=UTC)
    observation = Observation(
        source="chart_reader",
        timestamp=timestamp,
        confidence=0.87,
        data={"symbol": "EURUSD", "timeframe": "M15"},
    )

    observation_id = repository.save(observation)
    restored = repository.get_by_id(observation_id)

    assert restored == observation


def test_get_nonexistent_id(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "observations.db")
    repository = ObservationRepository()

    assert repository.get_by_id(99999) is None


def test_get_all(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "observations.db")
    repository = ObservationRepository()
    observations = [
        Observation(source="ocr", data={"index": index})
        for index in range(3)
    ]

    for observation in observations:
        repository.save(observation)

    assert repository.get_all() == observations


def test_data_json_serialization(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "observations.db")
    repository = ObservationRepository()
    data = {
        "symbol": "EURUSD",
        "details": {"bid": 1.085, "ask": 1.086},
        "labels": ["price", "market"],
        "persian": "تحلیل بازار",
    }
    observation = Observation(source="ocr", data=data)

    observation_id = repository.save(observation)
    restored = repository.get_by_id(observation_id)

    assert restored is not None
    assert restored.data == data


def test_save_screenshot_evidence(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "screenshots.db")
    repository = ScreenshotRepository()
    evidence = VisualEvidence(image_path=Path("data/screenshots/chart.png"))

    evidence_id = repository.save(evidence)

    assert isinstance(evidence_id, int)
    assert evidence_id > 0


def test_get_screenshot_evidence_by_id(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "screenshots.db")
    repository = ScreenshotRepository()
    evidence = VisualEvidence(
        image_path=Path("data/screenshots/chart.png"),
        timestamp=datetime(2026, 12, 12, 10, 30, tzinfo=UTC),
        region=(10, 20, 800, 600),
        integrity_hash="sha256:example-digest",
    )

    evidence_id = repository.save(evidence)

    assert repository.get_by_id(evidence_id) == evidence


def test_get_nonexistent_screenshot_evidence(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "screenshots.db")
    repository = ScreenshotRepository()

    assert repository.get_by_id(99999) is None


def test_get_all_screenshot_evidence_in_insertion_order(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "screenshots.db")
    repository = ScreenshotRepository()
    evidence_items = [
        VisualEvidence(image_path=Path(f"data/screenshots/{index}.png"))
        for index in range(3)
    ]

    for evidence in evidence_items:
        repository.save(evidence)

    assert repository.get_all() == evidence_items


def test_screenshot_evidence_preserves_optional_metadata(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "screenshots.db")
    repository = ScreenshotRepository()
    evidence = VisualEvidence(image_path=Path("chart.png"))

    evidence_id = repository.save(evidence)
    restored = repository.get_by_id(evidence_id)

    assert restored is not None
    assert restored.image_path == evidence.image_path
    assert restored.timestamp == evidence.timestamp
    assert restored.region is None
    assert restored.integrity_hash is None


def test_save_analysis_report(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "analysis.db")
    repository = AnalysisRepository()
    report = AnalysisReport(
        observations=(Observation(source="ocr", data={"symbol": "EURUSD"}),),
        conclusion="EURUSD chart detected",
    )

    report_id = repository.save(report)

    assert isinstance(report_id, int)
    assert report_id > 0


def test_get_analysis_report_by_id(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "analysis.db")
    repository = AnalysisRepository()
    report = AnalysisReport(
        observations=(
            Observation(
                source="ocr",
                timestamp=datetime(2026, 12, 12, 10, 30, tzinfo=UTC),
                confidence=0.93,
                data={"symbol": "EURUSD", "details": {"bid": 1.085}},
            ),
        ),
        conclusion="ساختار بازار صعودی است",
        evidence=VisualEvidence(
            image_path=Path("data/screenshots/chart.png"),
            timestamp=datetime(2026, 12, 12, 10, 31, tzinfo=UTC),
            region=(10, 20, 800, 600),
            integrity_hash="sha256:analysis-evidence",
        ),
        timestamp=datetime(2026, 12, 12, 10, 32, tzinfo=UTC),
    )

    report_id = repository.save(report)

    assert repository.get_by_id(report_id) == report


def test_get_nonexistent_analysis_report(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "analysis.db")
    repository = AnalysisRepository()

    assert repository.get_by_id(99999) is None


def test_get_all_analysis_reports_in_insertion_order(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "analysis.db")
    repository = AnalysisRepository()
    reports = [
        AnalysisReport(
            observations=(Observation(source="ocr", data={"index": index}),),
            conclusion=f"report-{index}",
        )
        for index in range(3)
    ]

    for report in reports:
        repository.save(report)

    assert repository.get_all() == reports


def test_analysis_report_round_trip_without_evidence(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "analysis.db")
    repository = AnalysisRepository()
    report = AnalysisReport(
        observations=(
            Observation(
                source="chart_reader",
                data={"labels": ["support", "resistance"], "note": "تحلیل"},
            ),
        ),
        conclusion="No screenshot evidence is attached.",
    )

    report_id = repository.save(report)
    restored = repository.get_by_id(report_id)

    assert restored == report
    assert restored is not None



def test_observation_repository_rejects_missing_insert_id(monkeypatch) -> None:
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.execute.return_value.lastrowid = None
    monkeypatch.setattr(database, "get_connection", lambda: connection)

    repository = ObservationRepository()
    observation = Observation(source="ocr", data={"symbol": "EURUSD"})

    import pytest

    with pytest.raises(RuntimeError, match="observation ID"):
        repository.save(observation)


def test_screenshot_repository_rejects_missing_insert_id(monkeypatch) -> None:
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.execute.return_value.lastrowid = None
    monkeypatch.setattr(database, "get_connection", lambda: connection)

    repository = ScreenshotRepository()
    evidence = VisualEvidence(image_path=Path("chart.png"))

    import pytest

    with pytest.raises(RuntimeError, match="screenshot evidence ID"):
        repository.save(evidence)


def test_analysis_repository_rejects_missing_insert_id(monkeypatch) -> None:
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.execute.return_value.lastrowid = None
    monkeypatch.setattr(database, "get_connection", lambda: connection)

    repository = AnalysisRepository()
    report = AnalysisReport(observations=(), conclusion="No data")

    import pytest

    with pytest.raises(RuntimeError, match="analysis report ID"):
        repository.save(report)


def test_observation_repository_rejects_invalid_record_type() -> None:
    with pytest.raises(TypeError, match="obs must be an Observation"):
        ObservationRepository().save(None)


def test_screenshot_repository_rejects_invalid_record_type() -> None:
    with pytest.raises(TypeError, match="evidence must be a VisualEvidence"):
        ScreenshotRepository().save(None)


def test_analysis_repository_rejects_invalid_record_type() -> None:
    with pytest.raises(TypeError, match="report must be an AnalysisReport"):
        AnalysisRepository().save(None)


def test_all_repositories_expose_stable_ids_with_records(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "record-ids.db")
    observation_repository = ObservationRepository()
    analysis_repository = AnalysisRepository()
    screenshot_repository = ScreenshotRepository()

    observation = Observation(source="ocr", data={"symbol": "XAUUSD"})
    report = AnalysisReport(observations=(observation,), conclusion="review")
    evidence = VisualEvidence(image_path=Path("capture.png"))

    observation_id = observation_repository.save(observation)
    report_id = analysis_repository.save(report)
    evidence_id = screenshot_repository.save(evidence)

    assert observation_repository.get_all_with_ids() == [(observation_id, observation)]
    assert analysis_repository.get_all_with_ids() == [(report_id, report)]
    assert screenshot_repository.get_all_with_ids() == [(evidence_id, evidence)]


@pytest.mark.parametrize("invalid_id", [True, False, 1.5, "1", None])
def test_repository_get_by_id_rejects_non_integer_ids(invalid_id: object) -> None:
    repositories = (
        (ObservationRepository(), "observation_id"),
        (AnalysisRepository(), "report_id"),
        (ScreenshotRepository(), "evidence_id"),
    )
    for repository, parameter_name in repositories:
        with pytest.raises(TypeError, match=parameter_name):
            repository.get_by_id(invalid_id)  # type: ignore[arg-type]


@pytest.mark.parametrize("invalid_id", [0, -1])
def test_repository_get_by_id_rejects_non_positive_ids(invalid_id: int) -> None:
    repositories = (
        (ObservationRepository(), "observation_id"),
        (AnalysisRepository(), "report_id"),
        (ScreenshotRepository(), "evidence_id"),
    )
    for repository, parameter_name in repositories:
        with pytest.raises(ValueError, match=parameter_name):
            repository.get_by_id(invalid_id)



def test_analysis_repository_creates_referenced_evidence_schema_alone(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "report-only.db")
    report = AnalysisReport(observations=(), conclusion="No evidence attached.")

    report_id = AnalysisRepository().save(report)
    restored = AnalysisRepository().get_by_id(report_id)

    assert restored == report
    with sqlite3.connect(tmp_path / "report-only.db") as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert "screenshot_evidence" in tables
        foreign_keys = connection.execute(
            "PRAGMA foreign_key_list(analysis_reports)"
        ).fetchall()
        assert any(row[2] == "screenshot_evidence" for row in foreign_keys)


def test_analysis_report_round_trip_preserves_evidence_id(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "evidence-link.db")
    screenshot_repository = ScreenshotRepository()
    evidence = VisualEvidence(
        image_path=Path("chart.png"),
        timestamp=datetime(2026, 12, 14, 10, 0, tzinfo=UTC),
        integrity_hash="sha256:evidence-link",
    )
    evidence_id = screenshot_repository.save(evidence)
    report = AnalysisReport(
        observations=(Observation(source="ocr", data={"symbol": "XAUUSD"}),),
        conclusion="Human review required.",
        evidence=evidence,
        evidence_id=evidence_id,
    )

    report_id = AnalysisRepository().save(report)
    restored = AnalysisRepository().get_by_id(report_id)

    assert restored == report
    assert restored is not None
    assert restored.evidence_id == evidence_id
    assert screenshot_repository.get_by_id(restored.evidence_id) == evidence


def test_analysis_repository_migrates_legacy_table_and_payload(
    tmp_path, monkeypatch
) -> None:
    database_path = tmp_path / "legacy-analysis.db"
    monkeypatch.setattr(database, "DATABASE_PATH", database_path)
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE analysis_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_json TEXT NOT NULL
            )
            """
        )
        legacy_payload = {
            "observations": [],
            "evidence": None,
            "conclusion": "Legacy report.",
            "timestamp": "2026-12-13T10:00:00",
        }
        connection.execute(
            "INSERT INTO analysis_reports (report_json) VALUES (?)",
            (json.dumps(legacy_payload),),
        )

    restored = AnalysisRepository().get_by_id(1)
    assert restored is not None
    assert restored.evidence_id is None
    assert restored.conclusion == "Legacy report."
    with sqlite3.connect(database_path) as connection:
        columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(analysis_reports)"
            ).fetchall()
        }
    assert "evidence_id" in columns


@pytest.mark.parametrize("invalid_id", [True, False, "1", 1.5])
def test_analysis_report_rejects_non_integer_evidence_id(invalid_id) -> None:
    with pytest.raises(TypeError, match="evidence_id"):
        AnalysisReport(
            observations=(),
            conclusion="Invalid reference.",
            evidence=VisualEvidence(
                image_path=Path("chart.png"),
                timestamp=datetime(2026, 12, 14, tzinfo=UTC),
            ),
            evidence_id=invalid_id,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("invalid_id", [0, -1])
def test_analysis_report_rejects_non_positive_evidence_id(invalid_id: int) -> None:
    with pytest.raises(ValueError, match="evidence_id"):
        AnalysisReport(
            observations=(),
            conclusion="Invalid reference.",
            evidence=VisualEvidence(
                image_path=Path("chart.png"),
                timestamp=datetime(2026, 12, 14, tzinfo=UTC),
            ),
            evidence_id=invalid_id,
        )


def test_analysis_repository_enforces_evidence_foreign_key(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "foreign-key.db")
    ScreenshotRepository().save(
        VisualEvidence(
            image_path=Path("existing.png"),
            timestamp=datetime(2026, 12, 14, tzinfo=UTC),
        )
    )
    report = AnalysisReport(
        observations=(),
        conclusion="Evidence reference must exist.",
        evidence=VisualEvidence(
            image_path=Path("missing.png"),
            timestamp=datetime(2026, 12, 14, tzinfo=UTC),
        ),
        evidence_id=999,
    )

    with pytest.raises(sqlite3.IntegrityError):
        AnalysisRepository().save(report)



def test_analysis_report_rejects_evidence_id_without_evidence() -> None:
    with pytest.raises(ValueError, match="requires attached visual evidence"):
        AnalysisReport(
            observations=(),
            conclusion="Invalid detached reference.",
            evidence_id=1,
        )


def test_analysis_repository_rejects_json_and_column_evidence_id_mismatch() -> None:
    payload = {
        "observations": [],
        "evidence": None,
        "evidence_id": 5,
        "conclusion": "Mismatched reference.",
        "timestamp": "2026-12-14T10:00:00",
    }
    with pytest.raises(ValueError, match="does not match report JSON"):
        AnalysisRepository._json_to_report(
            json.dumps(payload),
            stored_evidence_id=4,
        )
