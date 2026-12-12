"""Command-line dashboard for the MT5 Human application.

Responsibility: Display stored application status, observations, and reports in the CLI.
Version: v1.00
Python: 3.13.17+
"""

from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport
from mt5_human.storage.analysis_repository import AnalysisRepository
from mt5_human.storage.observation_repository import ObservationRepository


class Dashboard:
    """Render read-only storage summaries to the console."""

    def __init__(
        self,
        observation_repository: ObservationRepository | None = None,
        analysis_repository: AnalysisRepository | None = None,
    ) -> None:
        """Initialize the dashboard with repositories or their defaults."""
        self._observation_repository = (
            observation_repository or ObservationRepository()
        )
        self._analysis_repository = analysis_repository or AnalysisRepository()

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
        """Print up to limit observations in repository order."""
        observations = self._observation_repository.get_all()
        selected = observations[: max(limit, 0)]

        if not selected:
            print("No observations available.")
            return

        print(f"Observations ({len(selected)}):")
        for index, observation in enumerate(selected, start=1):
            print(
                f"{index}. source={observation.source} "
                f"confidence={observation.confidence:.2f} "
                f"timestamp={observation.timestamp.isoformat()} "
                f"data={observation.data}"
            )

    def show_reports(self, limit: int = 10) -> None:
        """Print up to limit analysis reports in repository order."""
        reports: list[AnalysisReport] = self._analysis_repository.get_all()
        selected = reports[: max(limit, 0)]

        if not selected:
            print("No analysis reports available.")
            return

        print(f"Analysis reports ({len(selected)}):")
        for index, report in enumerate(selected, start=1):
            print(
                f"{index}. conclusion={report.conclusion} "
                f"observations={len(report.observations)} "
                f"timestamp={report.timestamp.isoformat()}"
            )
