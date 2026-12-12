"""Tests for the in-memory event distribution component.

Responsibility: Verify EventBus subscription, dispatch, failure isolation, and no-I/O behavior.
Version: v1.00
Python: 3.13.17+
"""

import builtins
from pathlib import Path
from typing import Any

from mt5_human.core.event_bus import EventBus


def test_subscribe_and_publish() -> None:
    bus = EventBus()
    received: list[Any] = []

    bus.subscribe("price.updated", received.append)
    bus.publish("price.updated", {"symbol": "EURUSD"})

    assert received == [{"symbol": "EURUSD"}]


def test_multiple_subscribers() -> None:
    bus = EventBus()
    received: list[tuple[int, Any]] = []

    for subscriber_id in range(3):
        bus.subscribe(
            "price.updated",
            lambda payload, identifier=subscriber_id: received.append(
                (identifier, payload)
            ),
        )

    bus.publish("price.updated", 1)

    assert received == [(0, 1), (1, 1), (2, 1)]


def test_unsubscribe() -> None:
    bus = EventBus()
    received: list[Any] = []

    bus.subscribe("price.updated", received.append)
    bus.unsubscribe("price.updated", received.append)
    bus.publish("price.updated", 1)

    assert received == []


def test_publish_unknown_event() -> None:
    EventBus().publish("unknown.event", {"value": 1})


def test_unsubscribe_nonexistent() -> None:
    bus = EventBus()

    bus.unsubscribe("unknown.event", lambda payload: None)


def test_handler_exception_does_not_stop_others(caplog) -> None:
    bus = EventBus()
    received: list[Any] = []

    def failing_handler(payload: Any) -> None:
        raise RuntimeError("handler failure")

    bus.subscribe("price.updated", failing_handler)
    bus.subscribe("price.updated", received.append)

    with caplog.at_level("ERROR"):
        bus.publish("price.updated", 42)

    assert received == [42]
    assert "Event handler failed for event type price.updated" in caplog.text


def test_event_bus_has_no_io(monkeypatch) -> None:
    def fail_on_io(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("EventBus must not perform I/O")

    monkeypatch.setattr(builtins, "open", fail_on_io)
    monkeypatch.setattr(Path, "open", fail_on_io)

    bus = EventBus()
    received: list[Any] = []
    bus.subscribe("test.event", received.append)
    bus.publish("test.event", "payload")
    bus.unsubscribe("test.event", received.append)

    assert received == ["payload"]

def test_unsubscribe_unregistered_handler_preserves_subscribers() -> None:
    bus = EventBus()
    received: list[Any] = []

    bus.subscribe("price.updated", received.append)
    bus.unsubscribe("price.updated", lambda payload: None)
    bus.publish("price.updated", 7)

    assert received == [7]


def test_unsubscribe_one_of_multiple_handlers_keeps_remaining_handler() -> None:
    bus = EventBus()
    received: list[Any] = []
    first_handler = received.append
    second_handler = lambda payload: received.append(payload * 2)

    bus.subscribe("price.updated", first_handler)
    bus.subscribe("price.updated", second_handler)
    bus.unsubscribe("price.updated", first_handler)
    bus.publish("price.updated", 7)

    assert received == [14]

