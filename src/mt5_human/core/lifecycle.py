"""Manage the application's internal lifecycle state.

Responsibility: Manage only RUNNING and STOPPED lifecycle state.
Version: v1.00
Python: 3.13.17+
"""

from enum import Enum


class LifecycleState(str, Enum):
    """Supported internal lifecycle states."""

    RUNNING = "RUNNING"
    STOPPED = "STOPPED"


class Lifecycle:
    """Maintain an idempotent in-memory lifecycle state."""

    def __init__(self) -> None:
        self._state = LifecycleState.STOPPED

    def start(self) -> None:
        """Set the lifecycle state to RUNNING."""
        self._state = LifecycleState.RUNNING

    def stop(self) -> None:
        """Set the lifecycle state to STOPPED."""
        self._state = LifecycleState.STOPPED

    def get_state(self) -> LifecycleState:
        """Return the current lifecycle state."""
        return self._state
