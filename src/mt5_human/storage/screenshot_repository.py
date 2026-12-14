"""SQLite repository for visual screenshot evidence.

Responsibility: Persist and retrieve VisualEvidence metadata using SQLite only.
Version: v1.00
Python: 3.13.17+
"""

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.storage import database


class ScreenshotRepository:
    """Store and retrieve screenshot evidence metadata in SQLite."""

    def _ensure_table(self, connection: sqlite3.Connection) -> None:
        """Create the screenshot evidence table when it does not exist."""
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

    def save(
        self,
        evidence: VisualEvidence,
        connection: sqlite3.Connection | None = None,
    ) -> int:
        """Persist evidence, optionally inside a caller-owned transaction."""
        if not isinstance(evidence, VisualEvidence):
            raise TypeError("evidence must be a VisualEvidence instance")
        region_json = json.dumps(evidence.region)
        if connection is not None:
            return self._save_with_connection(evidence, region_json, connection)
        with closing(database.get_connection()) as owned_connection:
            with owned_connection:
                return self._save_with_connection(
                    evidence, region_json, owned_connection
                )

    def _save_with_connection(
        self,
        evidence: VisualEvidence,
        region_json: str,
        connection: sqlite3.Connection,
    ) -> int:
        """Insert using the supplied connection without committing it."""
        self._ensure_table(connection)
        cursor = connection.execute(
            """
            INSERT INTO screenshot_evidence (
                image_path, timestamp, region, integrity_hash
            ) VALUES (?, ?, ?, ?)
            """,
            (
                str(evidence.image_path),
                evidence.timestamp.isoformat(),
                region_json,
                evidence.integrity_hash,
            ),
        )
        evidence_id = cursor.lastrowid
        if evidence_id is None:
            raise RuntimeError("SQLite did not return a screenshot evidence ID")
        return int(evidence_id)

    @staticmethod
    def _validate_id(evidence_id: int) -> None:
        """Require a positive integer database identifier."""
        if isinstance(evidence_id, bool) or not isinstance(evidence_id, int):
            raise TypeError("evidence_id must be an integer")
        if evidence_id <= 0:
            raise ValueError("evidence_id must be positive")

    def get_by_id(self, evidence_id: int) -> VisualEvidence | None:
        """Return screenshot evidence by ID, or None when it does not exist."""
        self._validate_id(evidence_id)
        with closing(database.get_connection()) as connection:
            self._ensure_table(connection)
            row = connection.execute(
                """
                SELECT image_path, timestamp, region, integrity_hash
                FROM screenshot_evidence
                WHERE id = ?
                """,
                (evidence_id,),
            ).fetchone()

        if row is None:
            return None

        return self._row_to_evidence(row)

    def get_all_with_ids(self) -> list[tuple[int, VisualEvidence]]:
        """Return screenshot evidence IDs with records in insertion order."""
        with closing(database.get_connection()) as connection:
            self._ensure_table(connection)
            rows = connection.execute(
                """
                SELECT id, image_path, timestamp, region, integrity_hash
                FROM screenshot_evidence
                ORDER BY id ASC
                """
            ).fetchall()

        return [
            (int(row[0]), self._row_to_evidence(row[1:]))
            for row in rows
        ]

    def get_all(self) -> list[VisualEvidence]:
        """Return screenshot evidence without storage metadata."""
        return [evidence for _, evidence in self.get_all_with_ids()]

    @staticmethod
    def _row_to_evidence(
        row: tuple[str, str, str, str | None],
    ) -> VisualEvidence:
        """Convert one SQLite row into the public VisualEvidence contract."""
        image_path, timestamp, region_json, integrity_hash = row
        region_data = json.loads(region_json)
        region = (
            (
                int(region_data[0]),
                int(region_data[1]),
                int(region_data[2]),
                int(region_data[3]),
            )
            if region_data is not None
            else None
        )
        return VisualEvidence(
            image_path=Path(image_path),
            timestamp=datetime.fromisoformat(timestamp),
            region=region,
            integrity_hash=integrity_hash,
        )
