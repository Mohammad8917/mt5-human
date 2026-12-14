"""Tests for SQLite storage components.

Responsibility: Verify SQLite connections and evidence repository behavior.
Dependencies: datetime; mt5_human.contracts.evidence; mt5_human.contracts.observations; mt5_human.intelligence.reasoning.analysis_report; mt5_human.storage; mt5_human.storage.analysis_repository; mt5_human.storage.observation_repository; mt5_human.storage.screenshot_repository; pathlib; pytest; sqlite3; unittest.mock; dataclasses
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import sqlite3
from dataclasses import FrozenInstanceError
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
    assert restored.to_dict()["data"] == data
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




def test_analysis_report_observations_are_immutable_snapshots() -> None:
    first = Observation(source="ocr", data={"symbol": "XAUUSD"})
    second = Observation(source="chart_reader", data={"timeframe": "M5"})
    source = [first]
    report = AnalysisReport(observations=source, conclusion="review")
    source.append(second)
    assert report.observations == (first,)
    with pytest.raises(FrozenInstanceError):
        report.observations = (second,)  # type: ignore[misc]


@pytest.mark.parametrize("items", [[None], ["not an observation"], [object()]])
def test_analysis_report_rejects_non_observation_items(items: list[object]) -> None:
    with pytest.raises(TypeError, match="only Observation"):
        AnalysisReport(observations=items, conclusion="invalid")  # type: ignore[arg-type]


def test_analysis_report_serialization_returns_detached_snapshot() -> None:
    observation = Observation(source="ocr", data={"nested": {"labels": ["M5"]}})
    report = AnalysisReport(observations=[observation], conclusion="review")  # type: ignore[arg-type]
    exported = report.to_dict()
    exported["observations"][0]["data"]["nested"]["labels"].append("H1")  # type: ignore[index,union-attr]
    assert report.observations[0].data == {"nested": {"labels": ["M5"]}}


def test_observation_repository_round_trip_keeps_utc_timezone(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "utc-observation.db")
    repository = ObservationRepository()
    naive = datetime(2026, 12, 14, 12, 0)
    observation = Observation(source="ocr", timestamp=naive)
    restored = repository.get_by_id(repository.save(observation))
    assert restored is not None
    assert restored.timestamp == naive.replace(tzinfo=UTC)


def test_screenshot_repository_round_trip_keeps_utc_timezone(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "utc-evidence.db")
    repository = ScreenshotRepository()
    naive = datetime(2026, 12, 14, 12, 0)
    evidence = VisualEvidence(image_path=Path("chart.png"), timestamp=naive)
    restored = repository.get_by_id(repository.save(evidence))
    assert restored is not None
    assert restored.timestamp == naive.replace(tzinfo=UTC)


def test_restored_observation_data_remains_deeply_immutable(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "observations.db")
    repository = ObservationRepository()
    observation = Observation(
        source="ocr",
        data={"nested": {"labels": ["EURUSD", "M15"]}},
    )

    restored_id = repository.save(observation)
    restored = repository.get_by_id(restored_id)

    assert restored is not None
    assert restored == observation
    snapshot = restored.data
    snapshot["nested"]["labels"].append("H1")
    snapshot["nested"]["new"] = "value"
    assert restored.data == {"nested": {"labels": ["EURUSD", "M15"]}}
