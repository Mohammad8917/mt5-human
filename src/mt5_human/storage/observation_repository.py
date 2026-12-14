"""SQLite repository for Observation records.

Responsibility: Persist and retrieve immutable Observation records.
Dependencies: datetime; json; sqlite3; mt5_human.contracts.observations; mt5_human.contracts.time; mt5_human.storage.database
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import json
import sqlite3
from datetime import datetime

from mt5_human.contracts.observations import Observation
from mt5_human.contracts.time import normalize_utc
from mt5_human.storage import database


class ObservationRepository:
    """Store and retrieve observations in the configured SQLite database."""

    def _ensure_table(self, connection: sqlite3.Connection) -> None:
        """Create the table and normalize legacy naive timestamps to UTC."""
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                confidence REAL NOT NULL,
                data TEXT NOT NULL
            )
            """
        )
        rows = connection.execute(
            "SELECT id, timestamp FROM observations"
        ).fetchall()
        for record_id, timestamp in rows:
            normalized = normalize_utc(datetime.fromisoformat(timestamp)).isoformat()
            if normalized != timestamp:
                connection.execute(
                    "UPDATE observations SET timestamp = ? WHERE id = ?",
                    (normalized, record_id),
                )

    @staticmethod
    def _require_shared_transaction(connection: sqlite3.Connection) -> None:
        """Reject a supplied connection that is not owned by an active transaction."""
        if not connection.in_transaction:
            raise RuntimeError("shared repository connection must be in an active transaction")

    def save(
        self,
        obs: Observation,
        *,
        connection: sqlite3.Connection | None = None,
    ) -> int:
        """Persist an observation and return its ID.

        With no connection, this method owns and commits one standalone transaction.
        With a connection, it participates in the caller's transaction and never commits.
        """
        if not isinstance(obs, Observation):
            raise TypeError("obs must be an Observation instance")
        if connection is None:
            with database.transaction() as owned_connection:
                return self._save(obs, owned_connection)
        self._require_shared_transaction(connection)
        return self._save(obs, connection)

    def _save(self, obs: Observation, connection: sqlite3.Connection) -> int:
        self._ensure_table(connection)
        cursor = connection.execute(
            """
            INSERT INTO observations (source, timestamp, confidence, data)
            VALUES (?, ?, ?, ?)
            """,
            (
                obs.source,
                normalize_utc(obs.timestamp).isoformat(),
                obs.confidence,
                json.dumps(obs.to_dict()["data"], ensure_ascii=False),
            ),
        )
        observation_id = cursor.lastrowid
        if observation_id is None:
            raise RuntimeError("SQLite did not return an observation ID")
        return int(observation_id)

    @staticmethod
    def _validate_id(observation_id: int) -> None:
        """Require a positive integer database identifier."""
        if isinstance(observation_id, bool) or not isinstance(observation_id, int):
            raise TypeError("observation_id must be an integer")
        if observation_id <= 0:
            raise ValueError("observation_id must be positive")

    def get_by_id(self, observation_id: int) -> Observation | None:
        """Return one observation by ID, or None when it does not exist."""
        self._validate_id(observation_id)
        with database.transaction() as connection:
            self._ensure_table(connection)
            row = connection.execute(
                """
                SELECT source, timestamp, confidence, data
                FROM observations WHERE id = ?
                """,
                (observation_id,),
            ).fetchone()
        return None if row is None else self._row_to_observation(row)

    def get_all_with_ids(self) -> list[tuple[int, Observation]]:
        """Return observation IDs with records in insertion order."""
        with database.transaction() as connection:
            self._ensure_table(connection)
            rows = connection.execute(
                """
                SELECT id, source, timestamp, confidence, data
                FROM observations ORDER BY id ASC
                """
            ).fetchall()
        return [
            (int(row[0]), self._row_to_observation(row[1:]))
            for row in rows
        ]

    def get_all(self) -> list[Observation]:
        """Return all observations without storage metadata."""
        return [observation for _, observation in self.get_all_with_ids()]

    @staticmethod
    def _row_to_observation(
        row: tuple[str, str, float, str],
    ) -> Observation:
        """Convert a SQLite row into the public Observation contract."""
        source, timestamp, confidence, data_json = row
        return Observation(
            source=source,
            timestamp=normalize_utc(datetime.fromisoformat(timestamp)),
            confidence=confidence,
            data=json.loads(data_json),
        )
