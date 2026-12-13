"""Command-line dashboard for the MT5 Human application.

Responsibility: Display the aggregate read-only application status summary.
Version: v1.00
Python: 3.13.17+
"""

from mt5_human.interface.analysis_panel import AnalysisPanel
from mt5_human.interface.terminal_panel import TerminalPanel
from mt5_human.storage.analysis_repository import AnalysisRepository
from mt5_human.storage.observation_repository import ObservationRepository


class Dashboard:
    """Render aggregate status and delegate detailed views to their panels."""

    def __init__(
        self,
        observation_repository: ObservationRepository | None = None,
        analysis_repository: AnalysisRepository | None = None,
    ) -> None:
        """Initialize read-only views over the application's shared repositories."""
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
        """Display recent observations from the shared observation repository."""
        TerminalPanel(self._observation_repository).show_recent_observations(
            limit, empty_message="No observations available."
        )

    def show_reports(self, limit: int = 10) -> None:
        """Display recent reports from the shared analysis repository."""
        AnalysisPanel(self._analysis_repository).show_recent_reports(
            limit, empty_message="No analysis reports available."
        )
