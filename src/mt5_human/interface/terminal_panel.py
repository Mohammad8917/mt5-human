"""Read-only display of MetaTrader desktop state and stored visual records.

Responsibility: Display terminal geometry, observations, and screenshot evidence.
Dependencies: mt5_human.contracts.evidence; mt5_human.contracts.observations; mt5_human.contracts.time; mt5_human.desktop.desktop_state; mt5_human.desktop.window_manager; mt5_human.storage.observation_repository; mt5_human.storage.screenshot_repository
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation
from mt5_human.contracts.time import to_display_timezone
from mt5_human.desktop.desktop_state import DesktopState
from mt5_human.desktop.window_manager import WindowInfo
from mt5_human.storage.observation_repository import ObservationRepository
from mt5_human.storage.screenshot_repository import ScreenshotRepository


class TerminalPanel:
    """Render terminal information and read-only persisted visual records."""

    def __init__(
        self,
        observation_repository: ObservationRepository | None = None,
        screenshot_repository: ScreenshotRepository | None = None,
    ) -> None:
        """Create the panel over the application's shared repositories."""
        self._observation_repository = (
            observation_repository
            if observation_repository is not None
            else ObservationRepository()
        )
        self._screenshot_repository = (
            screenshot_repository
            if screenshot_repository is not None
            else ScreenshotRepository()
        )

    def show_window_info(self, window: WindowInfo | None) -> None:
        """Print the supplied window geometry, or a not-found message."""
        if window is None:
            print("MetaTrader 5 window not found.")
            return

        print("MetaTrader 5 window:")
        print(f"  title={window.title}")
        print(f"  left={window.left}")
        print(f"  top={window.top}")
        print(f"  width={window.width}")
        print(f"  height={window.height}")
        print(f"  dpi_scale={window.dpi_scale}")

    def show_desktop_state(self, state: DesktopState | None) -> None:
        """Display virtual desktop dimensions and origin from the capture snapshot."""
        if state is None:
            print("Desktop state unavailable.")
            return
        print("Desktop state:")
        print(f"  screen_left={state.screen_left}")
        print(f"  screen_top={state.screen_top}")
        print(f"  screen_width={state.screen_width}")
        print(f"  screen_height={state.screen_height}")
        print(f"  dpi_scale={state.dpi_scale}")

    @staticmethod
    def show_observation(
        observation: Observation | None,
        *,
        record_id: int | None = None,
    ) -> None:
        """Display one observation and its persistent database identifier."""
        if observation is None:
            print("Observation not found.")
            return
        prefix = f"id={record_id} " if record_id is not None else ""
        print(
            f"Observation: {prefix}source={observation.source} "
            f"confidence={observation.confidence} "
            f"timestamp={to_display_timezone(observation.timestamp).isoformat()} "
            f"data={observation.data}"
        )

    @staticmethod
    def show_evidence(
        evidence: VisualEvidence | None,
        *,
        record_id: int | None = None,
    ) -> None:
        """Display one screenshot evidence record without opening or modifying it."""
        if evidence is None:
            print("Screenshot evidence not found.")
            return
        prefix = f"id={record_id} " if record_id is not None else ""
        print(
            f"Screenshot evidence: {prefix}path={evidence.image_path} "
            f"timestamp={to_display_timezone(evidence.timestamp).isoformat()} "
            f"region={evidence.region} "
            f"integrity_hash={evidence.integrity_hash}"
        )

    def show_recent_observations(
        self,
        limit: int = 5,
        *,
        empty_message: str = "No stored observations.",
    ) -> None:
        """Print up to limit recent observations with IDs, newest first."""
        if limit < 0:
            raise ValueError("limit must be greater than or equal to zero")

        records = self._observation_repository.get_all_with_ids()
        recent_records = list(reversed(records[-limit:])) if limit else []
        if not recent_records:
            print(empty_message)
            return

        print(f"Recent observations ({len(recent_records)}):")
        for record_id, observation in recent_records:
            self.show_observation(observation, record_id=record_id)

    def show_recent_evidence(self, limit: int = 5) -> None:
        """Print recent screenshot evidence with IDs suitable for later retrieval."""
        if limit < 0:
            raise ValueError("limit must be greater than or equal to zero")

        records = self._screenshot_repository.get_all_with_ids()
        recent_records = list(reversed(records[-limit:])) if limit else []
        if not recent_records:
            print("No stored screenshot evidence.")
            return

        print(f"Recent screenshot evidence ({len(recent_records)}):")
        for record_id, evidence in recent_records:
            self.show_evidence(evidence, record_id=record_id)

    def show_observation_by_id(self, observation_id: int) -> Observation | None:
        """Retrieve and display one observation by its persistent identifier."""
        observation = self._observation_repository.get_by_id(observation_id)
        self.show_observation(observation, record_id=observation_id)
        return observation

    def show_evidence_by_id(self, evidence_id: int) -> VisualEvidence | None:
        """Retrieve and display screenshot metadata by its persistent identifier."""
        evidence = self._screenshot_repository.get_by_id(evidence_id)
        self.show_evidence(evidence, record_id=evidence_id)
        return evidence
