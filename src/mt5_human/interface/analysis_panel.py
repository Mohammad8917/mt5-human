"""Read-only console display of stored analysis reports.

Responsibility: Display analysis report summaries without performing analysis.
Version: v1.00
Python: 3.13.17+
"""

from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport
from mt5_human.storage.analysis_repository import AnalysisRepository


class AnalysisPanel:
    """Render individual and recent analysis reports in the console."""

    def __init__(
        self,
        analysis_repository: AnalysisRepository | None = None,
    ) -> None:
        """Create the panel with an optional analysis repository."""
        self._analysis_repository = (
            analysis_repository
            if analysis_repository is not None
            else AnalysisRepository()
        )

    def show_report(self, report: AnalysisReport | None) -> None:
        """Print one analysis report, or a message when it is unavailable."""
        if report is None:
            print("No analysis report available.")
            return

        print("Analysis report:")
        print(f"  conclusion={report.conclusion}")
        print(f"  observations={len(report.observations)}")
        print(f"  timestamp={report.timestamp.isoformat()}")

        if report.evidence is None:
            print("  evidence=none")
        else:
            print(f"  evidence_path={report.evidence.image_path}")
            print(
                "  evidence_timestamp="
                f"{report.evidence.timestamp.isoformat()}"
            )
            print(f"  evidence_region={report.evidence.region}")
            print(f"  evidence_integrity_hash={report.evidence.integrity_hash}")

    def show_recent_reports(
        self,
        limit: int = 5,
        *,
        empty_message: str = "No stored analysis reports.",
    ) -> None:
        """Print up to limit most recent reports, newest first."""
        if limit < 0:
            raise ValueError("limit must be greater than or equal to zero")

        reports = self._analysis_repository.get_all()
        recent_reports = list(reversed(reports[-limit:])) if limit else []

        if not recent_reports:
            print(empty_message)
            return

        print(f"Recent analysis reports ({len(recent_reports)}):")
        for report in recent_reports:
            print(
                f"  conclusion={report.conclusion} "
                f"observations={len(report.observations)} "
                f"timestamp={report.timestamp.isoformat()}"
            )
