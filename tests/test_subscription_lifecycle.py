"""Regression tests for explicit subscription ownership and cleanup.

Responsibility: Verify application and state-manager subscription lifecycles.
Dependencies: mt5_human.core.application; mt5_human.core.state_manager; pathlib; pytest
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from pathlib import Path

import pytest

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
    app.subscribe("application.state_changed", received.append)

    state_manager.set_state(AppState.RUNNING)
    app.close()
    app.close()
    state_manager.set_state(AppState.STOPPED)

    assert received == [AppState.RUNNING]


def test_application_unsubscribe_releases_owned_event_handler(tmp_path: Path) -> None:
    config_path = tmp_path / "application.yaml"
    config_path.write_text(
        "app:\n  name: mt5-human\n  version: '1.00'\n",
        encoding="utf-8",
    )
    app = Application(config_path=str(config_path))
    received: list[object] = []

    def handler(payload: object) -> None:
        received.append(payload)

    app.subscribe("test.event", handler)
    app.unsubscribe("test.event", handler)
    app.event_bus.publish("test.event", "after-unsubscribe")

    assert received == []


def test_application_close_releases_all_owned_event_handlers(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "application.yaml"
    config_path.write_text(
        "app:\n  name: mt5-human\n  version: '1.00'\n",
        encoding="utf-8",
    )
    app = Application(config_path=str(config_path))
    received: list[object] = []

    def first_handler(payload: object) -> None:
        received.append(("first", payload))

    def second_handler(payload: object) -> None:
        received.append(("second", payload))

    app.subscribe("test.event", first_handler)
    app.subscribe("test.event", second_handler)
    app.close()
    app.close()
    app.event_bus.publish("test.event", "after-close")

    assert received == []
    with pytest.raises(RuntimeError, match="Application is closed"):
        app.subscribe("test.event", first_handler)


def test_application_unsubscribe_does_not_remove_external_subscription(
    tmp_path: Path,
) -> None:
    config_path = tmp_path / "application.yaml"
    config_path.write_text(
        "app:\n  name: mt5-human\n  version: '1.00'\n",
        encoding="utf-8",
    )
    app = Application(config_path=str(config_path))
    received: list[object] = []

    def external_handler(payload: object) -> None:
        received.append(payload)

    app.event_bus.subscribe("external.event", external_handler)
    app.unsubscribe("external.event", external_handler)
    app.event_bus.publish("external.event", "still-owned-externally")

    assert received == ["still-owned-externally"]
