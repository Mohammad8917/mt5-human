"""SQLite repository for analysis reports.

Responsibility: Persist and retrieve AnalysisReport records using SQLite only.
Version: v1.00
Python: 3.13.17+
"""

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Any

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation
from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport
from mt5_human.storage import database
from mt5_human.storage.screenshot_repository import ScreenshotRepository


class AnalysisRepository:
    """Store and retrieve immutable analysis reports in SQLite."""

    def _ensure_table(self, connection: sqlite3.Connection) -> None:
        """Ensure evidence schema, then create or migrate the report table."""
        # SQLite requires the referenced table to exist even for NULL foreign keys.
        ScreenshotRepository()._ensure_table(connection)
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_json TEXT NOT NULL,
                evidence_id INTEGER NULL
                    REFERENCES screenshot_evidence(id)
            )
            """
        )
        columns = {
            str(row[1])
            for row in connection.execute(
                "PRAGMA table_info(analysis_reports)"
            ).fetchall()
        }
        if "evidence_id" not in columns:
            connection.execute(
                """
                ALTER TABLE analysis_reports
                ADD COLUMN evidence_id INTEGER NULL
                    REFERENCES screenshot_evidence(id)
                """
            )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_analysis_reports_evidence_id
            ON analysis_reports(evidence_id)
            """
        )

    def save(
        self,
        report: AnalysisReport,
        connection: sqlite3.Connection | None = None,
    ) -> int:
        """Persist a report, optionally inside a caller-owned transaction."""
        if not isinstance(report, AnalysisReport):
            raise TypeError("report must be an AnalysisReport instance")
        report_json = json.dumps(report.to_dict(), ensure_ascii=False)
        if connection is not None:
            return self._save_with_connection(report, report_json, connection)
        with closing(database.get_connection()) as owned_connection:
            with owned_connection:
                return self._save_with_connection(
                    report, report_json, owned_connection
                )

    def _save_with_connection(
        self,
        report: AnalysisReport,
        report_json: str,
        connection: sqlite3.Connection,
    ) -> int:
        """Insert using the supplied connection without committing it."""
        self._ensure_table(connection)
        cursor = connection.execute(
            """
            INSERT INTO analysis_reports (report_json, evidence_id)
            VALUES (?, ?)
            """,
            (report_json, report.evidence_id),
        )
        report_id = cursor.lastrowid
        if report_id is None:
            raise RuntimeError("SQLite did not return an analysis report ID")
        return int(report_id)

    @staticmethod
    def _validate_id(report_id: int) -> None:
        """Require a positive integer database identifier."""
        if isinstance(report_id, bool) or not isinstance(report_id, int):
            raise TypeError("report_id must be an integer")
        if report_id <= 0:
            raise ValueError("report_id must be positive")

    def get_by_id(self, report_id: int) -> AnalysisReport | None:
        """Return one analysis report by ID, or None when it does not exist."""
        self._validate_id(report_id)
        with closing(database.get_connection()) as connection:
            self._ensure_table(connection)
            row = connection.execute(
                "SELECT report_json, evidence_id FROM analysis_reports WHERE id = ?",
                (report_id,),
            ).fetchone()

        if row is None:
            return None

        return self._json_to_report(row[0], stored_evidence_id=row[1])

    def get_all_with_ids(self) -> list[tuple[int, AnalysisReport]]:
        """Return analysis report IDs with records in insertion order."""
        with closing(database.get_connection()) as connection:
            self._ensure_table(connection)
            rows = connection.execute(
                """
                SELECT id, report_json, evidence_id
                FROM analysis_reports
                ORDER BY id ASC
                """
            ).fetchall()

        return [
            (
                int(row[0]),
                self._json_to_report(row[1], stored_evidence_id=row[2]),
            )
            for row in rows
        ]

    def get_all(self) -> list[AnalysisReport]:
        """Return all analysis reports without storage metadata."""
        return [report for _, report in self.get_all_with_ids()]

    @staticmethod
    def _json_to_report(
        report_json: str,
        *,
        stored_evidence_id: int | None = None,
    ) -> AnalysisReport:
        """Rebuild reports, accepting legacy JSON without an evidence reference."""
        payload: dict[str, Any] = json.loads(report_json)
        payload_evidence_id = payload.get("evidence_id")
        if payload_evidence_id != stored_evidence_id:
            raise ValueError("Stored evidence_id does not match report JSON")
        observations = tuple(
            Observation(
                source=item["source"],
                timestamp=datetime.fromisoformat(item["timestamp"]),
                confidence=item["confidence"],
                data=item["data"],
            )
            for item in payload["observations"]
        )

        evidence_data = payload["evidence"]
        evidence = None
        if evidence_data is not None:
            region_data = evidence_data["region"]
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
            evidence = VisualEvidence(
                image_path=Path(evidence_data["image_path"]),
                timestamp=datetime.fromisoformat(evidence_data["timestamp"]),
                region=region,
                integrity_hash=evidence_data["integrity_hash"],
            )

        return AnalysisReport(
            observations=observations,
            conclusion=payload["conclusion"],
            evidence=evidence,
            timestamp=datetime.fromisoformat(payload["timestamp"]),
            evidence_id=stored_evidence_id,
        )
