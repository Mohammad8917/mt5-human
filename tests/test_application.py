"""Tests for application-level MT5 startup orchestration.

Responsibility: Verify configured MT5 startup and desktop activation behavior.
Version: v1.00
Python: 3.13.17+
"""

from pathlib import Path

from mt5_human.core.application import Application
from mt5_human.desktop.window_manager import WindowInfo


def test_initialize_mt5_starts_and_maximizes_window(
    monkeypatch,
    tmp_path: Path,
) -> None:
    config = tmp_path / "application.yaml"
    config.write_text(
        "desktop:\n"
        "  auto_start_mt5: true\n"
        "  executable_path: C:/MT5/terminal64.exe\n"
        "  window_title_contains: Broker MT5\n",
        encoding="utf-8",
    )
    calls: list[object] = []
    window = WindowInfo("Broker MT5 - XAUUSD,M5", 0, 0, 800, 600)

    class FakeLauncher:
        def __init__(self, executable_path: str | None) -> None:
            calls.append(("launcher", executable_path))

        def ensure_running(self) -> bool:
            calls.append("ensure_running")
            return True

    class FakeWindowManager:
        def find_mt5_window(self, title: str) -> WindowInfo:
            calls.append(("find", title))
            return window

    class FakeWindowFocus:
        def activate(self, found: WindowInfo) -> bool:
            calls.append(("activate", found))
            return True

    monkeypatch.setattr("mt5_human.core.application.MT5Launcher", FakeLauncher)
    monkeypatch.setattr("mt5_human.core.application.WindowManager", FakeWindowManager)
    monkeypatch.setattr("mt5_human.core.application.WindowFocus", FakeWindowFocus)

    Application(str(config))._initialize_mt5()

    assert calls == [
        ("launcher", "C:/MT5/terminal64.exe"),
        "ensure_running",
        ("find", "Broker MT5"),
        ("activate", window),
    ]


def test_initialize_mt5_respects_disabled_auto_start(
    monkeypatch,
    tmp_path: Path,
) -> None:
    config = tmp_path / "application.yaml"
    config.write_text("desktop:\n  auto_start_mt5: false\n", encoding="utf-8")

    monkeypatch.setattr(
        "mt5_human.core.application.MT5Launcher",
        lambda *args: (_ for _ in ()).throw(AssertionError("launcher must not run")),
    )

    Application(str(config))._initialize_mt5()
