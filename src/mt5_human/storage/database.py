"""SQLite connection factory.

Responsibility: Create SQLite database connections at the configured default path.
Version: v1.00
Python: 3.13.17+
"""

import sqlite3
from pathlib import Path

# The tracked data/database/mt5.db is a preserved repository snapshot.
# Runtime writes must use this ignored, machine-local database instead.
DATABASE_PATH = Path("data/runtime/mt5.db")


def get_connection() -> sqlite3.Connection:
    """Create and return a connection to the project SQLite database.

    The database directory is created when it does not already exist.
    The returned connection is owned by the caller and must be closed by it.
    """
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DATABASE_PATH)
