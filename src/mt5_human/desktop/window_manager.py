"""MT5 window discovery.

Responsibility: Locate the configured MT5 process window and return physical-pixel geometry.
Version: v1.00
Python: 3.13.17+
"""

import ctypes
import logging
import os
import sys
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_TERMINAL_PATH = Path(r"C:\Program Files\MetaTrader 5\terminal64.exe")
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


@dataclass(frozen=True)
class WindowInfo:
    """Describe a desktop window and its verified owning process."""

    title: str
    left: int
    top: int
    width: int
    height: int
    dpi_scale: float = 1.0
    window_handle: int | None = None
    process_id: int | None = None


class WindowManager:
    """Find only windows owned by the configured MT5 executable."""

    def __init__(
        self,
        executable_path: Path = DEFAULT_TERMINAL_PATH,
    ) -> None:
        """Store the exact executable identity expected for the MT5 window."""
        self._executable_path = Path(executable_path)

    @staticmethod
    def _normalize_executable_path(path: str | Path) -> str:
        """Normalize a Windows executable path for case-insensitive comparison."""
        return os.path.normcase(os.path.abspath(os.path.normpath(str(path))))

    @staticmethod
    def _window_process_id(window_handle: int) -> int:
        """Return the process ID that owns a native Windows window handle."""
        if sys.platform != "win32":
            raise RuntimeError("Native MT5 window identity is available only on Windows")

        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.GetWindowThreadProcessId.argtypes = [
            wintypes.HWND,
            ctypes.POINTER(wintypes.DWORD),
        ]
        user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        process_id = wintypes.DWORD()
        thread_id = user32.GetWindowThreadProcessId(
            wintypes.HWND(window_handle),
            ctypes.byref(process_id),
        )
        if not thread_id or not process_id.value:
            raise OSError("Unable to determine the process owning the MT5 window")
        return int(process_id.value)

    @staticmethod
    def _process_executable_path(process_id: int) -> Path:
        """Read a process executable path without relying on its window title."""
        if sys.platform != "win32":
            raise RuntimeError("Native MT5 process identity is available only on Windows")

        from ctypes import wintypes

        kernel32 = ctypes.windll.kernel32
        kernel32.OpenProcess.argtypes = [
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        ]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.LPWSTR,
            ctypes.POINTER(wintypes.DWORD),
        ]
        kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        process_handle = kernel32.OpenProcess(
            PROCESS_QUERY_LIMITED_INFORMATION,
            False,
            process_id,
        )
        if not process_handle:
            raise OSError(f"Unable to open MT5 candidate process {process_id}")

        try:
            buffer = ctypes.create_unicode_buffer(32768)
            buffer_size = wintypes.DWORD(len(buffer))
            success = kernel32.QueryFullProcessImageNameW(
                process_handle,
                0,
                buffer,
                ctypes.byref(buffer_size),
            )
            if not success:
                raise OSError(
                    f"Unable to read executable path for process {process_id}"
                )
            return Path(buffer.value)
        finally:
            kernel32.CloseHandle(process_handle)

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
        """Read DWM's visible frame bounds in physical screen coordinates."""
        hwnd = getattr(window, "_hWnd", None)
        if sys.platform == "win32" and hwnd is not None:
            from ctypes import wintypes

            native_handle = wintypes.HWND(hwnd)
            rect = wintypes.RECT()
            dwm_get_attribute = ctypes.windll.dwmapi.DwmGetWindowAttribute
            dwm_get_attribute.argtypes = [
                wintypes.HWND,
                wintypes.DWORD,
                ctypes.POINTER(wintypes.RECT),
                wintypes.DWORD,
            ]
            dwm_get_attribute.restype = ctypes.c_long
            result = dwm_get_attribute(
                native_handle,
                9,  # DWMWA_EXTENDED_FRAME_BOUNDS
                ctypes.byref(rect),
                ctypes.sizeof(rect),
            )
            if result != 0:
                raise OSError(
                    "DwmGetWindowAttribute failed for the MT5 visible frame "
                    f"(HRESULT 0x{result & 0xFFFFFFFF:08X})"
                )

            width = rect.right - rect.left
            height = rect.bottom - rect.top
            if width <= 0 or height <= 0:
                raise OSError("DWM returned invalid visible frame bounds for MT5")

            dpi_getter = getattr(ctypes.windll.user32, "GetDpiForWindow", None)
            dpi = int(dpi_getter(native_handle)) if dpi_getter else 96
            scale = dpi / 96.0 if dpi > 0 else 1.0
            return rect.left, rect.top, width, height, scale

        return window.left, window.top, window.width, window.height, 1.0

    def find_mt5_window(self, title: str = "MetaTrader 5") -> WindowInfo | None:
        """Return the unique title candidate owned by the configured executable.

        A title match is only a discovery hint. Native HWND, owning PID, and the
        process's full executable path establish identity. Ambiguous or
        unverifiable candidates fail closed instead of selecting the first one.
        """
        self._enable_per_monitor_dpi_awareness()
        pygetwindow: Any = import_module("pygetwindow")
        windows = pygetwindow.getWindowsWithTitle(title)

        if not windows:
            logger.warning("MT5 window not found: %s", title)
            return None

        expected_path = self._normalize_executable_path(self._executable_path)
        verified: list[tuple[Any, int]] = []
        for candidate in windows:
            hwnd = getattr(candidate, "_hWnd", None)
            if isinstance(hwnd, bool) or not isinstance(hwnd, int) or hwnd <= 0:
                raise RuntimeError(
                    "Cannot verify MT5 window identity: native window handle is unavailable"
                )
            try:
                process_id = self._window_process_id(hwnd)
                executable_path = self._process_executable_path(process_id)
            except Exception as error:
                logger.exception("Unable to verify an MT5 window candidate")
                raise RuntimeError(
                    "Cannot verify MT5 window identity; refusing title-only selection"
                ) from error

            if self._normalize_executable_path(executable_path) == expected_path:
                verified.append((candidate, process_id))

        if not verified:
            logger.warning(
                "No window matched configured MT5 executable: %s",
                self._executable_path,
            )
            return None

        if len(verified) != 1:
            raise RuntimeError(
                "Multiple windows belong to the configured MT5 executable; "
                "refusing ambiguous window selection"
            )

        window, process_id = verified[0]
        left, top, width, height, dpi_scale = self._physical_geometry(window)
        return WindowInfo(
            title=window.title,
            left=left,
            top=top,
            width=width,
            height=height,
            dpi_scale=dpi_scale,
            window_handle=int(window._hWnd),
            process_id=process_id,
        )
