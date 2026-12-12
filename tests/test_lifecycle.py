"""Tests for the internal lifecycle state manager.

Responsibility: Verify lifecycle state transitions and the no-I/O boundary.
Version: v1.00
Python: 3.13.17+
"""

import builtins
from pathlib import Path

from mt5_human.core.lifecycle import Lifecycle, LifecycleState
from mt5_human.core.state_manager import AppState, StateManager


def test_initial_state_is_stopped() -> None:
    lifecycle = Lifecycle()

    assert lifecycle.get_state() is LifecycleState.STOPPED


def test_start_changes_to_running() -> None:
    lifecycle = Lifecycle()

    result = lifecycle.start()

    assert result is None
    assert lifecycle.get_state() is LifecycleState.RUNNING


def test_stop_changes_to_stopped() -> None:
    lifecycle = Lifecycle()
    lifecycle.start()

    result = lifecycle.stop()

    assert result is None
    assert lifecycle.get_state() is LifecycleState.STOPPED


def test_start_is_idempotent() -> None:
    lifecycle = Lifecycle()

    lifecycle.start()
    lifecycle.start()

    assert lifecycle.get_state() is LifecycleState.RUNNING


def test_start_exclusive_rejects_an_already_running_application() -> None:
    lifecycle = Lifecycle()

    assert lifecycle.start_exclusive() is True
    assert lifecycle.start_exclusive() is False
    assert lifecycle.get_state() is LifecycleState.RUNNING


def test_stop_is_idempotent() -> None:
    lifecycle = Lifecycle()

    lifecycle.stop()
    lifecycle.stop()

    assert lifecycle.get_state() is LifecycleState.STOPPED


def test_get_state_returns_current() -> None:
    lifecycle = Lifecycle()

    assert lifecycle.get_state() is LifecycleState.STOPPED

    lifecycle.start()

    assert lifecycle.get_state() is LifecycleState.RUNNING

    lifecycle.stop()

    assert lifecycle.get_state() is LifecycleState.STOPPED


def test_lifecycle_and_state_manager_share_one_source_of_truth() -> None:
    state_manager = StateManager()
    lifecycle = Lifecycle(state_manager)

    lifecycle.start()
    assert state_manager.get_state() is AppState.RUNNING
    assert lifecycle.get_state() is LifecycleState.RUNNING

    state_manager.set_state(AppState.ERROR)
    lifecycle.stop()
    assert state_manager.get_state() is AppState.ERROR
    assert lifecycle.get_state() is LifecycleState.STOPPED


def test_lifecycle_has_no_io(monkeypatch) -> None:
    def fail_on_io(*args, **kwargs):
        raise AssertionError("Lifecycle must not perform I/O")

    monkeypatch.setattr(builtins, "open", fail_on_io)
    monkeypatch.setattr(Path, "open", fail_on_io)

    lifecycle = Lifecycle()
    lifecycle.start()
    lifecycle.get_state()
    lifecycle.stop()

    assert lifecycle.get_state() is LifecycleState.STOPPED
