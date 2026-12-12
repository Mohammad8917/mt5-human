"""Tests for MT5 desktop window discovery.

Responsibility: Verify WindowInfo and WindowManager behavior.
Version: v1.00
Python: 3.13.17+
"""

import logging
import sys
from dataclasses import FrozenInstanceError
from types import SimpleNamespace

import pytest

from mt5_human.desktop.window_manager import WindowInfo, WindowManager


def test_window_info_retains_window_geometry() -> None:
    """WindowInfo stores the supplied title and coordinates."""
    info = WindowInfo(
        title="MetaTrader 5",
        left=10,
        top=20,
        width=1280,
        height=720,
    )

    assert info.title == "MetaTrader 5"
    assert (info.left, info.top, info.width, info.height) == (10, 20, 1280, 720)


def test_window_info_is_immutable() -> None:
    """WindowInfo fields cannot be reassigned."""
    info = WindowInfo("MetaTrader 5", 10, 20, 1280, 720)

    with pytest.raises(FrozenInstanceError):
        info.title = "Other window"


def test_find_mt5_window_returns_window_info(monkeypatch: pytest.MonkeyPatch) -> None:
    """A matching window is converted to WindowInfo."""
    window = SimpleNamespace(
        title="Broker - MetaTrader 5",
        left=10,
        top=20,
        width=1280,
        height=720,
    )
    fake_pygetwindow = SimpleNamespace(getWindowsWithTitle=lambda title: [window])
    monkeypatch.setitem(sys.modules, "pygetwindow", fake_pygetwindow)

    result = WindowManager().find_mt5_window()

    assert result == WindowInfo("Broker - MetaTrader 5", 10, 20, 1280, 720)


def test_find_mt5_window_passes_custom_title(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A caller-supplied title is passed to pygetwindow."""
    requested_titles: list[str] = []
    fake_pygetwindow = SimpleNamespace(
        getWindowsWithTitle=lambda title: requested_titles.append(title) or []
    )
    monkeypatch.setitem(sys.modules, "pygetwindow", fake_pygetwindow)

    result = WindowManager().find_mt5_window("MetaTrader")

    assert result is None
    assert requested_titles == ["MetaTrader"]


def test_find_mt5_window_returns_none_and_logs_warning(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """No matching window returns None and emits a warning."""
    fake_pygetwindow = SimpleNamespace(getWindowsWithTitle=lambda title: [])
    monkeypatch.setitem(sys.modules, "pygetwindow", fake_pygetwindow)

    with caplog.at_level(logging.WARNING):
        result = WindowManager().find_mt5_window()

    assert result is None
    assert "MT5 window not found: MetaTrader 5" in caplog.text
