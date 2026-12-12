"""Tests for application state management.

Responsibility: Verify StateManager state transitions, notifications, and no-I/O behavior.
Version: v1.00
Python: 3.13.17+
"""

import builtins
from pathlib import Path

from mt5_human.core.state_manager import AppState, StateManager


def test_initial_state_is_idle() -> None:
    manager = StateManager()

    assert manager.get_state() is AppState.IDLE


def test_set_state_changes_state() -> None:
    manager = StateManager()

    manager.set_state(AppState.RUNNING)

    assert manager.get_state() is AppState.RUNNING


def test_set_same_state_is_idempotent() -> None:
    manager = StateManager()
    received: list[AppState] = []
    manager.subscribe(received.append)

    manager.set_state(AppState.RUNNING)
    manager.set_state(AppState.RUNNING)

    assert received == [AppState.RUNNING]


def test_subscribe_receives_changes() -> None:
    manager = StateManager()
    received: list[AppState] = []
    manager.subscribe(received.append)

    manager.set_state(AppState.STOPPED)

    assert received == [AppState.STOPPED]


def test_multiple_subscribers() -> None:
    manager = StateManager()
    received: list[tuple[int, AppState]] = []

    for subscriber_id in range(3):
        manager.subscribe(
            lambda state, identifier=subscriber_id: received.append(
                (identifier, state)
            )
        )

    manager.set_state(AppState.ERROR)

    assert received == [
        (0, AppState.ERROR),
        (1, AppState.ERROR),
        (2, AppState.ERROR),
    ]


def test_no_io_in_state_manager(monkeypatch) -> None:
    def fail_on_io(*args: object, **kwargs: object) -> None:
        raise AssertionError("StateManager must not perform I/O")

    monkeypatch.setattr(builtins, "open", fail_on_io)
    monkeypatch.setattr(Path, "open", fail_on_io)

    manager = StateManager()
    received: list[AppState] = []
    manager.subscribe(received.append)
    manager.set_state(AppState.RUNNING)

    assert manager.get_state() is AppState.RUNNING
    assert received == [AppState.RUNNING]


def test_app_state_enum_values() -> None:
    assert AppState.IDLE.value == "idle"
    assert AppState.RUNNING.value == "running"
    assert AppState.STOPPED.value == "stopped"
    assert AppState.ERROR.value == "error"


def test_set_state_rejects_non_app_state_values() -> None:
    manager = StateManager()

    try:
        manager.set_state("running")  # type: ignore[arg-type]
    except TypeError as error:
        assert str(error) == "new_state must be an AppState"
    else:
        raise AssertionError("Expected TypeError for an invalid state")


def test_subscriber_failure_does_not_block_other_subscribers(caplog) -> None:
    manager = StateManager()
    received: list[AppState] = []

    def failing_subscriber(state: AppState) -> None:
        raise RuntimeError("subscriber failure")

    manager.subscribe(failing_subscriber)
    manager.subscribe(received.append)

    with caplog.at_level("ERROR", logger="mt5_human.core.state_manager"):
        manager.set_state(AppState.RUNNING)

    assert manager.get_state() is AppState.RUNNING
    assert received == [AppState.RUNNING]
    assert "State change subscriber failed" in caplog.text


def test_subscribe_rejects_non_callable_handler() -> None:
    manager = StateManager()

    try:
        manager.subscribe(None)  # type: ignore[arg-type]
    except TypeError as error:
        assert str(error) == "handler must be callable"
    else:
        raise AssertionError("Expected TypeError for a non-callable handler")
