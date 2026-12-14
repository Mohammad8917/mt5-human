"""Entry point for MT5-Human.

Responsibility: Start MT5, capture its live window, and run visual observation.
Dependencies: logging; mt5_human.core.application; mt5_human.desktop.desktop_state; mt5_human.desktop.screen_capture; mt5_human.desktop.terminal_launcher; mt5_human.desktop.window_focus; mt5_human.desktop.window_manager; pathlib; time; typing
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import logging
import time
from pathlib import Path
from typing import Any

from mt5_human.core.application import Application
from mt5_human.desktop.desktop_state import DesktopState
from mt5_human.desktop.screen_capture import ScreenCapture
from mt5_human.desktop.terminal_launcher import TerminalLauncher
from mt5_human.desktop.window_focus import WindowFocus
from mt5_human.desktop.window_manager import (
    DEFAULT_TERMINAL_PATH,
    WindowInfo,
    WindowManager,
)

logger = logging.getLogger(__name__)

DEFAULT_WINDOW_TITLE = "MetaTrader 5"
DEFAULT_SCREENSHOT_DIRECTORY = Path("data/screenshots")
WINDOW_START_TIMEOUT_SECONDS = 30.0
WINDOW_POLL_INTERVAL_SECONDS = 0.5


def _capture_live_terminal(
    window_title: str,
    screenshot_directory: Path,
    terminal_path: Path = DEFAULT_TERMINAL_PATH,
) -> tuple[Path, WindowInfo, DesktopState]:
    """Wait for the configured MT5 process, maximize it, and capture its window."""
    manager = WindowManager(terminal_path)
    focus = WindowFocus()
    deadline = time.monotonic() + WINDOW_START_TIMEOUT_SECONDS
    window = None

    while time.monotonic() < deadline:
        window = manager.find_mt5_window(window_title)
        if window is not None:
            break
        time.sleep(WINDOW_POLL_INTERVAL_SECONDS)

    if window is None:
        raise SystemExit("MT5 process started, but its window was not found")

    if not focus.activate(window):
        raise SystemExit("Unable to maximize and activate the MT5 window")

    time.sleep(1.0)
    if not focus.is_active(window):
        raise SystemExit("MT5 window did not become the foreground window")

    # Refresh physical geometry after maximizing; capture must use the new bounds.
    refreshed_window = manager.find_mt5_window(window_title)
    if refreshed_window is None:
        raise SystemExit("MT5 window disappeared before screenshot capture")
    if (
        getattr(refreshed_window, "window_handle", None)
        != getattr(window, "window_handle", None)
        or getattr(refreshed_window, "process_id", None)
        != getattr(window, "process_id", None)
    ):
        raise SystemExit(
            "MT5 window identity changed before screenshot capture; refusing capture"
        )
    window = refreshed_window
    if not focus.is_active(window):
        raise SystemExit("MT5 window lost foreground before screenshot capture")

    capture = ScreenCapture(screenshot_directory)
    image_path = capture.capture_window(window)
    if image_path is None:
        raise SystemExit("Unable to capture the MT5 window")
    if capture.desktop_state is None:
        raise SystemExit("Desktop geometry could not be validated")

    logger.info("Live MT5 screenshot saved: %s", image_path)
    print(f"MT5_SCREENSHOT={image_path}")
    return image_path, window, capture.desktop_state


def _required_setting(settings: dict[str, Any], key: str, default: str) -> str:
    """Return a non-empty string setting or fail before starting external tools."""
    value = settings.get(key, default)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Configuration setting '{key}' must be a non-empty string")
    return value


def main() -> None:
    """Launch MT5, capture its configured window, and analyze the captured image."""
    application = Application()
    try:
        desktop_settings = application.config.get("desktop", {})
        if not isinstance(desktop_settings, dict):
            raise TypeError("Configuration section 'desktop' must be a mapping")

        terminal_path = Path(
            _required_setting(
                desktop_settings,
                "terminal_executable",
                str(DEFAULT_TERMINAL_PATH),
            )
        )
        window_title = _required_setting(
            desktop_settings,
            "window_title",
            DEFAULT_WINDOW_TITLE,
        )
        screenshot_directory = Path(
            _required_setting(
                desktop_settings,
                "screenshot_directory",
                str(DEFAULT_SCREENSHOT_DIRECTORY),
            )
        )

        if not TerminalLauncher(terminal_path).launch():
            raise SystemExit("Unable to start or verify the MetaTrader 5 terminal")

        image_path, window_info, desktop_state = _capture_live_terminal(
            window_title,
            screenshot_directory,
            terminal_path,
        )
        report = application.run(
            image_path,
            window_info=window_info,
            desktop_state=desktop_state,
        )
        print(f"MT5_ANALYSIS={report.conclusion}")

    finally:
        close = getattr(application, "close", None)
        if callable(close):
            close()


if __name__ == "__main__":
    main()
