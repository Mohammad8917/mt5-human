"""Tests for the MT5-Human application entry point.

Responsibility: Verify terminal startup precedes application startup.
Version: v1.00
Python: 3.13.17+
"""

import pytest

from mt5_human import main as main_module


def test_main_starts_mt5_before_application(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The terminal is ensured running before the application starts."""
    calls: list[str] = []

    class FakeLauncher:
        def launch(self) -> bool:
            calls.append("terminal")
            return True

    class FakeApplication:
        def run(self) -> None:
            calls.append("application")

    monkeypatch.setattr(main_module, "TerminalLauncher", FakeLauncher)
    monkeypatch.setattr(main_module, "Application", FakeApplication)

    main_module.main()

    assert calls == ["terminal", "application"]


def test_main_stops_when_mt5_cannot_be_started(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The application does not start when terminal startup cannot be verified."""

    class FakeLauncher:
        def launch(self) -> bool:
            return False

    class FakeApplication:
        def __init__(self) -> None:
            pytest.fail("Application must not be constructed")

    monkeypatch.setattr(main_module, "TerminalLauncher", FakeLauncher)
    monkeypatch.setattr(main_module, "Application", FakeApplication)

    with pytest.raises(SystemExit, match="Unable to start or verify"):
        main_module.main()
