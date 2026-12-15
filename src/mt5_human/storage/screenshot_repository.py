"""SQLite repository for visual screenshot evidence.

Responsibility: Persist and retrieve screenshot metadata and stable evidence IDs.
Dependencies: datetime; json; pathlib; sqlite3; mt5_human.contracts.evidence; mt5_human.contracts.time; mt5_human.storage.database
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.time import normalize_utc
from mt5_human.storage import database


class ScreenshotRepository:
    """Store and retrieve screenshot evidence metadata in SQLite."""

    def _ensure_table(self, connection: sqlite3.Connection) -> None:
        """Create the evidence table and migrate legacy naive timestamps to UTC."""
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS screenshot_evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                image_path TEXT,
                timestamp TEXT NOT NULL,
                region TEXT NOT NULL,
                integrity_hash TEXT
            )
            """
        )
        image_path_info = next(
            (
                row
                for row in connection.execute(
                    "PRAGMA table_info(screenshot_evidence)"
                ).fetchall()
                if row[1] == "image_path"
            ),
            None,
        )
        if image_path_info is None:
            raise RuntimeError("screenshot_evidence is missing its image_path column")
        if image_path_info[3]:
            legacy_exists = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' "
                "AND name = 'screenshot_evidence_legacy'"
            ).fetchone()
            if legacy_exists is not None:
                raise RuntimeError(
                    "Unresolved screenshot_evidence_legacy table; refusing migration"
                )

            # Validate every legacy value before changing the schema. The caller
            # owns an atomic transaction, so invalid history is preserved intact.
            legacy_rows = connection.execute(
                "SELECT id, timestamp, region FROM screenshot_evidence ORDER BY id"
            ).fetchall()
            for record_id, timestamp, region_json in legacy_rows:
                try:
                    datetime.fromisoformat(timestamp)
                    self._decode_region_json(region_json)
                except (TypeError, ValueError) as exc:
                    raise ValueError(
                        f"Legacy screenshot evidence {record_id} is incompatible "
                        "with the current evidence contract"
                    ) from exc

            connection.execute(
                "ALTER TABLE screenshot_evidence RENAME TO screenshot_evidence_legacy"
            )
            connection.execute(
                """
                CREATE TABLE screenshot_evidence (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    image_path TEXT,
                    timestamp TEXT NOT NULL,
                    region TEXT NOT NULL,
                    integrity_hash TEXT
                )
                """
            )
            connection.execute(
                """
                INSERT INTO screenshot_evidence (
                    id, image_path, timestamp, region, integrity_hash
                )
                SELECT id, image_path, timestamp, region, integrity_hash
                FROM screenshot_evidence_legacy
                """
            )
            connection.execute("DROP TABLE screenshot_evidence_legacy")

        rows = connection.execute(
            "SELECT id, timestamp FROM screenshot_evidence"
        ).fetchall()
        for record_id, timestamp in rows:
            normalized = normalize_utc(datetime.fromisoformat(timestamp)).isoformat()
            if normalized != timestamp:
                connection.execute(
                    "UPDATE screenshot_evidence SET timestamp = ? WHERE id = ?",
                    (normalized, record_id),
                )

    @staticmethod
    def _require_shared_transaction(connection: sqlite3.Connection) -> None:
        """Reject a supplied connection that is not owned by an active transaction."""
        if not connection.in_transaction:
            raise RuntimeError("shared repository connection must be in an active transaction")

    def ensure_schema(self, connection: sqlite3.Connection) -> None:
        """Prepare this repository's schema inside the caller's active transaction."""
        self._require_shared_transaction(connection)
        self._ensure_table(connection)

    def save(
        self,
        evidence: VisualEvidence,
        *,
        connection: sqlite3.Connection | None = None,
        allow_missing_path: bool = False,
    ) -> int:
        """Persist screenshot metadata and return its ID.

        With no connection, this method owns one standalone transaction. When
        given a connection, it participates in the caller's transaction only.
        Pathless records are reserved for explicit legacy migrations.
        """
        if not isinstance(evidence, VisualEvidence):
            raise TypeError("evidence must be a VisualEvidence instance")
        if evidence.image_path is None and not allow_missing_path:
            raise ValueError("new screenshot evidence requires an image_path")
        if connection is None:
            with database.transaction() as owned_connection:
                return self._save(evidence, owned_connection)
        self._require_shared_transaction(connection)
        return self._save(evidence, connection)

    def _save(self, evidence: VisualEvidence, connection: sqlite3.Connection) -> int:
        self._ensure_table(connection)
        cursor = connection.execute(
            """
            INSERT INTO screenshot_evidence (
                image_path, timestamp, region, integrity_hash
            ) VALUES (?, ?, ?, ?)
            """,
            (
                str(evidence.image_path) if evidence.image_path is not None else None,
                normalize_utc(evidence.timestamp).isoformat(),
                json.dumps(evidence.region),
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

    def get_by_id(
        self,
        evidence_id: int,
        *,
        connection: sqlite3.Connection | None = None,
    ) -> VisualEvidence | None:
        """Return screenshot evidence, optionally reading inside a shared transaction."""
        self._validate_id(evidence_id)
        if connection is None:
            with database.transaction() as owned_connection:
                self._ensure_table(owned_connection)
                row = owned_connection.execute(
                    """
                    SELECT image_path, timestamp, region, integrity_hash
                    FROM screenshot_evidence WHERE id = ?
                    """,
                    (evidence_id,),
                ).fetchone()
        else:
            self._require_shared_transaction(connection)
            self._ensure_table(connection)
            row = connection.execute(
                """
                SELECT image_path, timestamp, region, integrity_hash
                FROM screenshot_evidence WHERE id = ?
                """,
                (evidence_id,),
            ).fetchone()
        return None if row is None else self._row_to_evidence(row)

    def get_all_with_ids(self) -> list[tuple[int, VisualEvidence]]:
        """Return screenshot evidence IDs with records in insertion order."""
        with database.transaction() as connection:
            self._ensure_table(connection)
            rows = connection.execute(
                """
                SELECT id, image_path, timestamp, region, integrity_hash
                FROM screenshot_evidence ORDER BY id ASC
                """
            ).fetchall()
        return [
            (int(row[0]), self._row_to_evidence(row[1:]))
            for row in rows
        ]

    def get_all(self) -> list[VisualEvidence]:
        """Return all screenshot evidence without storage metadata."""
        return [evidence for _, evidence in self.get_all_with_ids()]

    @staticmethod
    def _decode_region_json(region_json: str) -> tuple[int, int, int, int] | None:
        """Decode stored region JSON without coercing or changing historical values."""
        if not isinstance(region_json, str):
            raise TypeError("stored region must be a non-null JSON string")
        try:
            region_data = json.loads(region_json)
        except json.JSONDecodeError as exc:
            raise ValueError("stored region must contain valid JSON") from exc
        if region_data is None:
            return None
        if not isinstance(region_data, list):
            raise ValueError("stored region must be a JSON array or null")
        if len(region_data) != 4:
            raise ValueError("stored region must contain exactly four integers")
        if any(type(value) is not int for value in region_data):
            raise ValueError("stored region must contain exactly four integers")
        return (region_data[0], region_data[1], region_data[2], region_data[3])

    @staticmethod
    def _row_to_evidence(
        row: tuple[str | None, str, str, str | None],
    ) -> VisualEvidence:
        """Convert a SQLite row into the public VisualEvidence contract."""
        image_path, timestamp, region_json, integrity_hash = row
        region = ScreenshotRepository._decode_region_json(region_json)
        return VisualEvidence(
            image_path=Path(image_path) if image_path is not None else None,
            timestamp=normalize_utc(datetime.fromisoformat(timestamp)),
            region=region,
            integrity_hash=integrity_hash,
        )
