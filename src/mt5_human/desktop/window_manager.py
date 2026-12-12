"""MT5 window discovery.

Responsibility: Locate an MT5 window and return its geometry.
Version: v1.00
Python: 3.13.17+
"""

import logging
from dataclasses import dataclass
from importlib import import_module
from typing import Any

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class WindowInfo:
    """Describe the title and screen coordinates of a desktop window."""

    title: str
    left: int
    top: int
    width: int
    height: int


class WindowManager:
    """Find MetaTrader windows without capturing or interpreting their content."""

    def find_mt5_window(self, title: str = "MetaTrader 5") -> WindowInfo | None:
        """Return the first window matching title, or None when no match exists."""
        pygetwindow: Any = import_module("pygetwindow")
        windows = pygetwindow.getWindowsWithTitle(title)

        if not windows:
            logger.warning("MT5 window not found: %s", title)
            return None

        window = windows[0]
        return WindowInfo(
            title=window.title,
            left=window.left,
            top=window.top,
            width=window.width,
            height=window.height,
        )
