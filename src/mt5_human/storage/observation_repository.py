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

    def save(self, obs: Observation) -> int:
        """Persist an observation and return its generated database ID."""
        if not isinstance(obs, Observation):
            raise TypeError("obs must be an Observation instance")

        data_json = json.dumps(obs.data, ensure_ascii=False)
        with closing(database.get_connection()) as connection:
            with connection:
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

    def get_by_id(self, observation_id: int) -> Observation | None:
        """Return one observation by ID, or None when it does not exist."""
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

    def get_all(self) -> list[Observation]:
        """Return all observations in insertion order."""
        with closing(database.get_connection()) as connection:
            self._ensure_table(connection)
            rows = connection.execute(
                """
                SELECT source, timestamp, confidence, data
                FROM observations
                ORDER BY id ASC
                """
            ).fetchall()

        return [self._row_to_observation(row) for row in rows]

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
