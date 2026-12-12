"""Capture a screenshot of a specified desktop window.

Responsibility: Capture and save pixels within a supplied WindowInfo rectangle.
Version: v1.00
Python: 3.13.17+
"""

import logging
from datetime import datetime, timezone
from pathlib import Path

import mss
from mss import tools

from mt5_human.desktop.window_manager import WindowInfo

logger = logging.getLogger(__name__)


class ScreenCapture:
    """Capture desktop pixels for a previously identified window."""

    def __init__(self, output_dir: Path = Path("data/screenshots")) -> None:
        """Initialize the destination directory used for captured images."""
        self._output_dir = output_dir

    def capture_window(self, window: WindowInfo) -> Path | None:
        """Capture the window rectangle and return its saved PNG path."""
        try:
            if window.width <= 0 or window.height <= 0:
                raise ValueError("Window dimensions must be positive")

            self._output_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
            output_path = self._output_dir / f"mt5_{timestamp}.png"
            region = {
                "left": window.left,
                "top": window.top,
                "width": window.width,
                "height": window.height,
            }

            with mss.mss() as capture:
                screenshot = capture.grab(region)
                tools.to_png(screenshot.rgb, screenshot.size, output=str(output_path))

            return output_path
        except Exception:
            logger.exception("Failed to capture window screenshot: %s", window.title)
            return None
