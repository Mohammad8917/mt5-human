"""SQLite connection and transaction ownership.

Responsibility: Create foreign-key-safe connections and own atomic write transactions.
Dependencies: collections.abc; contextlib; pathlib; sqlite3
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

DATABASE_PATH = Path("data/database/mt5.db")


class TransactionCommitError(RuntimeError):
    """Raised when SQLite cannot commit a complete persistence operation."""


class TransactionRollbackError(RuntimeError):
    """Raised when SQLite cannot roll back a failed persistence operation."""


def get_connection() -> sqlite3.Connection:
    """Create a caller-owned connection with foreign-key enforcement enabled."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=10.0)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        enabled = connection.execute("PRAGMA foreign_keys").fetchone()
        if enabled != (1,):
            raise RuntimeError("SQLite foreign-key enforcement could not be enabled")
        return connection
    except BaseException:
        connection.close()
        raise


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """Own one BEGIN/COMMIT boundary; roll back every failed operation.

    Repositories may receive the yielded connection, but must never commit or
    roll it back. Standalone repository save methods create their own transaction.
    """
    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        try:
            yield connection
        except BaseException as operation_error:
            try:
                connection.rollback()
            except BaseException as rollback_error:
                raise TransactionRollbackError(
                    f"Operation failed ({operation_error!r}) and rollback also failed"
                ) from rollback_error
            raise
        else:
            try:
                connection.commit()
            except BaseException as commit_error:
                try:
                    connection.rollback()
                except BaseException as rollback_error:
                    raise TransactionRollbackError(
                        f"Commit failed ({commit_error!r}) and rollback also failed"
                    ) from rollback_error
                raise TransactionCommitError(
                    "SQLite could not commit the persistence transaction"
                ) from commit_error
    finally:
        connection.close()
