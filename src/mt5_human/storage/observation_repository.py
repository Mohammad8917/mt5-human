"""SQLite repository for Observation records.

Responsibility: Persist and retrieve Observation objects using SQLite only.
Version: v1.00
Python: 3.13.17+
"""

import json
import sqlite3
from contextlib import closing
from datetime import datetime

from mt5_human.contracts.observations import Observation
from mt5_human.storage import database


class ObservationRepository:
    """Store and retrieve observations in the configured SQLite database."""

    def _ensure_table(self, connection: sqlite3.Connection) -> None:
        """Create the observations table when it does not exist."""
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

    def save(
        self,
        obs: Observation,
        connection: sqlite3.Connection | None = None,
    ) -> int:
        """Persist an observation, optionally inside a caller-owned transaction."""
        if not isinstance(obs, Observation):
            raise TypeError("obs must be an Observation instance")
        data_json = json.dumps(obs.data, ensure_ascii=False)
        if connection is not None:
            return self._save_with_connection(obs, data_json, connection)
        with closing(database.get_connection()) as owned_connection:
            with owned_connection:
                return self._save_with_connection(obs, data_json, owned_connection)

    def _save_with_connection(
        self,
        obs: Observation,
        data_json: str,
        connection: sqlite3.Connection,
    ) -> int:
        """Insert using the supplied connection without committing it."""
        self._ensure_table(connection)
        cursor = connection.execute(
            """
            INSERT INTO observations (
                source, timestamp, confidence, data
            ) VALUES (?, ?, ?, ?)
            """,
            (
                obs.source,
                obs.timestamp.isoformat(),
                obs.confidence,
                data_json,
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
        with closing(database.get_connection()) as connection:
            self._ensure_table(connection)
            row = connection.execute(
                """
                SELECT source, timestamp, confidence, data
                FROM observations
                WHERE id = ?
                """,
                (observation_id,),
            ).fetchone()

        if row is None:
            return None

        return self._row_to_observation(row)

    def get_all_with_ids(self) -> list[tuple[int, Observation]]:
        """Return observation IDs with their records in insertion order."""
        with closing(database.get_connection()) as connection:
            self._ensure_table(connection)
            rows = connection.execute(
                """
                SELECT id, source, timestamp, confidence, data
                FROM observations
                ORDER BY id ASC
                """
            ).fetchall()

        return [
            (int(row[0]), self._row_to_observation(row[1:]))
            for row in rows
        ]

    def get_all(self) -> list[Observation]:
        """Return all observations in insertion order without storage metadata."""
        return [observation for _, observation in self.get_all_with_ids()]

    @staticmethod
    def _row_to_observation(
        row: tuple[str, str, float, str],
    ) -> Observation:
        """Convert one SQLite row into the public Observation contract."""
        source, timestamp, confidence, data_json = row
        return Observation(
            source=source,
            timestamp=datetime.fromisoformat(timestamp),
            confidence=confidence,
            data=json.loads(data_json),
        )
