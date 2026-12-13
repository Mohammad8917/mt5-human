"""Regression tests for explicit subscription ownership and cleanup.

Responsibility: Verify application and state-manager subscription lifecycles.
Version: v1.00
Python: 3.13.17+
"""

from pathlib import Path

from mt5_human.core.application import Application
from mt5_human.core.state_manager import AppState, StateManager


def test_state_manager_unsubscribe_removes_only_one_registration() -> None:
    manager = StateManager()
    received: list[AppState] = []

    def handler(state: AppState) -> None:
        received.append(state)

    manager.subscribe(handler)
    manager.subscribe(handler)
    manager.unsubscribe(handler)
    manager.set_state(AppState.RUNNING)

    assert received == [AppState.RUNNING]


def test_state_manager_unsubscribe_is_idempotent() -> None:
    manager = StateManager()

    def handler(state: AppState) -> None:
        del state

    manager.unsubscribe(handler)
    manager.unsubscribe(handler)


def test_application_close_releases_its_state_subscription(tmp_path: Path) -> None:
    config_path = tmp_path / "application.yaml"
    config_path.write_text(
        "app:\n  name: mt5-human\n  version: '1.00'\n",
        encoding="utf-8",
    )
    state_manager = StateManager()
    app = Application(
        config_path=str(config_path),
        state_manager=state_manager,
    )
    received: list[AppState] = []
    app.event_bus.subscribe("application.state_changed", received.append)

    state_manager.set_state(AppState.RUNNING)
    app.close()
    app.close()
    state_manager.set_state(AppState.STOPPED)

    assert received == [AppState.RUNNING]
