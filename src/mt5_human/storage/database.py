"""SQLite connection factory.

Responsibility: Create SQLite database connections at the configured default path.
Version: v1.00
Python: 3.13.17+
"""

import sqlite3
from pathlib import Path

DATABASE_PATH = Path("data/database/mt5.db")


def get_connection() -> sqlite3.Connection:
    """Create and return a connection to the project SQLite database.

    The database directory is created when it does not already exist.
    The returned connection is owned by the caller and must be closed by it.
    """
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def ensure_screenshot_evidence_table(connection: sqlite3.Connection) -> None:
    """Create the referenced screenshot evidence table on a supplied connection."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS screenshot_evidence (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            image_path TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            region TEXT NOT NULL,
            integrity_hash TEXT
        )
        """
    )
