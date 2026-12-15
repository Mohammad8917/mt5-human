"""SQLite repository for analysis reports and relational screenshot evidence.

Responsibility: Persist immutable reports with validated foreign-key evidence links.
Dependencies: datetime; json; pathlib; sqlite3; typing; mt5_human.contracts.evidence; mt5_human.contracts.observations; mt5_human.contracts.time; mt5_human.intelligence.reasoning.analysis_report; mt5_human.storage.database; mt5_human.storage.screenshot_repository
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation
from mt5_human.contracts.time import normalize_utc
from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport
from mt5_human.storage import database
from mt5_human.storage.screenshot_repository import ScreenshotRepository


class AnalysisRepository:
    """Store and retrieve reports; report evidence is represented by a real FK.

    Standalone save owns its transaction. A supplied connection must already be
    inside the pipeline's transaction and is never committed by this repository.
    If a standalone report embeds VisualEvidence but has no evidence_id, save()
    persists that evidence in the same transaction and stores the generated ID.
    """

    def __init__(self) -> None:
        self._screenshot_repository = ScreenshotRepository()

    @staticmethod
    def _create_table(connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            CREATE TABLE analysis_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_json TEXT NOT NULL,
                evidence_id INTEGER NULL
                    REFERENCES screenshot_evidence(id) ON DELETE RESTRICT
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_analysis_reports_evidence_id "
            "ON analysis_reports(evidence_id)"
        )

    @staticmethod
    def _normalized_timestamp(value: str) -> str:
        return normalize_utc(datetime.fromisoformat(value)).isoformat()

    def _migrate_legacy_table(self, connection: sqlite3.Connection) -> None:
        """Rebuild legacy JSON-only reports and preserve IDs and embedded evidence."""
        legacy_exists = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' "
            "AND name = 'analysis_reports_legacy'"
        ).fetchone()
        if legacy_exists is not None:
            raise RuntimeError("Unresolved analysis_reports_legacy table; refusing migration")

        connection.execute("ALTER TABLE analysis_reports RENAME TO analysis_reports_legacy")
        self._create_table(connection)
        legacy_rows = connection.execute(
            "SELECT id, report_json FROM analysis_reports_legacy ORDER BY id"
        ).fetchall()

        for report_id, report_json in legacy_rows:
            payload: dict[str, Any] = json.loads(report_json)
            payload["timestamp"] = self._normalized_timestamp(payload["timestamp"])
            for item in payload.get("observations", []):
                item["timestamp"] = self._normalized_timestamp(item["timestamp"])

            evidence_data = payload.get("evidence")
            if evidence_data is not None:
                evidence_data["timestamp"] = self._normalized_timestamp(
                    evidence_data["timestamp"]
                )
            evidence_id = payload.get("evidence_id")
            if evidence_id is not None:
                existing = self._screenshot_repository.get_by_id(
                    evidence_id,
                    connection=connection,
                )
                if existing is None and evidence_data is None:
                    raise ValueError(
                        f"Legacy report {report_id} references missing evidence {evidence_id}"
                    )
                if existing is None:
                    evidence_id = None

            if evidence_data is not None and evidence_id is None:
                evidence_timestamp = self._normalized_timestamp(evidence_data["timestamp"])
                region = evidence_data.get("region")
                try:
                    legacy_evidence = VisualEvidence(
                        image_path=(
                            Path(evidence_data["image_path"])
                            if evidence_data.get("image_path") is not None
                            else None
                        ),
                        timestamp=datetime.fromisoformat(evidence_timestamp),
                        region=region,
                        integrity_hash=evidence_data.get("integrity_hash"),
                    )
                except (TypeError, ValueError) as exc:
                    raise ValueError(
                        f"Legacy analysis report {report_id} contains invalid evidence"
                    ) from exc
                evidence_id = self._screenshot_repository.save(
                    legacy_evidence,
                    connection=connection,
                    allow_missing_path=True,
                )

            try:
                legacy_observations = tuple(
                    Observation(
                        source=item["source"],
                        timestamp=normalize_utc(datetime.fromisoformat(item["timestamp"])),
                        confidence=item["confidence"],
                        data=item["data"],
                    )
                    for item in payload["observations"]
                )
                # Validate the complete D-02 report contract before persisting
                # any migrated representation. The enclosing transaction rolls
                # back the entire migration if a historical record is invalid.
                AnalysisReport(
                    observations=legacy_observations,
                    conclusion=payload["conclusion"],
                    timestamp=datetime.fromisoformat(payload["timestamp"]),
                    evidence_id=evidence_id,
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(
                    f"Legacy analysis report {report_id} is incompatible "
                    "with the current report contract"
                ) from exc

            payload["evidence_id"] = evidence_id
            connection.execute(
                """
                INSERT INTO analysis_reports (id, report_json, evidence_id)
                VALUES (?, ?, ?)
                """,
                (
                    report_id,
                    json.dumps(payload, ensure_ascii=False),
                    evidence_id,
                ),
            )

        connection.execute("DROP TABLE analysis_reports_legacy")
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_analysis_reports_evidence_id "
            "ON analysis_reports(evidence_id)"
        )
        violations = connection.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise RuntimeError(f"Foreign-key violations after report migration: {violations!r}")

    def _ensure_table(self, connection: sqlite3.Connection) -> None:
        """Create the current schema or migrate older JSON-only report tables."""
        self._screenshot_repository.ensure_schema(connection)
        foreign_keys_enabled = connection.execute("PRAGMA foreign_keys").fetchone()
        if foreign_keys_enabled != (1,):
            raise RuntimeError("AnalysisRepository requires SQLite foreign keys enabled")

        table_exists = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' "
            "AND name = 'analysis_reports'"
        ).fetchone()
        if table_exists is None:
            self._create_table(connection)
            return

        columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(analysis_reports)").fetchall()
        }
        foreign_keys = connection.execute(
            "PRAGMA foreign_key_list(analysis_reports)"
        ).fetchall()
        has_evidence_fk = any(
            row[2] == "screenshot_evidence" and row[3] == "evidence_id"
            for row in foreign_keys
        )
        if "evidence_id" not in columns or not has_evidence_fk:
            self._migrate_legacy_table(connection)
        else:
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_analysis_reports_evidence_id "
                "ON analysis_reports(evidence_id)"
            )

    @staticmethod
    def _require_shared_transaction(connection: sqlite3.Connection) -> None:
        """Reject a supplied connection that is not owned by an active transaction."""
        if not connection.in_transaction:
            raise RuntimeError("shared repository connection must be in an active transaction")

    def save(
        self,
        report: AnalysisReport,
        *,
        connection: sqlite3.Connection | None = None,
    ) -> int:
        """Persist a report and return its ID without committing a shared transaction."""
        if not isinstance(report, AnalysisReport):
            raise TypeError("report must be an AnalysisReport instance")
        if connection is None:
            with database.transaction() as owned_connection:
                return self._save(report, owned_connection)
        self._require_shared_transaction(connection)
        return self._save(report, connection)

    def _save(self, report: AnalysisReport, connection: sqlite3.Connection) -> int:
        self._ensure_table(connection)
        evidence_id = report.evidence_id
        if report.evidence is not None:
            if evidence_id is None:
                evidence_id = self._screenshot_repository.save(
                    report.evidence,
                    connection=connection,
                )
            else:
                stored = self._screenshot_repository.get_by_id(
                    evidence_id,
                    connection=connection,
                )
                if stored is None:
                    raise ValueError(f"evidence_id {evidence_id} does not exist")
                if stored != report.evidence:
                    raise ValueError("report evidence does not match its evidence_id")
        elif evidence_id is not None:
            exists = self._screenshot_repository.get_by_id(
                evidence_id,
                connection=connection,
            )
            if exists is None:
                raise ValueError(f"evidence_id {evidence_id} does not exist")

        payload = report.to_dict()
        payload["evidence_id"] = evidence_id
        cursor = connection.execute(
            """
            INSERT INTO analysis_reports (report_json, evidence_id)
            VALUES (?, ?)
            """,
            (json.dumps(payload, ensure_ascii=False), evidence_id),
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

    def _json_to_report(
        self,
        report_json: str,
        relational_evidence_id: int | None,
        connection: sqlite3.Connection,
    ) -> AnalysisReport:
        """Rebuild a report and verify its JSON ID agrees with its relational FK."""
        payload: dict[str, Any] = json.loads(report_json)
        json_evidence_id = payload.get("evidence_id")
        if json_evidence_id != relational_evidence_id:
            raise RuntimeError("Report JSON evidence_id does not match relational evidence_id")

        observations = tuple(
            Observation(
                source=item["source"],
                timestamp=normalize_utc(datetime.fromisoformat(item["timestamp"])),
                confidence=item["confidence"],
                data=item["data"],
            )
            for item in payload["observations"]
        )

        evidence = None
        if relational_evidence_id is not None:
            stored_evidence = self._screenshot_repository.get_by_id(
                relational_evidence_id,
                connection=connection,
            )
            if stored_evidence is None:
                raise RuntimeError(
                    f"Report references missing screenshot evidence {relational_evidence_id}"
                )
            if payload.get("evidence") is not None:
                evidence = stored_evidence

        return AnalysisReport(
            observations=observations,
            conclusion=payload["conclusion"],
            evidence=evidence,
            timestamp=normalize_utc(datetime.fromisoformat(payload["timestamp"])),
            evidence_id=relational_evidence_id,
        )

    def get_by_id(self, report_id: int) -> AnalysisReport | None:
        """Return one report and its relational evidence, or None when absent."""
        self._validate_id(report_id)
        with database.transaction() as connection:
            self._ensure_table(connection)
            row = connection.execute(
                """
                SELECT report_json, evidence_id
                FROM analysis_reports WHERE id = ?
                """,
                (report_id,),
            ).fetchone()
            report = (
                None
                if row is None
                else self._json_to_report(row[0], row[1], connection)
            )
        return report

    def get_all_with_ids(self) -> list[tuple[int, AnalysisReport]]:
        """Return report IDs and records in insertion order."""
        with database.transaction() as connection:
            self._ensure_table(connection)
            rows = connection.execute(
                """
                SELECT id, report_json, evidence_id
                FROM analysis_reports ORDER BY id ASC
                """
            ).fetchall()
            reports = [
                (
                    int(row[0]),
                    self._json_to_report(row[1], row[2], connection),
                )
                for row in rows
            ]
        return reports

    def get_all(self) -> list[AnalysisReport]:
        """Return all reports without storage metadata."""
        return [report for _, report in self.get_all_with_ids()]
