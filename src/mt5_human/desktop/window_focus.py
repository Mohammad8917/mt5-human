"""Manage foreground focus for an identified MT5 desktop window.

Responsibility: Check and activate the verified MT5 HWND/PID without input events.
Version: v1.00
Python: 3.13.17+
"""

import ctypes
import logging
import sys
import time
from ctypes import wintypes
from importlib import import_module
from typing import Any

from mt5_human.desktop.window_manager import WindowInfo, WindowManager

logger = logging.getLogger(__name__)

SW_MAXIMIZE = 3
SW_RESTORE = 9
WINDOW_STATE_TIMEOUT_SECONDS = 2.0
WINDOW_STATE_POLL_INTERVAL_SECONDS = 0.05


class WindowFocus:
    """Check and activate the exact native window returned by WindowManager."""

    @staticmethod
    def _matches(window: Any, info: WindowInfo) -> bool:
        """Match native handle and its owning process ID."""
        if info.window_handle is None or info.process_id is None:
            return False
        if getattr(window, "_hWnd", None) != info.window_handle:
            return False
        try:
            return (
                WindowManager._window_process_id(info.window_handle)
                == info.process_id
            )
        except Exception:
            logger.exception("Unable to verify the MT5 window process identity")
            return False

    @staticmethod
    def _window_state(handle: int) -> tuple[bool, bool]:
        """Return the native minimized and maximized state for a valid HWND."""
        if sys.platform != "win32":
            raise RuntimeError("Native MT5 window state is available only on Windows")

        user32 = ctypes.windll.user32
        is_window = user32.IsWindow
        is_window.argtypes = [wintypes.HWND]
        is_window.restype = wintypes.BOOL
        is_iconic = user32.IsIconic
        is_iconic.argtypes = [wintypes.HWND]
        is_iconic.restype = wintypes.BOOL
        is_zoomed = user32.IsZoomed
        is_zoomed.argtypes = [wintypes.HWND]
        is_zoomed.restype = wintypes.BOOL

        native_handle = wintypes.HWND(handle)
        if not is_window(native_handle):
            raise OSError("The MT5 window handle is no longer valid")

        return bool(is_iconic(native_handle)), bool(is_zoomed(native_handle))

    @staticmethod
    def _show_window(handle: int, command: int) -> None:
        """Request a native window state transition for the verified HWND."""
        if sys.platform != "win32":
            raise RuntimeError("Native MT5 window control is available only on Windows")

        show_window = ctypes.windll.user32.ShowWindow
        show_window.argtypes = [wintypes.HWND, ctypes.c_int]
        show_window.restype = wintypes.BOOL
        # ShowWindow's return value reports the previous visibility, not success.
        # The caller must verify the resulting state through IsIconic/IsZoomed.
        show_window(wintypes.HWND(handle), command)

    @classmethod
    def _wait_for_state(
        cls,
        handle: int,
        *,
        minimized: bool,
        maximized: bool | None = None,
    ) -> bool:
        """Wait briefly for Windows to report the requested native window state."""
        deadline = time.monotonic() + WINDOW_STATE_TIMEOUT_SECONDS
        while True:
            try:
                current_minimized, current_maximized = cls._window_state(handle)
            except Exception:
                logger.exception("Unable to verify the MT5 window state")
                return False

            if (
                current_minimized is minimized
                and (
                    maximized is None
                    or current_maximized is maximized
                )
            ):
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(WINDOW_STATE_POLL_INTERVAL_SECONDS)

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
        """Restore, maximize, and foreground only the exact verified MT5 HWND."""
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

            handle = window.window_handle
            if handle is None:
                return False

            def identity_is_current(stage: str) -> bool:
                if self._matches(matches[0], window):
                    return True
                logger.error(
                    "MT5 window identity changed %s; refusing activation",
                    stage,
                )
                return False

            minimized, maximized = self._window_state(handle)
            if minimized:
                if not identity_is_current("before restore"):
                    return False
                self._show_window(handle, SW_RESTORE)
                if not self._wait_for_state(handle, minimized=False):
                    logger.error("MT5 window did not leave the minimized state")
                    return False
                if not identity_is_current("after restore"):
                    return False
                minimized, maximized = self._window_state(handle)

            if minimized:
                logger.error("MT5 window remains minimized; refusing activation")
                return False

            if not maximized:
                if not identity_is_current("before maximize"):
                    return False
                self._show_window(handle, SW_MAXIMIZE)
                if not self._wait_for_state(
                    handle,
                    minimized=False,
                    maximized=True,
                ):
                    logger.error("MT5 window did not become maximized")
                    return False
                if not identity_is_current("after maximize"):
                    return False

            if not identity_is_current("before foreground activation"):
                return False
            matches[0].activate()

            active_window = pygetwindow.getActiveWindow()
            if active_window is None or not self._matches(active_window, window):
                logger.error("MT5 window did not become the foreground window")
                return False

            minimized, maximized = self._window_state(handle)
            if minimized or not maximized:
                logger.error(
                    "MT5 window state changed during activation "
                    "(minimized=%s, maximized=%s)",
                    minimized,
                    maximized,
                )
                return False
            return True
        except Exception:
            logger.exception("Failed to activate the MT5 window: %s", window.title)
            return False
