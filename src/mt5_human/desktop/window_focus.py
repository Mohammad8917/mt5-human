"""Manage foreground focus for an MT5 desktop window.

Responsibility: Check and activate the specified MT5 window without input events.
Version: v1.00
Python: 3.13.17+
"""

import logging
from importlib import import_module
from typing import Any

from mt5_human.desktop.window_manager import WindowInfo


logger = logging.getLogger(__name__)


class WindowFocus:
    """Check and activate an existing desktop window."""

    @staticmethod
    def _matches(window: Any, info: WindowInfo) -> bool:
        """Return whether a pygetwindow window matches the supplied metadata."""
        return (
            window.title == info.title
            and window.left == info.left
            and window.top == info.top
            and window.width == info.width
            and window.height == info.height
        )

    def is_active(self, window: WindowInfo) -> bool:
        """Return whether the supplied window is currently in the foreground."""
        try:
            pygetwindow: Any = import_module("pygetwindow")
            active_window = pygetwindow.getActiveWindow()
            return active_window is not None and self._matches(active_window, window)
        except Exception:
            logger.exception("Failed to determine whether the MT5 window is active")
            return False

    def activate(self, window: WindowInfo) -> bool:
        """Bring the matching window to the foreground without sending input."""
        try:
            pygetwindow: Any = import_module("pygetwindow")
            windows = pygetwindow.getWindowsWithTitle(window.title)
            target = next(
                (candidate for candidate in windows if self._matches(candidate, window)),
                None,
            )
            if target is None:
                logger.warning("MT5 window not found for activation: %s", window.title)
                return False

            target.activate()
            return True
        except Exception:
            logger.exception("Failed to activate the MT5 window: %s", window.title)
            return False
