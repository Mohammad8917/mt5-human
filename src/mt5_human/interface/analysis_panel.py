"""Read-only display of persisted analysis reports.

Responsibility: Display individual and recent analysis report records by stable ID.
Dependencies: mt5_human.contracts.time; mt5_human.intelligence.reasoning.analysis_report; mt5_human.storage.analysis_repository
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from mt5_human.contracts.time import to_display_timezone
from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport
from mt5_human.storage.analysis_repository import AnalysisRepository


class AnalysisPanel:
    """Render individual and recent analysis reports."""

    def __init__(
        self,
        analysis_repository: AnalysisRepository | None = None,
    ) -> None:
        """Create the panel over the application's shared analysis repository."""
        self._analysis_repository = (
            analysis_repository
            if analysis_repository is not None
            else AnalysisRepository()
        )

    @staticmethod
    def show_report(
        report: AnalysisReport | None,
        *,
        record_id: int | None = None,
    ) -> None:
        """Print one analysis report and its optional persistent identifier."""
        if report is None:
            print("No analysis report available.")
            return

        prefix = f"id={record_id} " if record_id is not None else ""
        print(f"Analysis report: {prefix}")
        print(f"  conclusion={report.conclusion}")
        print(f"  observations={len(report.observations)}")
        print(f"  timestamp={to_display_timezone(report.timestamp).isoformat()}")

        if report.evidence is None:
            print("  evidence=none")
        else:
            print(f"  evidence_path={report.evidence.image_path}")
            print(
                "  evidence_timestamp="
                f"{to_display_timezone(report.evidence.timestamp).isoformat()}"
            )
            print(f"  evidence_region={report.evidence.region}")
            print(f"  evidence_integrity_hash={report.evidence.integrity_hash}")

    def show_report_by_id(self, report_id: int) -> AnalysisReport | None:
        """Retrieve and display one report using its persistent identifier."""
        report = self._analysis_repository.get_by_id(report_id)
        self.show_report(report, record_id=report_id)
        return report

    def show_recent_reports(
        self,
        limit: int = 5,
        *,
        empty_message: str = "No stored analysis reports.",
    ) -> None:
        """Print up to limit recent reports with IDs, newest first."""
        if limit < 0:
            raise ValueError("limit must be greater than or equal to zero")

        records = self._analysis_repository.get_all_with_ids()
        recent_records = list(reversed(records[-limit:])) if limit else []
        if not recent_records:
            print(empty_message)
            return

        print(f"Recent analysis reports ({len(recent_records)}):")
        for record_id, report in recent_records:
            print(
                f"  id={record_id} conclusion={report.conclusion} "
                f"observations={len(report.observations)} "
                f"timestamp={to_display_timezone(report.timestamp).isoformat()}"
            )
