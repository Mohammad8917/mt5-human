"""Tests for the SQLite connection factory.

Responsibility: Verify database path creation and SQLite connection behavior.
Version: v1.00
Python: 3.13.17+
"""

import sqlite3

from mt5_human.storage import database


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
