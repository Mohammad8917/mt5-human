"""Tests for SQLite storage components.

Responsibility: Verify SQLite connection and Observation repository behavior.
Version: v1.00
Python: 3.13.17+
"""

import sqlite3
from datetime import datetime, timezone

from mt5_human.contracts.observations import Observation
from mt5_human.storage import database
from mt5_human.storage.observation_repository import ObservationRepository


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
    timestamp = datetime(2026, 12, 12, 10, 30, tzinfo=timezone.utc)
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
