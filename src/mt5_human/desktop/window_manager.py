"""MT5 window discovery.

Responsibility: Locate an MT5 window and return physical-pixel geometry.
Version: v1.00
Python: 3.13.17+
"""

import ctypes
import logging
import sys
from dataclasses import dataclass
from importlib import import_module
from typing import Any

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class WindowInfo:
    """Describe a desktop window in physical screen pixels."""

    title: str
    left: int
    top: int
    width: int
    height: int
    dpi_scale: float = 1.0
    window_handle: int | None = None


class WindowManager:
    """Find MetaTrader windows and normalize Windows geometry to physical pixels."""

    @staticmethod
    def _enable_per_monitor_dpi_awareness() -> None:
        """Request per-monitor-v2 coordinates before reading Windows geometry."""
        if sys.platform != "win32":
            return
        try:
            user32 = ctypes.windll.user32
            setter = getattr(user32, "SetProcessDpiAwarenessContext", None)
            if setter is not None and setter(ctypes.c_void_p(-4)):
                return

            # A host manifest may have fixed awareness before this module loaded.
            context_getter = getattr(user32, "GetThreadDpiAwarenessContext", None)
            awareness_getter = getattr(user32, "GetAwarenessFromDpiAwarenessContext", None)
            if (
                context_getter is not None
                and awareness_getter is not None
                and int(awareness_getter(context_getter())) == 2
            ):
                return
            raise RuntimeError(
                "Per-monitor DPI awareness is required for reliable MT5 coordinates"
            )
        except (AttributeError, OSError) as error:
            raise RuntimeError(
                "Unable to establish per-monitor DPI awareness for MT5 coordinates"
            ) from error

    @staticmethod
    def _physical_geometry(window: Any) -> tuple[int, int, int, int, float]:
        """Read the native outer window rectangle and its DPI when available."""
        hwnd = getattr(window, "_hWnd", None)
        if sys.platform == "win32" and hwnd is not None:
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            rect = wintypes.RECT()
            if not user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect)):
                raise OSError("GetWindowRect failed for the MT5 window")
            dpi_getter = getattr(user32, "GetDpiForWindow", None)
            dpi = int(dpi_getter(wintypes.HWND(hwnd))) if dpi_getter else 96
            scale = dpi / 96.0 if dpi > 0 else 1.0
            return (
                rect.left,
                rect.top,
                rect.right - rect.left,
                rect.bottom - rect.top,
                scale,
            )

        return window.left, window.top, window.width, window.height, 1.0

    def find_mt5_window(self, title: str = "MetaTrader 5") -> WindowInfo | None:
        """Return the first window matching title, or None when no match exists."""
        self._enable_per_monitor_dpi_awareness()
        pygetwindow: Any = import_module("pygetwindow")
        windows = pygetwindow.getWindowsWithTitle(title)

        if not windows:
            logger.warning("MT5 window not found: %s", title)
            return None

        window = windows[0]
        left, top, width, height, dpi_scale = self._physical_geometry(window)
        return WindowInfo(
            title=window.title,
            left=left,
            top=top,
            width=width,
            height=height,
            dpi_scale=dpi_scale,
            window_handle=(
                int(window._hWnd)
                if getattr(window, "_hWnd", None) is not None
                else None
            ),
        )
