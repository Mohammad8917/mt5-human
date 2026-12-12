"""Distribute events to registered subscribers.

Responsibility: Distribute events to subscribers only.
Version: v1.00
Python: 3.13.17+
"""

import logging
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

EventHandler = Callable[[Any], None]


class EventBus:
    """Maintain in-memory event subscribers and dispatch published payloads."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[EventHandler]] = {}

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        """Register a handler for an event type."""
        self._subscribers.setdefault(event_type, []).append(handler)

    def unsubscribe(self, event_type: str, handler: EventHandler) -> None:
        """Remove a registered handler; ignore handlers that are not registered."""
        handlers = self._subscribers.get(event_type)
        if handlers is None:
            return

        try:
            handlers.remove(handler)
        except ValueError:
            return

        if not handlers:
            del self._subscribers[event_type]

    def publish(self, event_type: str, payload: Any) -> None:
        """Dispatch a payload to every handler registered for its event type."""
        for handler in tuple(self._subscribers.get(event_type, ())):
            try:
                handler(payload)
            except Exception:
                logger.exception("Event handler failed for event type %s", event_type)
