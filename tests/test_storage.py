"""Tests for SQLite storage components.

Responsibility: Verify SQLite connections and evidence repository behavior.
Dependencies: datetime; mt5_human.contracts.evidence; mt5_human.contracts.observations; mt5_human.intelligence.reasoning.analysis_report; mt5_human.storage; mt5_human.storage.analysis_repository; mt5_human.storage.observation_repository; mt5_human.storage.screenshot_repository; pathlib; pytest; sqlite3; unittest.mock; json; dataclasses
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import json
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


def test_screenshot_repository_persists_region_as_json_array(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "screenshots.db")
    repository = ScreenshotRepository()
    evidence = VisualEvidence(
        image_path=Path("chart.png"),
        region=[10, 20, 640, 480],
    )

    evidence_id = repository.save(evidence)

    with database.transaction() as connection:
        stored_region = connection.execute(
            "SELECT region FROM screenshot_evidence WHERE id = ?",
            (evidence_id,),
        ).fetchone()[0]

    assert stored_region == "[10, 20, 640, 480]"
    assert json.loads(stored_region) == [10, 20, 640, 480]


@pytest.mark.parametrize(
    "invalid_region_json",
    [
        "[true, 2, 3, 4]",
        '["1", 2, 3, 4]',
        "[1.0, 2, 3, 4]",
        "[1, 2, 3]",
        "[1, 2, 3, 4, 5]",
        '{"x": 1}',
        '"region"',
        "42",
        "true",
        "not-json",
        "[",
    ],
)
def test_screenshot_repository_rejects_malformed_persisted_regions(
    tmp_path, monkeypatch, invalid_region_json: str
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "screenshots.db")
    repository = ScreenshotRepository()
    evidence_id = repository.save(
        VisualEvidence(image_path=Path("chart.png"), region=(1, 2, 3, 4))
    )

    with database.transaction() as connection:
        connection.execute(
            "UPDATE screenshot_evidence SET region = ? WHERE id = ?",
            (invalid_region_json, evidence_id),
        )

    with pytest.raises((TypeError, ValueError), match="stored region"):
        repository.get_by_id(evidence_id)


def test_screenshot_repository_restores_json_null_region_as_none(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "screenshots.db")
    repository = ScreenshotRepository()
    evidence_id = repository.save(VisualEvidence(image_path=Path("chart.png")))

    with database.transaction() as connection:
        connection.execute(
            "UPDATE screenshot_evidence SET region = 'null' WHERE id = ?",
            (evidence_id,),
        )

    restored = repository.get_by_id(evidence_id)
    assert restored is not None
    assert restored.region is None


def test_screenshot_repository_rejects_sql_null_region() -> None:
    row = (
        "chart.png",
        datetime(2026, 12, 14, 12, 0, tzinfo=UTC).isoformat(),
        None,
        None,
    )
    with pytest.raises(TypeError, match="stored region"):
        ScreenshotRepository._row_to_evidence(row)


def test_screenshot_repository_get_all_rejects_malformed_persisted_region(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "screenshots.db")
    repository = ScreenshotRepository()
    evidence_id = repository.save(
        VisualEvidence(image_path=Path("chart.png"), region=(1, 2, 3, 4))
    )

    with database.transaction() as connection:
        connection.execute(
            "UPDATE screenshot_evidence SET region = 'true' WHERE id = ?",
            (evidence_id,),
        )

    with pytest.raises((TypeError, ValueError), match="stored region"):
        repository.get_all()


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
    evidence = VisualEvidence(
        image_path=Path("data/screenshots/chart.png"),
        timestamp=datetime(2026, 12, 12, 10, 31, tzinfo=UTC),
        region=(10, 20, 800, 600),
        integrity_hash="sha256:analysis-evidence",
    )
    evidence_id = ScreenshotRepository().save(evidence)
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
        evidence=evidence,
        timestamp=datetime(2026, 12, 12, 10, 32, tzinfo=UTC),
        evidence_id=evidence_id,
    )

    report_id = repository.save(report)
    restored = AnalysisRepository().get_by_id(report_id)

    assert restored == report
    assert restored is not None
    assert restored.evidence_id == evidence_id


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

    def execute(statement: str, *parameters: object) -> MagicMock:
        del parameters
        cursor = MagicMock()
        if "PRAGMA table_info(screenshot_evidence)" in statement:
            cursor.fetchall.return_value = [(0, "image_path", "TEXT", 0, None, 0)]
        elif "SELECT id, timestamp FROM screenshot_evidence" in statement:
            cursor.fetchall.return_value = []
        elif statement.lstrip().startswith("INSERT INTO screenshot_evidence"):
            cursor.lastrowid = None
        return cursor

    connection.execute.side_effect = execute
    monkeypatch.setattr(database, "get_connection", lambda: connection)

    repository = ScreenshotRepository()
    evidence = VisualEvidence(image_path=Path("chart.png"))

    with pytest.raises(RuntimeError, match="screenshot evidence ID"):
        repository.save(evidence)


def test_analysis_repository_rejects_missing_insert_id(monkeypatch) -> None:
    connection = MagicMock()
    connection.in_transaction = True

    def execute(statement: str, *parameters: object) -> MagicMock:
        del parameters
        cursor = MagicMock()
        if statement == "PRAGMA foreign_keys":
            cursor.fetchone.return_value = (1,)
        elif "FROM sqlite_master" in statement:
            cursor.fetchone.return_value = None
        elif "PRAGMA table_info(screenshot_evidence)" in statement:
            cursor.fetchall.return_value = [(0, "image_path", "TEXT", 0, None, 0)]
        elif "SELECT id, timestamp FROM screenshot_evidence" in statement:
            cursor.fetchall.return_value = []
        elif statement.lstrip().startswith("INSERT INTO analysis_reports"):
            cursor.lastrowid = None
        return cursor

    connection.execute.side_effect = execute
    monkeypatch.setattr(database, "get_connection", lambda: connection)

    repository = AnalysisRepository()
    report = AnalysisReport(observations=(), conclusion="No data")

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





def test_get_connection_enables_foreign_keys(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "foreign-keys.db")
    connection = database.get_connection()
    try:
        assert connection.execute("PRAGMA foreign_keys").fetchone() == (1,)
    finally:
        connection.close()


def test_analysis_report_rejects_missing_evidence_id(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "missing-evidence.db")
    report = AnalysisReport(
        observations=(),
        conclusion="missing evidence",
        evidence_id=999,
    )
    with pytest.raises(ValueError, match="does not exist"):
        AnalysisRepository().save(report)


def test_legacy_analysis_report_migrates_embedded_evidence_and_ids(
    tmp_path, monkeypatch
) -> None:
    path = tmp_path / "legacy-analysis.db"
    monkeypatch.setattr(database, "DATABASE_PATH", path)
    payload = {
        "observations": [{
            "source": "ocr",
            "timestamp": "2026-12-14T12:00:00",
            "confidence": 0.9,
            "data": {"symbol": "XAUUSD"},
        }],
        "evidence": {
            "image_path": "data/screenshots/legacy.png",
            "timestamp": "2026-12-14T12:01:00",
            "region": [1, 2, 300, 200],
            "integrity_hash": "sha256:legacy",
        },
        "conclusion": "legacy report",
        "timestamp": "2026-12-14T12:02:00",
    }
    with sqlite3.connect(path) as legacy:
        legacy.execute(
            "CREATE TABLE analysis_reports (id INTEGER PRIMARY KEY, report_json TEXT NOT NULL)"
        )
        legacy.execute(
            "INSERT INTO analysis_reports (id, report_json) VALUES (?, ?)",
            (41, json.dumps(payload)),
        )

    restored = AnalysisRepository().get_by_id(41)
    assert restored is not None
    assert restored.evidence_id is not None
    assert restored.evidence is not None
    assert restored.evidence.image_path == Path("data/screenshots/legacy.png")
    assert restored.timestamp.tzinfo is UTC
    assert restored.observations[0].timestamp.tzinfo is UTC

    with database.get_connection() as migrated:
        relational_id = migrated.execute(
            "SELECT evidence_id FROM analysis_reports WHERE id = 41"
        ).fetchone()[0]
        stored_json = json.loads(
            migrated.execute(
                "SELECT report_json FROM analysis_reports WHERE id = 41"
            ).fetchone()[0]
        )
        assert relational_id == restored.evidence_id
        assert stored_json["evidence_id"] == relational_id
        assert migrated.execute("PRAGMA foreign_key_list(analysis_reports)").fetchall()
        assert migrated.execute("PRAGMA foreign_key_check").fetchall() == []



def test_analysis_repository_preserves_standalone_embedded_evidence_api(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "standalone-report.db")
    evidence = VisualEvidence(image_path=Path("standalone.png"))
    report = AnalysisReport(
        observations=(Observation(source="ocr"),),
        conclusion="standalone evidence",
        evidence=evidence,
    )
    report_id = AnalysisRepository().save(report)
    restored = AnalysisRepository().get_by_id(report_id)
    assert restored == report
    assert restored is not None
    assert restored.evidence_id is not None
    assert restored.evidence == evidence


def test_analysis_report_with_id_only_round_trips_without_embedded_evidence(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "report-id-only.db")
    evidence_id = ScreenshotRepository().save(
        VisualEvidence(image_path=Path("id-only.png"))
    )
    report = AnalysisReport(
        observations=(),
        conclusion="evidence id only",
        evidence_id=evidence_id,
    )
    report_id = AnalysisRepository().save(report)
    restored = AnalysisRepository().get_by_id(report_id)
    assert restored == report
    assert restored is not None
    assert restored.evidence_id == evidence_id
    assert restored.evidence is None


def test_analysis_report_without_evidence_is_explicitly_allowed(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "report-without-evidence.db")
    report = AnalysisReport(observations=(), conclusion="no evidence")
    report_id = AnalysisRepository().save(report)
    restored = AnalysisRepository().get_by_id(report_id)
    assert restored == report
    assert restored is not None
    assert restored.evidence_id is None
    assert restored.evidence is None



def test_analysis_evidence_foreign_key_restricts_orphaning(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "evidence-fk.db")
    evidence = VisualEvidence(image_path=Path("capture.png"))
    evidence_id = ScreenshotRepository().save(evidence)
    report = AnalysisReport(
        observations=(),
        conclusion="linked",
        evidence=evidence,
        evidence_id=evidence_id,
    )
    AnalysisRepository().save(report)
    connection = database.get_connection()
    try:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "DELETE FROM screenshot_evidence WHERE id = ?",
                (evidence_id,),
            )
    finally:
        connection.close()


def test_transaction_reports_rollback_failure_and_closes_connection(
    tmp_path, monkeypatch
) -> None:
    database_path = tmp_path / "rollback-failure.db"
    monkeypatch.setattr(database, "DATABASE_PATH", database_path)
    with database.transaction() as connection:
        connection.execute("CREATE TABLE transaction_probe (value INTEGER)")
    real_get_connection = database.get_connection

    class RollbackFailingConnection:
        def __init__(self, connection: sqlite3.Connection) -> None:
            self._connection = connection

        def __getattr__(self, name: str):
            return getattr(self._connection, name)

        def rollback(self) -> None:
            raise sqlite3.OperationalError("injected rollback failure")

        def close(self) -> None:
            self._connection.close()

    monkeypatch.setattr(
        database,
        "get_connection",
        lambda: RollbackFailingConnection(real_get_connection()),  # type: ignore[arg-type]
    )
    with (
        pytest.raises(database.TransactionRollbackError, match="rollback also failed"),
        database.transaction() as connection,
    ):
        connection.execute("INSERT INTO transaction_probe VALUES (1)")
        raise RuntimeError("injected operation failure")

    with sqlite3.connect(database_path) as independent:
        assert independent.execute(
            "SELECT COUNT(*) FROM transaction_probe"
        ).fetchone() == (0,)


def test_existing_naive_observation_timestamp_is_migrated_to_utc(
    tmp_path, monkeypatch
) -> None:
    path = tmp_path / "legacy-observations.db"
    monkeypatch.setattr(database, "DATABASE_PATH", path)
    with sqlite3.connect(path) as legacy:
        legacy.execute(
            "CREATE TABLE observations (id INTEGER PRIMARY KEY, source TEXT NOT NULL, "
            "timestamp TEXT NOT NULL, confidence REAL NOT NULL, data TEXT NOT NULL)"
        )
        legacy.execute(
            "INSERT INTO observations VALUES (1, 'ocr', '2026-12-14T12:00:00', 0.9, '{}')"
        )
    restored = ObservationRepository().get_by_id(1)
    assert restored is not None
    assert restored.timestamp == datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
    with sqlite3.connect(path) as migrated:
        stored = migrated.execute(
            "SELECT timestamp FROM observations WHERE id = 1"
        ).fetchone()[0]
        assert stored.endswith("+00:00")


def test_legacy_report_without_image_path_migrates_evidence_metadata(
    tmp_path, monkeypatch
) -> None:
    path = tmp_path / "legacy-evidence-metadata.db"
    monkeypatch.setattr(database, "DATABASE_PATH", path)
    payload = {
        "observations": [],
        "evidence": {
            "timestamp": "2026-12-14T12:00:00",
            "integrity_hash": "sha256:legacy-metadata",
        },
        "conclusion": "legacy evidence metadata only",
        "timestamp": "2026-12-14T12:01:00",
    }
    with sqlite3.connect(path) as legacy:
        legacy.execute(
            "CREATE TABLE analysis_reports (id INTEGER PRIMARY KEY, report_json TEXT NOT NULL)"
        )
        legacy.execute(
            "INSERT INTO analysis_reports (id, report_json) VALUES (?, ?)",
            (7, json.dumps(payload)),
        )

    restored = AnalysisRepository().get_by_id(7)
    assert restored is not None
    assert restored.evidence_id is not None
    assert restored.evidence is not None
    assert restored.evidence.image_path is None
    assert restored.evidence.integrity_hash == "sha256:legacy-metadata"

    with database.get_connection() as migrated:
        row = migrated.execute(
            "SELECT image_path FROM screenshot_evidence WHERE id = ?",
            (restored.evidence_id,),
        ).fetchone()
        assert row == (None,)


def test_screenshot_repository_rejects_pathless_new_evidence(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "pathless-new-evidence.db")
    evidence = VisualEvidence(image_path=None)
    with pytest.raises(ValueError, match="new screenshot evidence requires an image_path"):
        ScreenshotRepository().save(evidence)


def test_screenshot_repository_migrates_legacy_not_null_path_schema(
    tmp_path, monkeypatch
) -> None:
    path = tmp_path / "legacy-screenshots.db"
    monkeypatch.setattr(database, "DATABASE_PATH", path)
    with sqlite3.connect(path) as legacy:
        legacy.execute(
            "CREATE TABLE screenshot_evidence (id INTEGER PRIMARY KEY, "
            "image_path TEXT NOT NULL, timestamp TEXT NOT NULL, region TEXT NOT NULL, "
            "integrity_hash TEXT)"
        )
        legacy.execute(
            "INSERT INTO screenshot_evidence VALUES "
            "(9, 'legacy.png', '2026-12-14T12:00:00', 'null', 'sha256:legacy')"
        )

    restored = ScreenshotRepository().get_by_id(9)
    assert restored is not None
    assert restored.image_path == Path("legacy.png")
    assert restored.region is None
    with database.get_connection() as migrated:
        info = migrated.execute("PRAGMA table_info(screenshot_evidence)").fetchall()
        image_path_column = next(row for row in info if row[1] == "image_path")
        assert image_path_column[3] == 0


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


def test_screenshot_repository_round_trips_validated_region(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "region-round-trip.db")
    repository = ScreenshotRepository()
    evidence = VisualEvidence(
        image_path=Path("capture.png"),
        region=[10, 20, 640, 480],
    )

    evidence_id = repository.save(evidence)
    restored = repository.get_by_id(evidence_id)

    assert restored is not None
    assert restored.region == (10, 20, 640, 480)
    assert type(restored.region) is tuple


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


@pytest.mark.parametrize(
    "region_json",
    [
        "[true, 2, 3, 4]",
        "[1.5, 2, 3, 4]",
        '["1", 2, 3, 4]',
        "[1, 2, 3]",
        "not-json",
    ],
)
def test_legacy_screenshot_migration_rejects_noncanonical_region_atomically(
    tmp_path, monkeypatch, region_json: str
) -> None:
    path = tmp_path / "legacy-invalid-screenshot.db"
    monkeypatch.setattr(database, "DATABASE_PATH", path)
    with sqlite3.connect(path) as legacy:
        legacy.execute(
            "CREATE TABLE screenshot_evidence (id INTEGER PRIMARY KEY, "
            "image_path TEXT NOT NULL, timestamp TEXT NOT NULL, region TEXT NOT NULL, "
            "integrity_hash TEXT)"
        )
        legacy.execute(
            "INSERT INTO screenshot_evidence VALUES "
            "(17, 'legacy.png', '2026-12-14T12:00:00', ?, 'sha256:legacy')",
            (region_json,),
        )

    with pytest.raises(ValueError, match="Legacy screenshot evidence 17"):
        ScreenshotRepository().get_by_id(17)

    # A rejected migration must leave the original schema and raw bytes intact.
    with sqlite3.connect(path) as unchanged:
        columns = unchanged.execute(
            "PRAGMA table_info(screenshot_evidence)"
        ).fetchall()
        image_path_column = next(row for row in columns if row[1] == "image_path")
        assert image_path_column[3] == 1
        assert unchanged.execute(
            "SELECT region FROM screenshot_evidence WHERE id = 17"
        ).fetchone() == (region_json,)
        assert unchanged.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name = 'screenshot_evidence_legacy'"
        ).fetchone() is None


@pytest.mark.parametrize("conclusion", [None, 42, False, {"text": "invalid"}])
def test_legacy_analysis_migration_rejects_invalid_conclusion_atomically(
    tmp_path, monkeypatch, conclusion: object
) -> None:
    path = tmp_path / "legacy-invalid-conclusion.db"
    monkeypatch.setattr(database, "DATABASE_PATH", path)
    payload = {
        "observations": [],
        "evidence": None,
        "conclusion": conclusion,
        "timestamp": "2026-12-14T12:00:00",
    }
    raw_json = json.dumps(payload)
    with sqlite3.connect(path) as legacy:
        legacy.execute(
            "CREATE TABLE analysis_reports (id INTEGER PRIMARY KEY, report_json TEXT NOT NULL)"
        )
        legacy.execute(
            "INSERT INTO analysis_reports (id, report_json) VALUES (23, ?)",
            (raw_json,),
        )

    with pytest.raises(ValueError, match="Legacy analysis report 23"):
        AnalysisRepository().get_by_id(23)

    # The migration transaction must restore the source table on rejection.
    with sqlite3.connect(path) as unchanged:
        columns = unchanged.execute("PRAGMA table_info(analysis_reports)").fetchall()
        assert [row[1] for row in columns] == ["id", "report_json"]
        assert unchanged.execute(
            "SELECT report_json FROM analysis_reports WHERE id = 23"
        ).fetchone() == (raw_json,)
        assert unchanged.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name = 'analysis_reports_legacy'"
        ).fetchone() is None


@pytest.mark.parametrize(
    "region",
    [
        [True, 2, 3, 4],
        [1.25, 2, 3, 4],
        ["1", 2, 3, 4],
        [1, 2, 3],
    ],
)
def test_legacy_analysis_migration_rejects_region_without_coercion(
    tmp_path, monkeypatch, region: list[object]
) -> None:
    path = tmp_path / "legacy-invalid-report-region.db"
    monkeypatch.setattr(database, "DATABASE_PATH", path)
    payload = {
        "observations": [],
        "evidence": {
            "image_path": "legacy.png",
            "timestamp": "2026-12-14T12:00:00",
            "region": region,
            "integrity_hash": "sha256:legacy",
        },
        "conclusion": "legacy report",
        "timestamp": "2026-12-14T12:01:00",
    }
    raw_json = json.dumps(payload)
    with sqlite3.connect(path) as legacy:
        legacy.execute(
            "CREATE TABLE analysis_reports (id INTEGER PRIMARY KEY, report_json TEXT NOT NULL)"
        )
        legacy.execute(
            "INSERT INTO analysis_reports (id, report_json) VALUES (29, ?)",
            (raw_json,),
        )

    with pytest.raises((TypeError, ValueError)):
        AnalysisRepository().get_by_id(29)

    with sqlite3.connect(path) as unchanged:
        assert unchanged.execute(
            "SELECT report_json FROM analysis_reports WHERE id = 29"
        ).fetchone() == (raw_json,)
        assert unchanged.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name = 'analysis_reports_legacy'"
        ).fetchone() is None


def test_save_does_not_commit_new_report_when_legacy_migration_is_invalid(
    tmp_path, monkeypatch
) -> None:
    path = tmp_path / "legacy-invalid-save.db"
    monkeypatch.setattr(database, "DATABASE_PATH", path)
    payload = {
        "observations": [],
        "evidence": None,
        "conclusion": 123,
        "timestamp": "2026-12-14T12:00:00",
    }
    raw_json = json.dumps(payload)
    with sqlite3.connect(path) as legacy:
        legacy.execute(
            "CREATE TABLE analysis_reports (id INTEGER PRIMARY KEY, report_json TEXT NOT NULL)"
        )
        legacy.execute(
            "INSERT INTO analysis_reports (id, report_json) VALUES (31, ?)",
            (raw_json,),
        )

    valid_new_report = AnalysisReport(observations=(), conclusion="new valid report")
    with pytest.raises(ValueError, match="Legacy analysis report 31"):
        AnalysisRepository().save(valid_new_report)

    # A failed historical validation must roll back both migration and new save.
    with sqlite3.connect(path) as unchanged:
        assert [row[1] for row in unchanged.execute(
            "PRAGMA table_info(analysis_reports)"
        ).fetchall()] == ["id", "report_json"]
        assert unchanged.execute(
            "SELECT report_json FROM analysis_reports WHERE id = 31"
        ).fetchone() == (raw_json,)
        assert unchanged.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name = 'analysis_reports_legacy'"
        ).fetchone() is None


def test_legacy_analysis_migration_rolls_back_prior_rows_when_later_row_is_invalid(
    tmp_path, monkeypatch
) -> None:
    path = tmp_path / "legacy-multirow-rollback.db"
    monkeypatch.setattr(database, "DATABASE_PATH", path)
    valid_payload = {
        "observations": [],
        "evidence": None,
        "conclusion": "",
        "timestamp": "2026-12-14T12:00:00",
    }
    invalid_payload = {
        "observations": [],
        "evidence": None,
        "conclusion": ["not", "a", "string"],
        "timestamp": "2026-12-14T12:01:00",
    }
    valid_json = json.dumps(valid_payload)
    invalid_json = json.dumps(invalid_payload)
    with sqlite3.connect(path) as legacy:
        legacy.execute(
            "CREATE TABLE analysis_reports (id INTEGER PRIMARY KEY, report_json TEXT NOT NULL)"
        )
        legacy.executemany(
            "INSERT INTO analysis_reports (id, report_json) VALUES (?, ?)",
            [(1, valid_json), (2, invalid_json)],
        )

    with pytest.raises(ValueError, match="Legacy analysis report 2"):
        AnalysisRepository().get_all()

    # Row 1 was valid and processed first; its attempted insert must also roll back.
    with sqlite3.connect(path) as unchanged:
        assert unchanged.execute(
            "SELECT id, report_json FROM analysis_reports ORDER BY id"
        ).fetchall() == [(1, valid_json), (2, invalid_json)]
        assert [row[1] for row in unchanged.execute(
            "PRAGMA table_info(analysis_reports)"
        ).fetchall()] == ["id", "report_json"]
        assert unchanged.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name = 'analysis_reports_legacy'"
        ).fetchone() is None
