"""Tests for MT5 desktop window discovery and screenshot capture.

Responsibility: Verify desktop window metadata and screenshot capture behavior.
Version: v1.00
Python: 3.13.17+
"""

import logging
import sys
from dataclasses import FrozenInstanceError
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from mt5_human.desktop.screen_capture import ScreenCapture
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


def test_screen_capture_saves_png_for_exact_window_region(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """ScreenCapture saves a PNG using the exact WindowInfo rectangle."""
    regions: list[dict[str, int]] = []
    screenshot = SimpleNamespace(rgb=b"pixel-data", size=(800, 600))

    class FakeCapture:
        def __enter__(self) -> "FakeCapture":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def grab(self, region: dict[str, int]) -> SimpleNamespace:
            regions.append(region)
            return screenshot

    def fake_to_png(rgb: bytes, size: tuple[int, int], output: str) -> None:
        assert rgb == b"pixel-data"
        assert size == (800, 600)
        Path(output).write_bytes(b"fake-png")

    monkeypatch.setattr("mt5_human.desktop.screen_capture.mss.mss", FakeCapture)
    monkeypatch.setattr("mt5_human.desktop.screen_capture.tools.to_png", fake_to_png)

    window = WindowInfo("MetaTrader 5", 100, 120, 800, 600)
    result = ScreenCapture(tmp_path / "screenshots").capture_window(window)

    assert result is not None
    assert result.parent == tmp_path / "screenshots"
    assert result.is_file()
    assert result.read_bytes() == b"fake-png"
    assert result.name.startswith("mt5_")
    assert result.suffix == ".png"
    assert regions == [{"left": 100, "top": 120, "width": 800, "height": 600}]


def test_screen_capture_returns_none_and_logs_on_capture_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A capture failure is logged and represented by None."""

    class FakeCapture:
        def __enter__(self) -> "FakeCapture":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def grab(self, region: dict[str, int]) -> Any:
            raise OSError("capture unavailable")

    monkeypatch.setattr("mt5_human.desktop.screen_capture.mss.mss", FakeCapture)

    with caplog.at_level(logging.ERROR):
        result = ScreenCapture(tmp_path).capture_window(
            WindowInfo("MetaTrader 5", 0, 0, 800, 600)
        )

    assert result is None
    assert "Failed to capture window screenshot" in caplog.text
    assert "capture unavailable" in caplog.text


def test_screen_capture_rejects_non_positive_dimensions(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Invalid window dimensions fail safely without creating an image."""
    with caplog.at_level(logging.ERROR):
        result = ScreenCapture(tmp_path).capture_window(
            WindowInfo("MetaTrader 5", 0, 0, 0, 600)
        )

    assert result is None
    assert "Window dimensions must be positive" in caplog.text
    assert not list(tmp_path.glob("*.png"))
