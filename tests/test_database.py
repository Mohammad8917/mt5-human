"""Tests for the SQLite runtime database boundary."""

from pathlib import Path

from mt5_human.storage import database


def test_default_database_path_is_separate_from_tracked_snapshot() -> None:
    assert database.DATABASE_PATH == Path("data/runtime/mt5.db")
    assert database.DATABASE_PATH != Path("data/database/mt5.db")


def test_connection_creates_runtime_parent_and_database(
    tmp_path: Path,
    monkeypatch,
) -> None:
    runtime_path = tmp_path / "runtime" / "mt5.db"
    monkeypatch.setattr(database, "DATABASE_PATH", runtime_path)

    connection = database.get_connection()
    try:
        assert runtime_path.is_file()
        assert runtime_path.parent.is_dir()
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    finally:
        connection.close()
