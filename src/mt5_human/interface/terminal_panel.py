"""Read-only display of MetaTrader desktop window and observations.

Responsibility: Display terminal window geometry and recent observations in the console.
Version: v1.00
Python: 3.13.17+
"""

from mt5_human.contracts.observations import Observation
from mt5_human.desktop.desktop_state import DesktopState
from mt5_human.desktop.window_manager import WindowInfo
from mt5_human.storage.observation_repository import ObservationRepository


class TerminalPanel:
    """Render terminal window information and stored observations."""

    def __init__(
        self,
        observation_repository: ObservationRepository | None = None,
    ) -> None:
        """Create the panel with an optional observation repository."""
        self._observation_repository = (
            observation_repository
            if observation_repository is not None
            else ObservationRepository()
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

    def show_recent_observations(
        self,
        limit: int = 5,
        *,
        empty_message: str = "No stored observations.",
    ) -> None:
        """Print up to limit most recent observations, newest first."""
        if limit < 0:
            raise ValueError("limit must be greater than or equal to zero")

        observations: list[Observation] = (
            self._observation_repository.get_all()
        )
        recent_observations = (
            list(reversed(observations[-limit:])) if limit else []
        )

        if not recent_observations:
            print(empty_message)
            return

        print(f"Recent observations ({len(recent_observations)}):")
        for observation in recent_observations:
            print(
                f"  source={observation.source} "
                f"confidence={observation.confidence} "
                f"timestamp={observation.timestamp.isoformat()} "
                f"data={observation.data}"
            )
