"""Entry point for MT5-Human.

Responsibility: Start MT5, capture its live window, and run visual observation.
Version: v1.00
Python: 3.13.17+
"""

import logging
import time
from pathlib import Path

from mt5_human.core.application import Application
from mt5_human.desktop.screen_capture import ScreenCapture
from mt5_human.desktop.terminal_launcher import TerminalLauncher
from mt5_human.desktop.window_focus import WindowFocus
from mt5_human.desktop.window_manager import WindowManager

logger = logging.getLogger(__name__)

# Match the broker text visible in the user's current MT5 window title.
MT5_WINDOW_TITLE = "Metagold-Server"
WINDOW_START_TIMEOUT_SECONDS = 30.0
WINDOW_POLL_INTERVAL_SECONDS = 0.5


def _capture_live_terminal() -> Path:
    """Wait for the real MT5 window, maximize it, and save a screenshot."""
    manager = WindowManager()
    focus = WindowFocus()
    deadline = time.monotonic() + WINDOW_START_TIMEOUT_SECONDS
    window = None

    while time.monotonic() < deadline:
        window = manager.find_mt5_window(MT5_WINDOW_TITLE)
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

    # Refresh the geometry after maximizing; capture must use the new bounds.
    window = manager.find_mt5_window(MT5_WINDOW_TITLE)
    if window is None:
        raise SystemExit("MT5 window disappeared before screenshot capture")

    image_path = ScreenCapture().capture_window(window)
    if image_path is None:
        raise SystemExit("Unable to capture the MT5 window")

    logger.info("Live MT5 screenshot saved: %s", image_path)
    print(f"MT5_SCREENSHOT={image_path}")
    return image_path


def main() -> None:
    """Launch MT5 if needed, capture its live window, and analyze the image."""
    if not TerminalLauncher().launch():
        raise SystemExit("Unable to start or verify the MetaTrader 5 terminal")

    image_path = _capture_live_terminal()
    report = Application().run(image_path)
    print(f"MT5_ANALYSIS={report.conclusion}")


if __name__ == "__main__":
    main()
