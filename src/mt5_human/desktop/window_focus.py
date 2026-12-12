"""Manage foreground focus for an identified MT5 desktop window.

Responsibility: Check and activate the verified MT5 HWND/PID without input events.
Version: v1.00
Python: 3.13.17+
"""

import logging
from importlib import import_module
from typing import Any

from mt5_human.desktop.window_manager import WindowInfo, WindowManager

logger = logging.getLogger(__name__)


class WindowFocus:
    """Check and activate the exact native window returned by WindowManager."""

    @staticmethod
    def _matches(window: Any, info: WindowInfo) -> bool:
        """Match native handle and, when available, its owning process ID."""
        if info.window_handle is not None:
            if getattr(window, "_hWnd", None) != info.window_handle:
                return False
            if info.process_id is not None:
                try:
                    return (
                        WindowManager._window_process_id(info.window_handle)
                        == info.process_id
                    )
                except (OSError, RuntimeError):
                    logger.exception("Unable to verify the MT5 window process identity")
                    return False
            return True

        # Compatibility for callers constructing WindowInfo manually. The live
        # application path always receives a verified HWND/PID from WindowManager.
        return window.title == info.title

    def is_active(self, window: WindowInfo) -> bool:
        """Return whether the supplied native window is currently foreground."""
        try:
            pygetwindow: Any = import_module("pygetwindow")
            active_window = pygetwindow.getActiveWindow()
            return active_window is not None and self._matches(active_window, window)
        except Exception:
            logger.exception("Failed to determine whether the MT5 window is active")
            return False

    def activate(self, window: WindowInfo) -> bool:
        """Bring the exact matching native window to the foreground."""
        try:
            pygetwindow: Any = import_module("pygetwindow")
            windows = pygetwindow.getWindowsWithTitle(window.title)
            matches = [
                candidate
                for candidate in windows
                if self._matches(candidate, window)
            ]
            if not matches:
                logger.warning("MT5 window not found for activation: %s", window.title)
                return False
            if len(matches) != 1:
                logger.error(
                    "Expected one verified MT5 window for activation; found %d",
                    len(matches),
                )
                return False

            target = matches[0]
            target.maximize()
            target.activate()
            return True
        except Exception:
            logger.exception("Failed to activate the MT5 window: %s", window.title)
            return False
