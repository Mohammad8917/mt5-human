"""Manage application state and notify registered subscribers.

Responsibility: Manage application state only.
Dependencies: collections.abc; enum; logging; threading
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import logging
from collections.abc import Callable
from enum import Enum
from threading import RLock

logger = logging.getLogger(__name__)


class AppState(str, Enum):
    """Supported application lifecycle states."""

    IDLE = "idle"
    RUNNING = "running"
    STOPPED = "stopped"
    ERROR = "error"


StateChangeHandler = Callable[[AppState], None]


class StateManager:
    """Keep the current application state and notify subscribers on changes."""

    def __init__(self) -> None:
        self._state = AppState.IDLE
        self._subscribers: list[StateChangeHandler] = []
        self._lock = RLock()

    def get_state(self) -> AppState:
        """Return the current application state."""
        with self._lock:
            return self._state

    def set_state(self, new_state: AppState) -> None:
        """Update the state and notify subscribers when it actually changes."""
        if not isinstance(new_state, AppState):
            raise TypeError("new_state must be an AppState")

        with self._lock:
            if new_state is self._state:
                return
            self._state = new_state
            subscribers = tuple(self._subscribers)

        for handler in subscribers:
            try:
                handler(new_state)
            except Exception:
                logger.exception("State change subscriber failed")

    def subscribe(self, handler: StateChangeHandler) -> None:
        """Register a handler to receive subsequent state changes."""
        if not callable(handler):
            raise TypeError("handler must be callable")
        with self._lock:
            self._subscribers.append(handler)

    def unsubscribe(self, handler: StateChangeHandler) -> None:
        """Remove one matching subscription without affecting other handlers."""
        with self._lock:
            try:
                self._subscribers.remove(handler)
            except ValueError:
                return
