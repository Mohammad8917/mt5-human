"""Capture a screenshot of a specified desktop window.

Responsibility: Capture and save pixels within a supplied WindowInfo rectangle.
Version: v1.00
Python: 3.13.17+
"""

import logging
from datetime import UTC, datetime
from pathlib import Path

import mss
from mss import tools

from mt5_human.desktop.desktop_state import DesktopState
from mt5_human.desktop.window_manager import WindowInfo

logger = logging.getLogger(__name__)


class ScreenCapture:
    """Capture desktop pixels for a previously identified window."""

    def __init__(self, output_dir: Path = Path("data/screenshots")) -> None:
        """Initialize the destination directory used for captured images."""
        self._output_dir = output_dir
        self._last_desktop_state: DesktopState | None = None

    @property
    def desktop_state(self) -> DesktopState | None:
        """Return the validated virtual-desktop snapshot from the last capture."""
        return self._last_desktop_state

    def capture_window(self, window: WindowInfo) -> Path | None:
        """Capture the window rectangle and return its saved PNG path."""
        try:
            if window.width <= 0 or window.height <= 0:
                raise ValueError("Window dimensions must be positive")

            self._output_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S_%fZ")
            output_path = self._output_dir / f"mt5_{timestamp}.png"
            region = {
                "left": window.left,
                "top": window.top,
                "width": window.width,
                "height": window.height,
            }

            with mss.mss() as capture:
                if not capture.monitors:
                    raise RuntimeError("MSS did not report a virtual desktop")
                desktop_state = DesktopState.from_monitor(capture.monitors[0], window)
                if not desktop_state.contains_window(window):
                    raise ValueError("MT5 window is not fully inside the virtual desktop")
                screenshot = capture.grab(region)
                if screenshot.size != (window.width, window.height):
                    raise OSError("Captured image dimensions do not match the window geometry")
                self._last_desktop_state = desktop_state
                tools.to_png(screenshot.rgb, screenshot.size, output=str(output_path))

            return output_path
        except Exception:
            self._last_desktop_state = None
            logger.exception("Failed to capture window screenshot: %s", window.title)
            return None
