"""SQLite repository for analysis reports.

Responsibility: Persist and retrieve AnalysisReport records using SQLite only.
Dependencies: contextlib; datetime; json; mt5_human.contracts.evidence; mt5_human.contracts.observations; mt5_human.intelligence.reasoning.analysis_report; mt5_human.storage; pathlib; sqlite3; typing
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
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


class AnalysisRepository:
    """Store and retrieve immutable analysis reports in SQLite."""

    def _ensure_table(self, connection: sqlite3.Connection) -> None:
        """Create the analysis reports table when it does not exist."""
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_json TEXT NOT NULL
            )
            """
        )

    def save(self, report: AnalysisReport) -> int:
        """Persist an analysis report and return its generated database ID."""
        if not isinstance(report, AnalysisReport):
            raise TypeError("report must be an AnalysisReport instance")

        report_json = json.dumps(report.to_dict(), ensure_ascii=False)
        with closing(database.get_connection()) as connection, connection:
            self._ensure_table(connection)
            cursor = connection.execute(
                "INSERT INTO analysis_reports (report_json) VALUES (?)",
                (report_json,),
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
                "SELECT report_json FROM analysis_reports WHERE id = ?",
                (report_id,),
            ).fetchone()

        if row is None:
            return None

        return self._json_to_report(row[0])

    def get_all_with_ids(self) -> list[tuple[int, AnalysisReport]]:
        """Return analysis report IDs with records in insertion order."""
        with closing(database.get_connection()) as connection:
            self._ensure_table(connection)
            rows = connection.execute(
                "SELECT id, report_json FROM analysis_reports ORDER BY id ASC"
            ).fetchall()

        return [(int(row[0]), self._json_to_report(row[1])) for row in rows]

    def get_all(self) -> list[AnalysisReport]:
        """Return all analysis reports without storage metadata."""
        return [report for _, report in self.get_all_with_ids()]

    @staticmethod
    def _json_to_report(report_json: str) -> AnalysisReport:
        """Rebuild the public AnalysisReport contract from stored JSON."""
        payload: dict[str, Any] = json.loads(report_json)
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
        )
