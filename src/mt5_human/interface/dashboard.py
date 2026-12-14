"""Read-only dashboard for stored MT5 visual observations and reports.

Responsibility: Route record-list and ID-based queries to their read-only panels.
Dependencies: mt5_human.contracts.evidence; mt5_human.contracts.observations; mt5_human.intelligence.reasoning.analysis_report; mt5_human.interface.analysis_panel; mt5_human.interface.terminal_panel; mt5_human.storage.analysis_repository; mt5_human.storage.observation_repository; mt5_human.storage.screenshot_repository
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation
from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport
from mt5_human.interface.analysis_panel import AnalysisPanel
from mt5_human.interface.terminal_panel import TerminalPanel
from mt5_human.storage.analysis_repository import AnalysisRepository
from mt5_human.storage.observation_repository import ObservationRepository
from mt5_human.storage.screenshot_repository import ScreenshotRepository


class Dashboard:
    """Render aggregate status and delegate ID-based views to focused panels."""

    def __init__(
        self,
        observation_repository: ObservationRepository | None = None,
        analysis_repository: AnalysisRepository | None = None,
        screenshot_repository: ScreenshotRepository | None = None,
    ) -> None:
        """Initialize read-only views over one shared repository graph."""
        self._observation_repository = (
            observation_repository
            if observation_repository is not None
            else ObservationRepository()
        )
        self._analysis_repository = (
            analysis_repository
            if analysis_repository is not None
            else AnalysisRepository()
        )
        self._screenshot_repository = (
            screenshot_repository
            if screenshot_repository is not None
            else ScreenshotRepository()
        )

    @property
    def observation_repository(self) -> ObservationRepository:
        """Expose the exact repository used by dashboard observation reads."""
        return self._observation_repository

    @property
    def analysis_repository(self) -> AnalysisRepository:
        """Expose the exact repository used by dashboard report reads."""
        return self._analysis_repository

    @property
    def screenshot_repository(self) -> ScreenshotRepository:
        """Expose the exact repository used by dashboard evidence reads."""
        return self._screenshot_repository

    def show_status(self) -> None:
        """Print the current observation and analysis report counts."""
        observations = self._observation_repository.get_all()
        reports = self._analysis_repository.get_all()

        if not observations and not reports:
            print("Application status: no stored observations or analysis reports.")
            return

        print("Application status:")
        print(f"Observations: {len(observations)}")
        print(f"Analysis reports: {len(reports)}")

    def show_observations(self, limit: int = 10) -> None:
        """Display recent observations with stable IDs."""
        TerminalPanel(
            self._observation_repository,
            self._screenshot_repository,
        ).show_recent_observations(
            limit,
            empty_message="No observations available.",
        )

    def show_reports(self, limit: int = 10) -> None:
        """Display recent reports with stable IDs."""
        AnalysisPanel(self._analysis_repository).show_recent_reports(
            limit,
            empty_message="No analysis reports available.",
        )

    def show_evidence(self, limit: int = 10) -> None:
        """Display recent screenshot evidence with stable IDs."""
        TerminalPanel(
            self._observation_repository,
            self._screenshot_repository,
        ).show_recent_evidence(limit)

    def show_observation_by_id(self, observation_id: int) -> Observation | None:
        """Retrieve and display one observation by its persistent identifier."""
        return TerminalPanel(
            self._observation_repository,
            self._screenshot_repository,
        ).show_observation_by_id(observation_id)

    def show_report_by_id(self, report_id: int) -> AnalysisReport | None:
        """Retrieve and display one report by its persistent identifier."""
        return AnalysisPanel(self._analysis_repository).show_report_by_id(report_id)

    def show_evidence_by_id(self, evidence_id: int) -> VisualEvidence | None:
        """Retrieve and display screenshot metadata by its persistent identifier."""
        return TerminalPanel(
            self._observation_repository,
            self._screenshot_repository,
        ).show_evidence_by_id(evidence_id)
