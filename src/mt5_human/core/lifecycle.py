"""Coordinate the application's execution lifecycle through shared state.

Responsibility: Provide lifecycle operations over the single application state source.
Version: v1.00
Python: 3.13.17+
"""

from enum import Enum

from mt5_human.core.state_manager import AppState, StateManager


class LifecycleState(str, Enum):
    """Compatibility view of the execution lifecycle."""

    RUNNING = "RUNNING"
    STOPPED = "STOPPED"


class Lifecycle:
    """Expose start/stop operations without maintaining duplicate state."""

    def __init__(self, state_manager: StateManager | None = None) -> None:
        self._state_manager = state_manager if state_manager is not None else StateManager()

    @property
    def state_manager(self) -> StateManager:
        """Return the state manager that owns the authoritative state."""
        return self._state_manager

    def start(self) -> None:
        """Mark the shared application state as running."""
        self._state_manager.set_state(AppState.RUNNING)

    def stop(self) -> None:
        """Stop a running application without overwriting an ERROR state."""
        if self._state_manager.get_state() is AppState.RUNNING:
            self._state_manager.set_state(AppState.STOPPED)

    def get_state(self) -> LifecycleState:
        """Return the compatibility lifecycle view of the shared state."""
        if self._state_manager.get_state() is AppState.RUNNING:
            return LifecycleState.RUNNING
        return LifecycleState.STOPPED
