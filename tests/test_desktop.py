"""Tests for MT5 desktop window discovery and screenshot capture.

Responsibility: Verify desktop window metadata and screenshot capture behavior.
Version: v1.00
Python: 3.13.17+
"""

import ctypes
import logging
import os
import platform
import sys
from dataclasses import FrozenInstanceError
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, ClassVar, Self
from unittest.mock import Mock

import pytest

from mt5_human.desktop.desktop_state import DesktopState
from mt5_human.desktop.screen_capture import ScreenCapture
from mt5_human.desktop.window_focus import WindowFocus
from mt5_human.desktop.window_manager import WindowInfo, WindowManager

_NATIVE_THREAD_DPI_CONTEXT = WindowManager._enable_per_monitor_dpi_awareness


@pytest.fixture(autouse=True)
def isolate_native_dpi_awareness(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep discovery tests independent of the host thread DPI context."""
    from contextlib import nullcontext

    monkeypatch.setattr(
        WindowManager,
        "_enable_per_monitor_dpi_awareness",
        staticmethod(lambda: nullcontext()),
    )


def _fake_thread_dpi_apis(
    monkeypatch: pytest.MonkeyPatch,
    *,
    initial_context: int = 0x111,
    set_results: list[int] | None = None,
    verification_results: list[int] | None = None,
) -> tuple[SimpleNamespace, list[int], list[int]]:
    """Install deterministic thread-context API doubles and expose their state."""
    from mt5_human.desktop import window_manager as module

    monkeypatch.setattr(module.sys, "platform", "win32")
    state = {"current": initial_context}
    set_calls: list[int] = []
    comparisons: list[int] = []
    results = iter(set_results or [initial_context, 0xFFFFFFFFFFFFFFFC])
    verifications = iter(verification_results or [1, 1, 1])

    def set_context(context: Any) -> int:
        value = context.value
        set_calls.append(value)
        result = next(results)
        if result:
            state["current"] = value if value == 0xFFFFFFFFFFFFFFFC else initial_context
        return ctypes.c_void_p(result)

    def get_context() -> int:
        return state["current"]

    def contexts_equal(left: Any, right: Any) -> int:
        comparisons.append(1)
        return next(verifications)

    user32 = SimpleNamespace(
        SetThreadDpiAwarenessContext=set_context,
        GetThreadDpiAwarenessContext=get_context,
        AreDpiAwarenessContextsEqual=contexts_equal,
    )
    monkeypatch.setattr(
        module.ctypes,
        "windll",
        SimpleNamespace(user32=user32),
        raising=False,
    )
    return user32, set_calls, comparisons


def test_thread_dpi_context_is_set_verified_and_restored(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ctypes import wintypes

    _user32, calls, comparisons = _fake_thread_dpi_apis(monkeypatch)

    with _NATIVE_THREAD_DPI_CONTEXT():
        assert calls == [wintypes.HANDLE(-4).value]
    assert calls == [wintypes.HANDLE(-4).value, 0x111]
    assert len(comparisons) == 3


def test_find_mt5_window_holds_pmv2_for_discovery_and_restores_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ctypes import wintypes

    user32, calls, _comparisons = _fake_thread_dpi_apis(monkeypatch)
    monkeypatch.setattr(
        WindowManager,
        "_enable_per_monitor_dpi_awareness",
        staticmethod(_NATIVE_THREAD_DPI_CONTEXT),
    )
    window = SimpleNamespace(title="MetaTrader 5", _hWnd=321)

    def enumerate_windows(title: str) -> list[object]:
        assert user32.GetThreadDpiAwarenessContext() == wintypes.HANDLE(-4).value
        return [window]

    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getWindowsWithTitle=enumerate_windows),
    )
    monkeypatch.setattr(
        WindowManager,
        "_window_process_id",
        staticmethod(lambda handle: 456),
    )
    monkeypatch.setattr(
        WindowManager,
        "_process_executable_path",
        staticmethod(
            lambda process_id: Path(
                r"C:\\Program Files\\MetaTrader 5\\terminal64.exe"
            )
        ),
    )

    def physical_geometry(candidate: object) -> tuple[int, int, int, int, float]:
        assert user32.GetThreadDpiAwarenessContext() == wintypes.HANDLE(-4).value
        return 10, 20, 1280, 720, 1.0

    monkeypatch.setattr(
        WindowManager,
        "_physical_geometry",
        staticmethod(physical_geometry),
    )

    result = WindowManager().find_mt5_window()

    assert result is not None
    assert result.window_handle == 321
    assert user32.GetThreadDpiAwarenessContext() == 0x111
    assert len(calls) == 2


def test_thread_dpi_context_fails_when_verification_api_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from mt5_human.desktop import window_manager as module

    monkeypatch.setattr(module.sys, "platform", "win32")
    monkeypatch.setattr(
        module.ctypes,
        "windll",
        SimpleNamespace(user32=SimpleNamespace()),
        raising=False,
    )

    with pytest.raises(RuntimeError, match="lifecycle cannot be verified"), _NATIVE_THREAD_DPI_CONTEXT():
        pytest.fail("discovery must not run without DPI verification APIs")


def test_thread_dpi_context_setup_failure_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fake_thread_dpi_apis(monkeypatch, set_results=[0])

    with pytest.raises(RuntimeError, match="Unable to set the calling thread"), _NATIVE_THREAD_DPI_CONTEXT():
        pytest.fail("discovery must not run after DPI setup failure")


def test_thread_dpi_context_verification_failure_restores_previous_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _user32, calls, _comparisons = _fake_thread_dpi_apis(
        monkeypatch,
        verification_results=[0, 1, 1],
    )

    with pytest.raises(RuntimeError, match="Per-monitor-v2 DPI awareness is required"), _NATIVE_THREAD_DPI_CONTEXT():
        pytest.fail("unverified DPI context must not enter discovery")
    assert len(calls) == 2


def test_thread_dpi_context_rejects_unexpected_context_during_restore(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fake_thread_dpi_apis(
        monkeypatch,
        set_results=[0x111, 0x222],
        verification_results=[1, 0],
    )

    with pytest.raises(RuntimeError, match="displaced context was not PMv2"), _NATIVE_THREAD_DPI_CONTEXT():
        pass


def test_thread_dpi_context_is_restored_when_discovery_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _user32, calls, _comparisons = _fake_thread_dpi_apis(monkeypatch)

    with pytest.raises(ValueError, match="discovery failure"), _NATIVE_THREAD_DPI_CONTEXT():
        raise ValueError("discovery failure")
    assert len(calls) == 2


def test_thread_dpi_context_preserves_discovery_and_restore_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fake_thread_dpi_apis(monkeypatch, set_results=[0x111, 0])

    with pytest.raises(BaseExceptionGroup) as error, _NATIVE_THREAD_DPI_CONTEXT():
        raise ValueError("primary discovery failure")

    messages = [str(item) for item in error.value.exceptions]
    assert any("primary discovery failure" in message for message in messages)
    assert any("failed to restore" in message for message in messages)


def test_thread_dpi_context_restore_failure_is_reported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _user32, calls, _comparisons = _fake_thread_dpi_apis(
        monkeypatch,
        set_results=[0x111, 0],
    )

    with pytest.raises(RuntimeError, match="failed to restore the previous thread DPI context"), _NATIVE_THREAD_DPI_CONTEXT():
        pass
    assert len(calls) == 2


def test_window_info_retains_window_geometry() -> None:
    """WindowInfo stores the supplied title and coordinates."""
    info = WindowInfo(
        title="MetaTrader 5",
        left=10,
        top=20,
        width=1280,
        height=720,
    )

    assert info.title == "MetaTrader 5"
    assert (info.left, info.top, info.width, info.height) == (10, 20, 1280, 720)


def test_window_info_is_immutable() -> None:
    """WindowInfo fields cannot be reassigned."""
    info = WindowInfo("MetaTrader 5", 10, 20, 1280, 720)

    with pytest.raises(FrozenInstanceError):
        info.title = "Other window"


def test_find_mt5_window_returns_window_info(monkeypatch: pytest.MonkeyPatch) -> None:
    """A matching window is converted to WindowInfo."""
    window = SimpleNamespace(
        title="Broker - MetaTrader 5",
        left=10,
        top=20,
        width=1280,
        height=720,
        _hWnd=321,
    )
    monkeypatch.setattr(WindowManager, "_window_process_id", staticmethod(lambda hwnd: 456))
    monkeypatch.setattr(
        WindowManager,
        "_process_executable_path",
        staticmethod(
            lambda process_id: Path(
                r"C:\Program Files\MetaTrader 5\terminal64.exe"
            )
        ),
    )
    monkeypatch.setattr(
        WindowManager,
        "_physical_geometry",
        staticmethod(lambda candidate: (10, 20, 1280, 720, 1.0)),
    )
    fake_pygetwindow = SimpleNamespace(getWindowsWithTitle=lambda title: [window])
    monkeypatch.setitem(sys.modules, "pygetwindow", fake_pygetwindow)

    result = WindowManager().find_mt5_window()

    assert result == WindowInfo(
        "Broker - MetaTrader 5",
        10,
        20,
        1280,
        720,
        window_handle=321,
        process_id=456,
    )


@pytest.mark.skipif(sys.platform != "win32", reason="native DPI APIs require Windows")
def test_find_mt5_window_uses_native_physical_geometry_and_dpi(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Native Windows geometry is returned in physical pixels with its DPI scale."""
    from ctypes import wintypes

    from mt5_human.desktop import window_manager as window_manager_module


    get_dpi = Mock(return_value=144)
    fake_user32 = SimpleNamespace(
                GetDpiForWindow=get_dpi,
    )

    def get_frame_bounds(
        handle: object,
        attribute: int,
        pointer: object,
        size: int,
    ) -> int:
        rect = ctypes.cast(pointer, ctypes.POINTER(wintypes.RECT)).contents
        rect.left = 0
        rect.top = 0
        rect.right = 1366
        rect.bottom = 720
        return 0


    dwm_get_attribute = Mock(side_effect=get_frame_bounds)
    monkeypatch.setattr(
        window_manager_module.ctypes,
        "windll",
        SimpleNamespace(
            user32=fake_user32,
            dwmapi=SimpleNamespace(DwmGetWindowAttribute=dwm_get_attribute),
        ),
        raising=False,
    )
    window = SimpleNamespace(title="MetaTrader 5", _hWnd=321)
    monkeypatch.setattr(WindowManager, "_window_process_id", staticmethod(lambda hwnd: 456))
    monkeypatch.setattr(
        WindowManager,
        "_process_executable_path",
        staticmethod(
            lambda process_id: Path(
                r"C:\Program Files\MetaTrader 5\terminal64.exe"
            )
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getWindowsWithTitle=lambda title: [window]),
    )

    result = WindowManager().find_mt5_window()

    assert result == WindowInfo(
        "MetaTrader 5",
        0,
        0,
        1366,
        720,
        dpi_scale=1.5,
        window_handle=321,
        process_id=456,
    )
    assert get_dpi.argtypes == [wintypes.HWND]
    assert get_dpi.restype is wintypes.UINT
    assert get_dpi.call_count == 1
    assert get_dpi.call_args.args[0].value == 321




def test_window_process_id_reads_native_owner_pid(monkeypatch: pytest.MonkeyPatch) -> None:
    """The native HWND lookup returns the owning process identifier."""
    from ctypes import wintypes

    from mt5_human.desktop import window_manager as module

    def get_window_thread_process_id(
        handle: object,
        process_id_pointer: object,
    ) -> int:
        ctypes.cast(
            process_id_pointer,
            ctypes.POINTER(wintypes.DWORD),
        ).contents.value = 456
        return 12

    monkeypatch.setattr(module.sys, "platform", "win32")
    monkeypatch.setattr(
        module.ctypes,
        "windll",
        SimpleNamespace(
            user32=SimpleNamespace(
                GetWindowThreadProcessId=get_window_thread_process_id
            )
        ),
        raising=False,
    )

    assert WindowManager._window_process_id(321) == 456


def test_window_process_id_rejects_unowned_handle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A native API failure cannot produce a guessed process identifier."""
    from mt5_human.desktop import window_manager as module

    monkeypatch.setattr(module.sys, "platform", "win32")
    monkeypatch.setattr(
        module.ctypes,
        "windll",
        SimpleNamespace(
            user32=SimpleNamespace(GetWindowThreadProcessId=lambda handle, pointer: 0)
        ),
        raising=False,
    )

    with pytest.raises(OSError, match="process owning"):
        WindowManager._window_process_id(321)


def test_process_executable_path_reads_and_closes_process_handle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The full executable path is read and the native process handle is closed."""
    from mt5_human.desktop import window_manager as module

    calls: list[str] = []

    def query_image_path(
        process_handle: int,
        flags: int,
        buffer: Any,
        buffer_size: object,
    ) -> int:
        buffer.value = r"C:\Program Files\MetaTrader 5\terminal64.exe"
        return 1

    kernel32 = SimpleNamespace(
        OpenProcess=lambda access, inherit, process_id: 987,
        QueryFullProcessImageNameW=query_image_path,
        CloseHandle=lambda handle: calls.append(f"closed:{handle}") or 1,
    )
    monkeypatch.setattr(module.sys, "platform", "win32")
    monkeypatch.setattr(
        module.ctypes,
        "windll",
        SimpleNamespace(kernel32=kernel32),
        raising=False,
    )

    result = WindowManager._process_executable_path(456)

    assert result == Path(r"C:\Program Files\MetaTrader 5\terminal64.exe")
    assert calls == ["closed:987"]


def test_process_executable_path_fails_when_process_cannot_be_opened(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An inaccessible candidate process is not treated as a non-MT5 process."""
    from mt5_human.desktop import window_manager as module

    monkeypatch.setattr(module.sys, "platform", "win32")
    monkeypatch.setattr(
        module.ctypes,
        "windll",
        SimpleNamespace(
            kernel32=SimpleNamespace(
                OpenProcess=lambda access, inherit, pid: 0,
                QueryFullProcessImageNameW=lambda handle, flags, buffer, size: 0,
                CloseHandle=lambda handle: 1,
            )
        ),
        raising=False,
    )

    with pytest.raises(OSError, match="Unable to open MT5 candidate process"):
        WindowManager._process_executable_path(456)


def test_process_executable_path_closes_handle_when_query_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed executable-path query still releases its native process handle."""
    from mt5_human.desktop import window_manager as module

    calls: list[int] = []
    kernel32 = SimpleNamespace(
        OpenProcess=lambda access, inherit, process_id: 987,
        QueryFullProcessImageNameW=lambda handle, flags, buffer, size: 0,
        CloseHandle=lambda handle: calls.append(handle) or 1,
    )
    monkeypatch.setattr(module.sys, "platform", "win32")
    monkeypatch.setattr(
        module.ctypes,
        "windll",
        SimpleNamespace(kernel32=kernel32),
        raising=False,
    )

    with pytest.raises(OSError, match="Unable to read executable path"):
        WindowManager._process_executable_path(456)

    assert calls == [987]


def test_native_process_identity_is_rejected_off_windows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Windows process identity APIs are never emulated on another platform."""
    from mt5_human.desktop import window_manager as module

    monkeypatch.setattr(module.sys, "platform", "linux")

    with pytest.raises(RuntimeError, match="only on Windows"):
        WindowManager._window_process_id(321)
    with pytest.raises(RuntimeError, match="only on Windows"):
        WindowManager._process_executable_path(456)


def test_windows_executable_path_normalizes_repeated_backslashes() -> None:
    assert WindowManager._normalize_executable_path(
        r"C:\\Program Files\\MetaTrader 5\\terminal64.exe"
    ) == r"c:\program files\metatrader 5\terminal64.exe"


def test_windows_executable_path_normalizes_slashes_and_dot_segments() -> None:
    assert WindowManager._normalize_executable_path(
        "C:/Program Files/MetaTrader 5/bin/../terminal64.exe"
    ) == r"c:\program files\metatrader 5\terminal64.exe"


def test_windows_executable_path_comparison_is_case_insensitive() -> None:
    assert WindowManager._normalize_executable_path(
        r"C:\PROGRAM FILES\METATRADER 5\TERMINAL64.EXE"
    ) == WindowManager._normalize_executable_path(
        r"c:\Program Files\MetaTrader 5\terminal64.exe"
    )


def test_find_mt5_window_ignores_title_match_from_different_executable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A matching title is insufficient when the owning executable differs."""
    candidate = SimpleNamespace(title="Other Broker - MetaTrader 5", _hWnd=321)
    monkeypatch.setattr(WindowManager, "_window_process_id", staticmethod(lambda hwnd: 456))
    monkeypatch.setattr(
        WindowManager,
        "_process_executable_path",
        staticmethod(lambda process_id: Path(r"C:\\Other\\terminal64.exe")),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getWindowsWithTitle=lambda title: [candidate]),
    )

    assert WindowManager().find_mt5_window() is None


def test_find_mt5_window_rejects_multiple_windows_from_configured_executable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Multiple matching native windows are rejected instead of selecting index zero."""
    windows = [
        SimpleNamespace(title="MT5 account A", _hWnd=321),
        SimpleNamespace(title="MT5 account B", _hWnd=322),
    ]
    monkeypatch.setattr(
        WindowManager,
        "_window_process_id",
        staticmethod(lambda hwnd: hwnd + 1000),
    )
    monkeypatch.setattr(
        WindowManager,
        "_process_executable_path",
        staticmethod(
            lambda process_id: Path(r"C:\Program Files\MetaTrader 5\terminal64.exe")
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getWindowsWithTitle=lambda title: windows),
    )

    with pytest.raises(RuntimeError, match="Multiple windows"):
        WindowManager().find_mt5_window()



def test_find_mt5_window_fails_closed_when_process_path_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An inaccessible candidate process is never accepted from its title alone."""
    candidate = SimpleNamespace(title="MetaTrader 5", _hWnd=321)
    monkeypatch.setattr(WindowManager, "_window_process_id", staticmethod(lambda hwnd: 456))

    def fail_path(process_id: int) -> Path:
        raise OSError("process query access denied")

    monkeypatch.setattr(WindowManager, "_process_executable_path", staticmethod(fail_path))
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getWindowsWithTitle=lambda title: [candidate]),
    )

    with pytest.raises(RuntimeError, match="refusing title-only selection"):
        WindowManager().find_mt5_window()

def test_find_mt5_window_fails_closed_without_native_handle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A title-only candidate cannot be accepted as the configured MT5 process."""
    candidate = SimpleNamespace(title="MetaTrader 5", left=0, top=0, width=800, height=600)
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getWindowsWithTitle=lambda title: [candidate]),
    )

    with pytest.raises(RuntimeError, match="native window handle is unavailable"):
        WindowManager().find_mt5_window()

def test_find_mt5_window_passes_custom_title(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A caller-supplied title is passed to pygetwindow."""
    requested_titles: list[str] = []
    fake_pygetwindow = SimpleNamespace(
        getWindowsWithTitle=lambda title: requested_titles.append(title) or []
    )
    monkeypatch.setitem(sys.modules, "pygetwindow", fake_pygetwindow)

    result = WindowManager().find_mt5_window("MetaTrader")

    assert result is None
    assert requested_titles == ["MetaTrader"]


def test_find_mt5_window_returns_none_and_logs_warning(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """No matching window returns None and emits a warning."""
    fake_pygetwindow = SimpleNamespace(getWindowsWithTitle=lambda title: [])
    monkeypatch.setitem(sys.modules, "pygetwindow", fake_pygetwindow)

    with caplog.at_level(logging.WARNING):
        result = WindowManager().find_mt5_window()

    assert result is None
    assert "MT5 window not found: MetaTrader 5" in caplog.text


def test_screen_capture_saves_png_for_exact_window_region(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """ScreenCapture saves a PNG using the exact WindowInfo rectangle."""
    regions: list[dict[str, int]] = []
    screenshot = SimpleNamespace(rgb=b"pixel-data", size=(800, 600))

    class FakeCapture:
        monitors: ClassVar[list[dict[str, int]]] = [{"left": 0, "top": 0, "width": 1920, "height": 1080}]

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def grab(self, region: dict[str, int]) -> SimpleNamespace:
            regions.append(region)
            return screenshot

    def fake_to_png(rgb: bytes, size: tuple[int, int], output: str) -> None:
        assert rgb == b"pixel-data"
        assert size == (800, 600)
        Path(output).write_bytes(b"fake-png")

    monkeypatch.setattr("mt5_human.desktop.screen_capture.mss.mss", FakeCapture)
    monkeypatch.setattr("mt5_human.desktop.screen_capture.tools.to_png", fake_to_png)

    window = WindowInfo("MetaTrader 5", 100, 120, 800, 600)
    capture = ScreenCapture(tmp_path / "screenshots")
    result = capture.capture_window(window)

    assert result is not None
    assert result.parent == tmp_path / "screenshots"
    assert result.is_file()
    assert result.read_bytes() == b"fake-png"
    assert result.name.startswith("mt5_")
    assert result.suffix == ".png"
    assert regions == [{"left": 100, "top": 120, "width": 800, "height": 600}]
    assert capture.desktop_state is not None
    assert capture.desktop_state.screen_width == 1920
    assert capture.desktop_state.screen_height == 1080
    assert capture.desktop_state.window_info == window


@pytest.mark.skipif(sys.platform != "win32", reason="live MT5 desktop validation requires Windows")
@pytest.mark.skipif(
    os.environ.get("MT5_HUMAN_LIVE_DESKTOP") != "1",
    reason="set MT5_HUMAN_LIVE_DESKTOP=1 for explicit read-only live desktop validation",
)
def test_live_mt5_dwm_and_mss_coordinate_alignment(tmp_path: Path) -> None:
    """Capture the real MT5 window and report native display geometry without UI actions."""
    from PIL import Image

    import mss

    window = WindowManager().find_mt5_window()
    assert window is not None, "Configured MT5 window was not found"
    assert window.window_handle is not None
    assert window.process_id is not None
    assert window.width > 0 and window.height > 0

    capture = ScreenCapture(tmp_path / "live-mt5")
    image_path = capture.capture_window(window)
    assert image_path is not None, "MSS capture failed for the verified MT5 rectangle"
    assert capture.desktop_state is not None
    assert capture.desktop_state.contains_window(window)

    with Image.open(image_path) as screenshot:
        assert screenshot.size == (window.width, window.height)

    with mss.mss() as desktop:
        monitor_layout = [dict(monitor) for monitor in desktop.monitors]

    print(
        "LIVE_MT5_COORDINATE_EVIDENCE",
        {
            "windows_platform": platform.platform(),
            "windows_version": str(sys.getwindowsversion()),
            "window_handle": window.window_handle,
            "process_id": window.process_id,
            "dwm_physical_bounds": {
                "left": window.left,
                "top": window.top,
                "width": window.width,
                "height": window.height,
            },
            "window_dpi_scale": window.dpi_scale,
            "mss_monitors": monitor_layout,
            "captured_png_size": (window.width, window.height),
            "screenshot_path": str(image_path),
        },
    )


def test_screen_capture_handles_negative_virtual_origin_and_cross_monitor_window(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A window spanning monitors is captured in the virtual desktop coordinate space."""
    regions: list[dict[str, int]] = []
    screenshot = SimpleNamespace(rgb=b"cross-monitor-pixels", size=(1800, 900))

    class FakeCapture:
        monitors: ClassVar[list[dict[str, int]]] = [
            {"left": -1280, "top": -200, "width": 3200, "height": 1280}
        ]

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def grab(self, region: dict[str, int]) -> SimpleNamespace:
            regions.append(region)
            return screenshot

    def fake_to_png(rgb: bytes, size: tuple[int, int], output: str) -> None:
        assert rgb == b"cross-monitor-pixels"
        assert size == (1800, 900)
        Path(output).write_bytes(b"cross-monitor-png")

    monkeypatch.setattr("mt5_human.desktop.screen_capture.mss.mss", FakeCapture)
    monkeypatch.setattr("mt5_human.desktop.screen_capture.tools.to_png", fake_to_png)

    window = WindowInfo("MetaTrader 5", -100, 100, 1800, 900, dpi_scale=1.5)
    capture = ScreenCapture(tmp_path / "screenshots")
    result = capture.capture_window(window)

    assert result is not None
    assert result.read_bytes() == b"cross-monitor-png"
    assert regions == [{"left": -100, "top": 100, "width": 1800, "height": 900}]
    assert capture.desktop_state is not None
    assert (
        capture.desktop_state.screen_left,
        capture.desktop_state.screen_top,
        capture.desktop_state.screen_width,
        capture.desktop_state.screen_height,
    ) == (-1280, -200, 3200, 1280)
    assert capture.desktop_state.dpi_scale == 1.5


def test_screen_capture_rejects_window_outside_virtual_desktop(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    class FakeCapture:
        monitors: ClassVar[list[dict[str, int]]] = [{"left": 0, "top": 0, "width": 1920, "height": 1080}]

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def grab(self, region: dict[str, int]) -> Any:
            raise AssertionError("off-screen windows must not be captured")

    monkeypatch.setattr("mt5_human.desktop.screen_capture.mss.mss", FakeCapture)
    capture = ScreenCapture(tmp_path)

    with caplog.at_level(logging.ERROR):
        result = capture.capture_window(WindowInfo("MetaTrader 5", 1800, 100, 800, 600))

    assert result is None
    assert capture.desktop_state is None
    assert "not fully inside the virtual desktop" in caplog.text


def test_screen_capture_rejects_missing_virtual_monitor(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    class FakeCapture:
        monitors: ClassVar[list[dict[str, int]]] = []

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    monkeypatch.setattr("mt5_human.desktop.screen_capture.mss.mss", FakeCapture)
    with caplog.at_level(logging.ERROR):
        result = ScreenCapture(tmp_path).capture_window(
            WindowInfo("MetaTrader 5", 0, 0, 800, 600)
        )

    assert result is None
    assert "did not report a virtual desktop" in caplog.text


def test_screen_capture_rejects_mismatched_image_dimensions(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    class FakeCapture:
        monitors: ClassVar[list[dict[str, int]]] = [{"left": 0, "top": 0, "width": 1920, "height": 1080}]

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def grab(self, region: dict[str, int]) -> SimpleNamespace:
            return SimpleNamespace(rgb=b"pixels", size=(400, 300))

    monkeypatch.setattr("mt5_human.desktop.screen_capture.mss.mss", FakeCapture)
    with caplog.at_level(logging.ERROR):
        result = ScreenCapture(tmp_path).capture_window(
            WindowInfo("MetaTrader 5", 0, 0, 800, 600)
        )

    assert result is None
    assert "dimensions do not match" in caplog.text


def test_screen_capture_returns_none_and_logs_on_capture_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A capture failure is logged and represented by None."""

    class FakeCapture:
        monitors: ClassVar[list[dict[str, int]]] = [{"left": 0, "top": 0, "width": 1920, "height": 1080}]

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def grab(self, region: dict[str, int]) -> Any:
            raise OSError("capture unavailable")

    monkeypatch.setattr("mt5_human.desktop.screen_capture.mss.mss", FakeCapture)

    with caplog.at_level(logging.ERROR):
        result = ScreenCapture(tmp_path).capture_window(
            WindowInfo("MetaTrader 5", 0, 0, 800, 600)
        )

    assert result is None
    assert "Failed to capture window screenshot" in caplog.text
    assert "capture unavailable" in caplog.text


def test_screen_capture_rejects_non_positive_dimensions(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Invalid window dimensions fail safely without creating an image."""
    with caplog.at_level(logging.ERROR):
        result = ScreenCapture(tmp_path).capture_window(
            WindowInfo("MetaTrader 5", 0, 0, 0, 600)
        )

    assert result is None
    assert "Window dimensions must be positive" in caplog.text
    assert not list(tmp_path.glob("*.png"))


def test_desktop_state_rejects_non_positive_dimensions() -> None:
    with pytest.raises(ValueError, match="screen_width must be positive"):
        DesktopState(screen_width=0, screen_height=1080)


def test_desktop_state_rejects_incomplete_monitor_metadata() -> None:
    with pytest.raises(ValueError, match="monitor metadata is incomplete"):
        DesktopState.from_monitor(
            {"left": 0, "top": 0, "width": 1920},
            WindowInfo("MetaTrader 5", 0, 0, 800, 600),
        )


def test_desktop_state_rejects_naive_timestamp() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        DesktopState(screen_width=1920, screen_height=1080, timestamp=datetime.now())


def test_desktop_state_checks_virtual_desktop_bounds() -> None:
    state = DesktopState(screen_width=1920, screen_height=1080, screen_left=-1920)
    inside = WindowInfo("MetaTrader 5", -1800, 100, 800, 600)
    outside = WindowInfo("MetaTrader 5", 100, 100, 800, 600)
    assert state.contains_window(inside)
    assert not state.contains_window(outside)


@pytest.mark.parametrize(
    "window",
    [
        WindowInfo("MT5", -1281, -200, 800, 600),
        WindowInfo("MT5", -1280, -201, 800, 600),
        WindowInfo("MT5", 1920, 100, 1, 600),
        WindowInfo("MT5", 100, 1080, 800, 1),
    ],
)
def test_desktop_state_rejects_each_edge_outside_negative_origin_virtual_desktop(
    window: WindowInfo,
) -> None:
    state = DesktopState(
        screen_width=3200,
        screen_height=1280,
        screen_left=-1280,
        screen_top=-200,
    )

    assert not state.contains_window(window)


def test_desktop_state_is_frozen() -> None:
    """DesktopState fields cannot be reassigned."""
    state = DesktopState(screen_width=1920, screen_height=1080)

    with pytest.raises(FrozenInstanceError):
        state.screen_width = 1280


def test_desktop_state_preserves_positional_dpi_argument() -> None:
    state = DesktopState(1920, 1080, 1.5)
    assert state.dpi_scale == 1.5


def test_desktop_state_defaults() -> None:
    """DesktopState applies the documented optional-field defaults."""
    state = DesktopState(screen_width=1920, screen_height=1080)

    assert state.dpi_scale == 1.0
    assert state.window_info is None
    assert state.timestamp is not None


def test_to_dict_contains_fields() -> None:
    """to_dict includes every DesktopState field."""
    state = DesktopState(screen_width=1920, screen_height=1080)

    result = state.to_dict()

    assert set(result) == {
        "screen_width",
        "screen_height",
        "screen_left",
        "screen_top",
        "dpi_scale",
        "window_info",
        "timestamp",
    }
    assert result["screen_width"] == 1920
    assert result["screen_height"] == 1080
    assert result["screen_left"] == 0
    assert result["screen_top"] == 0
    assert result["dpi_scale"] == 1.0
    assert result["window_info"] is None
    assert isinstance(result["timestamp"], str)


def test_to_dict_with_window_info() -> None:
    """to_dict serializes WindowInfo into its field dictionary."""
    window = WindowInfo("MetaTrader 5", 10, 20, 1280, 720)
    state = DesktopState(
        screen_width=1920,
        screen_height=1080,
        window_info=window,
    )

    result = state.to_dict()

    assert result["window_info"] == {
        "title": "MetaTrader 5",
        "left": 10,
        "top": 20,
        "width": 1280,
        "height": 720,
        "dpi_scale": 1.0,
        "window_handle": None,
        "process_id": None,
    }


def test_to_dict_without_window_info() -> None:
    """to_dict represents an absent MT5 window as None."""
    state = DesktopState(screen_width=1920, screen_height=1080)

    assert state.to_dict()["window_info"] is None


def test_is_active_matches_native_window_handle(monkeypatch: pytest.MonkeyPatch) -> None:
    """A reused title cannot make a different native window appear active."""
    active = SimpleNamespace(title="MetaTrader 5", _hWnd=200)
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getActiveWindow=lambda: active),
    )

    assert not WindowFocus().is_active(
        WindowInfo(
            "MetaTrader 5",
            10,
            20,
            1280,
            720,
            window_handle=100,
            process_id=456,
        )
    )



def test_is_active_rejects_reused_handle_owned_by_different_process(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A matching HWND is insufficient if its current owner PID has changed."""
    active = SimpleNamespace(title="MetaTrader 5", _hWnd=321)
    monkeypatch.setattr(
        WindowManager,
        "_window_process_id",
        staticmethod(lambda handle: 999),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getActiveWindow=lambda: active),
    )

    assert not WindowFocus().is_active(
        WindowInfo(
            "MetaTrader 5",
            10,
            20,
            1280,
            720,
            window_handle=321,
            process_id=456,
        )
    )


def test_is_active_fails_closed_when_process_identity_cannot_be_verified(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A native process-inspection error cannot authorize foreground identity."""
    active = SimpleNamespace(title="MetaTrader 5", _hWnd=321)

    def fail_process_lookup(handle: int) -> int:
        raise OSError("process query access denied")

    monkeypatch.setattr(
        WindowManager,
        "_window_process_id",
        staticmethod(fail_process_lookup),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getActiveWindow=lambda: active),
    )

    assert not WindowFocus().is_active(
        WindowInfo(
            "MetaTrader 5",
            10,
            20,
            1280,
            720,
            window_handle=321,
            process_id=456,
        )
    )


def test_is_active_rejects_window_without_verified_process_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A matching handle without a stored PID is insufficient for focus checks."""
    active = SimpleNamespace(title="MetaTrader 5", _hWnd=321)
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getActiveWindow=lambda: active),
    )

    assert not WindowFocus().is_active(
        WindowInfo(
            "MetaTrader 5",
            10,
            20,
            1280,
            720,
            window_handle=321,
        )
    )

def test_is_active_returns_true_when_active(monkeypatch: pytest.MonkeyPatch) -> None:
    """The supplied window is active when its metadata matches the foreground window."""
    active = SimpleNamespace(title="MetaTrader 5", _hWnd=321)
    monkeypatch.setattr(
        WindowManager,
        "_window_process_id",
        staticmethod(lambda handle: 456),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getActiveWindow=lambda: active),
    )

    assert WindowFocus().is_active(
        WindowInfo(
            "MetaTrader 5",
            10,
            20,
            1280,
            720,
            window_handle=321,
            process_id=456,
        )
    )


def test_is_active_returns_false_when_inactive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A different foreground window is not reported as the MT5 window."""
    active = SimpleNamespace(
        title="Other application",
        _hWnd=200,
        left=10,
        top=20,
        width=1280,
        height=720,
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getActiveWindow=lambda: active),
    )

    assert not WindowFocus().is_active(
        WindowInfo(
            "MetaTrader 5",
            10,
            20,
            1280,
            720,
            window_handle=100,
            process_id=456,
        )
    )


def test_activate_restores_and_maximizes_verified_window(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Activation verifies native state transitions before foreground activation."""
    calls: list[str] = []
    states = iter([(False, False), (False, True), (False, True)])
    target = SimpleNamespace(
        title="MetaTrader 5",
        _hWnd=321,
        activate=lambda: calls.append("activate"),
    )
    monkeypatch.setattr(
        WindowManager,
        "_window_process_id",
        staticmethod(lambda handle: 456),
    )
    monkeypatch.setattr(
        WindowFocus,
        "_window_state",
        staticmethod(lambda handle: next(states)),
    )
    monkeypatch.setattr(
        WindowFocus,
        "_show_window",
        staticmethod(lambda handle, command: calls.append(f"show:{command}")),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(
            getWindowsWithTitle=lambda title: [target],
            getActiveWindow=lambda: target,
        ),
    )

    result = WindowFocus().activate(
        WindowInfo(
            "MetaTrader 5",
            10,
            20,
            1280,
            720,
            window_handle=321,
            process_id=456,
        )
    )

    assert result is True
    assert calls == ["show:3", "activate"]


def test_activate_restores_minimized_window_before_maximizing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A minimized MT5 window is restored and verified before maximizing."""
    calls: list[str] = []
    states = iter(
        [
            (True, False),
            (False, False),
            (False, False),
            (False, True),
            (False, True),
        ]
    )
    target = SimpleNamespace(
        title="MetaTrader 5",
        _hWnd=321,
        activate=lambda: calls.append("activate"),
    )
    monkeypatch.setattr(
        WindowManager,
        "_window_process_id",
        staticmethod(lambda handle: 456),
    )
    monkeypatch.setattr(
        WindowFocus,
        "_window_state",
        staticmethod(lambda handle: next(states)),
    )
    monkeypatch.setattr(
        WindowFocus,
        "_show_window",
        staticmethod(lambda handle, command: calls.append(f"show:{command}")),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(
            getWindowsWithTitle=lambda title: [target],
            getActiveWindow=lambda: target,
        ),
    )

    result = WindowFocus().activate(
        WindowInfo(
            "MetaTrader 5",
            10,
            20,
            1280,
            720,
            window_handle=321,
            process_id=456,
        )
    )

    assert result is True
    assert calls == ["show:9", "show:3", "activate"]


def test_activate_fails_closed_when_restore_does_not_complete(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A still-minimized window is never foreground-activated."""
    calls: list[str] = []
    target = SimpleNamespace(
        title="MetaTrader 5",
        _hWnd=321,
        activate=lambda: calls.append("activate"),
    )
    monkeypatch.setattr(
        WindowManager,
        "_window_process_id",
        staticmethod(lambda handle: 456),
    )
    monkeypatch.setattr(
        WindowFocus,
        "_window_state",
        staticmethod(lambda handle: (True, False)),
    )
    monkeypatch.setattr(
        WindowFocus,
        "_show_window",
        staticmethod(lambda handle, command: calls.append(f"show:{command}")),
    )
    monkeypatch.setattr(
        WindowFocus,
        "_wait_for_state",
        staticmethod(lambda handle, **expected: False),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getWindowsWithTitle=lambda title: [target]),
    )

    assert not WindowFocus().activate(
        WindowInfo(
            "MetaTrader 5",
            10,
            20,
            1280,
            720,
            window_handle=321,
            process_id=456,
        )
    )
    assert calls == ["show:9"]


def test_activate_fails_closed_when_maximize_does_not_complete(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A window that refuses to maximize is never reported as activated."""
    calls: list[str] = []
    target = SimpleNamespace(
        title="MetaTrader 5",
        _hWnd=321,
        activate=lambda: calls.append("activate"),
    )
    monkeypatch.setattr(
        WindowManager,
        "_window_process_id",
        staticmethod(lambda handle: 456),
    )
    monkeypatch.setattr(
        WindowFocus,
        "_window_state",
        staticmethod(lambda handle: (False, False)),
    )
    monkeypatch.setattr(
        WindowFocus,
        "_show_window",
        staticmethod(lambda handle, command: calls.append(f"show:{command}")),
    )
    monkeypatch.setattr(
        WindowFocus,
        "_wait_for_state",
        staticmethod(lambda handle, **expected: False),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getWindowsWithTitle=lambda title: [target]),
    )

    assert not WindowFocus().activate(
        WindowInfo(
            "MetaTrader 5",
            10,
            20,
            1280,
            720,
            window_handle=321,
            process_id=456,
        )
    )
    assert calls == ["show:3"]



@pytest.mark.parametrize(
    ("initial_state", "expected_stage"),
    [
        ((True, False), "before restore"),
        ((False, False), "before maximize"),
        ((False, True), "before foreground activation"),
    ],
)
def test_activate_rejects_window_identity_change_before_native_action(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    initial_state: tuple[bool, bool],
    expected_stage: str,
) -> None:
    """A reused HWND is never acted on after its owning PID changes."""
    calls: list[str] = []
    process_lookups = 0

    def current_process_id(handle: int) -> int:
        nonlocal process_lookups
        process_lookups += 1
        return 456 if process_lookups == 1 else 999

    target = SimpleNamespace(
        title="MetaTrader 5",
        _hWnd=321,
        activate=lambda: calls.append("activate"),
    )
    monkeypatch.setattr(
        WindowManager,
        "_window_process_id",
        staticmethod(current_process_id),
    )
    monkeypatch.setattr(
        WindowFocus,
        "_window_state",
        staticmethod(lambda handle: initial_state),
    )
    monkeypatch.setattr(
        WindowFocus,
        "_show_window",
        staticmethod(lambda handle, command: calls.append(f"show:{command}")),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(
            getWindowsWithTitle=lambda title: [target],
            getActiveWindow=lambda: target,
        ),
    )

    with caplog.at_level(logging.ERROR):
        result = WindowFocus().activate(
            WindowInfo(
                "MetaTrader 5",
                10,
                20,
                1280,
                720,
                window_handle=321,
                process_id=456,
            )
        )

    assert result is False
    assert calls == []
    assert expected_stage in caplog.text
    assert process_lookups == 2


def test_activate_returns_false_when_foreground_activation_is_denied(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A maximized window is not reported active when Windows keeps another foreground HWND."""
    target = SimpleNamespace(
        title="MetaTrader 5",
        _hWnd=321,
        activate=lambda: None,
    )
    other = SimpleNamespace(title="Other application", _hWnd=654)
    monkeypatch.setattr(
        WindowManager,
        "_window_process_id",
        staticmethod(lambda handle: 456 if handle == 321 else 789),
    )
    monkeypatch.setattr(
        WindowFocus,
        "_window_state",
        staticmethod(lambda handle: (False, True)),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(
            getWindowsWithTitle=lambda title: [target],
            getActiveWindow=lambda: other,
        ),
    )

    with caplog.at_level(logging.ERROR):
        result = WindowFocus().activate(
            WindowInfo(
                "MetaTrader 5",
                10,
                20,
                1280,
                720,
                window_handle=321,
                process_id=456,
            )
        )

    assert result is False
    assert "did not become the foreground window" in caplog.text


def test_activate_returns_false_on_error(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An activation exception is logged and returned as False."""

    def fail_activation() -> None:
        raise OSError("activation unavailable")

    target = SimpleNamespace(
        title="MetaTrader 5",
        _hWnd=321,
        activate=fail_activation,
    )
    monkeypatch.setattr(
        WindowFocus,
        "_window_state",
        staticmethod(lambda handle: (False, True)),
    )
    monkeypatch.setattr(
        WindowManager,
        "_window_process_id",
        staticmethod(lambda handle: 456),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getWindowsWithTitle=lambda title: [target]),
    )

    with caplog.at_level(logging.ERROR):
        result = WindowFocus().activate(
            WindowInfo(
                "MetaTrader 5",
                10,
                20,
                1280,
                720,
                window_handle=321,
                process_id=456,
            )
        )

    assert result is False
    assert "Failed to activate the MT5 window" in caplog.text
    assert "activation unavailable" in caplog.text




def test_is_active_returns_false_when_no_foreground_window(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A missing foreground window is not considered active."""
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getActiveWindow=lambda: None),
    )

    assert not WindowFocus().is_active(
        WindowInfo("MetaTrader 5", 10, 20, 1280, 720)
    )


def test_is_active_returns_false_when_window_inspection_raises(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Window inspection failures are logged and fail closed."""
    def fail_import(name: str) -> Any:
        raise OSError(f"cannot import {name}")

    monkeypatch.setattr(
        "mt5_human.desktop.window_focus.import_module",
        fail_import,
    )

    with caplog.at_level(logging.ERROR):
        result = WindowFocus().is_active(
            WindowInfo("MetaTrader 5", 10, 20, 1280, 720)
        )

    assert result is False
    assert "Failed to determine whether the MT5 window is active" in caplog.text


def test_activate_returns_false_when_matching_window_is_missing(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Activation does not target a window with a different title."""
    other = SimpleNamespace(title="Other application")
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getWindowsWithTitle=lambda title: [other]),
    )

    with caplog.at_level(logging.WARNING):
        result = WindowFocus().activate(
            WindowInfo("MetaTrader 5", 10, 20, 1280, 720)
        )

    assert result is False
    assert "MT5 window not found for activation" in caplog.text

@pytest.mark.parametrize("value", [True, "1920"])
def test_desktop_state_rejects_non_integer_screen_width(value: object) -> None:
    with pytest.raises(TypeError, match="screen_width must be an integer"):
        DesktopState(screen_width=value, screen_height=1080)  # type: ignore[arg-type]


@pytest.mark.parametrize("value", [False, 1.5])
def test_desktop_state_rejects_non_integer_screen_offsets(value: object) -> None:
    with pytest.raises(TypeError, match="screen_left must be an integer"):
        DesktopState(
            screen_width=1920,
            screen_height=1080,
            screen_left=value,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("value", [True, "1.5"])
def test_desktop_state_rejects_non_numeric_dpi_scale(value: object) -> None:
    with pytest.raises(TypeError, match="dpi_scale must be a positive finite number"):
        DesktopState(
            screen_width=1920,
            screen_height=1080,
            dpi_scale=value,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("value", [float("nan"), float("inf"), 0.0, -1.0])
def test_desktop_state_rejects_non_positive_or_non_finite_dpi(value: float) -> None:
    with pytest.raises(ValueError, match="dpi_scale must be a positive finite number"):
        DesktopState(screen_width=1920, screen_height=1080, dpi_scale=value)

def test_desktop_state_rejects_timezone_with_undefined_offset() -> None:
    from datetime import tzinfo

    class UndefinedOffset(tzinfo):
        def utcoffset(self, dt: datetime | None):
            return None

        def dst(self, dt: datetime | None):
            return None

    timestamp = datetime(2026, 1, 1, tzinfo=UndefinedOffset())

    with pytest.raises(ValueError, match="timezone-aware"):
        DesktopState(
            screen_width=1920,
            screen_height=1080,
            timestamp=timestamp,
        )


@pytest.mark.parametrize(
    "window",
    [
        WindowInfo("MT5", 0, 0, 0, 600),
        WindowInfo("MT5", 0, 0, 800, 0),
        WindowInfo("MT5", -1, 0, 800, 600),
        WindowInfo("MT5", 0, -1, 800, 600),
        WindowInfo("MT5", 1500, 0, 800, 600),
        WindowInfo("MT5", 0, 900, 800, 600),
    ],
)
def test_desktop_state_rejects_each_out_of_bounds_window_edge(
    window: WindowInfo,
) -> None:
    state = DesktopState(1920, 1080)

    assert not state.contains_window(window)


def test_non_windows_dpi_awareness_is_a_noop(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    from mt5_human.desktop import window_manager as window_manager_module

    monkeypatch.setattr(
        window_manager_module,
        "sys",
        SimpleNamespace(platform="linux"),
    )

    with _NATIVE_THREAD_DPI_CONTEXT():
        pass


def test_find_mt5_window_fails_closed_before_enumeration_when_dpi_setup_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Window discovery must not run when exact PMv2 awareness is unavailable."""
    calls: list[str] = []

    def fail_dpi_setup() -> None:
        calls.append("dpi")
        raise RuntimeError("Per-monitor-v2 DPI context is required")

    def enumerate_windows(title: str) -> list[object]:
        calls.append("enumerate")
        return []

    monkeypatch.setattr(
        WindowManager,
        "_enable_per_monitor_dpi_awareness",
        staticmethod(fail_dpi_setup),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getWindowsWithTitle=enumerate_windows),
    )

    with pytest.raises(
        RuntimeError,
        match="Per-monitor-v2 DPI context is required",
    ):
        WindowManager().find_mt5_window()

    assert calls == ["dpi"]


@pytest.mark.skipif(sys.platform != "win32", reason="native DPI APIs require Windows")
def test_native_window_geometry_fails_when_dwm_query_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    from mt5_human.desktop import window_manager as window_manager_module

    fake_user32 = SimpleNamespace(
            )
    fake_dwm = SimpleNamespace(
        DwmGetWindowAttribute=Mock(return_value=0x80004005),
    )
    monkeypatch.setattr(
        window_manager_module.ctypes,
        "windll",
        SimpleNamespace(user32=fake_user32, dwmapi=fake_dwm),
        raising=False,
    )
    window = SimpleNamespace(title="MetaTrader 5", _hWnd=321)
    monkeypatch.setattr(WindowManager, "_window_process_id", staticmethod(lambda hwnd: 456))
    monkeypatch.setattr(
        WindowManager,
        "_process_executable_path",
        staticmethod(
            lambda process_id: Path(
                r"C:\Program Files\MetaTrader 5\terminal64.exe"
            )
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getWindowsWithTitle=lambda title: [window]),
    )

    with pytest.raises(OSError, match="DwmGetWindowAttribute failed"):
        WindowManager().find_mt5_window()


@pytest.mark.skipif(sys.platform != "win32", reason="native DPI APIs require Windows")
def test_native_window_geometry_fails_when_get_dpi_for_window_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unknown DPI metadata is rejected rather than silently defaulted to 96 DPI."""
    from ctypes import wintypes

    from mt5_human.desktop import window_manager as window_manager_module

    def get_frame_bounds(
        handle: object,
        attribute: int,
        pointer: object,
        size: int,
    ) -> int:
        rect = ctypes.cast(pointer, ctypes.POINTER(wintypes.RECT)).contents
        rect.left = 10
        rect.top = 20
        rect.right = 810
        rect.bottom = 620
        return 0

    monkeypatch.setattr(
        window_manager_module.ctypes,
        "windll",
        SimpleNamespace(
            user32=SimpleNamespace(),
            dwmapi=SimpleNamespace(
                DwmGetWindowAttribute=Mock(side_effect=get_frame_bounds)
            ),
        ),
        raising=False,
    )

    with pytest.raises(OSError, match="GetDpiForWindow is unavailable"):
        WindowManager._physical_geometry(SimpleNamespace(_hWnd=321))


@pytest.mark.skipif(sys.platform != "win32", reason="native DPI APIs require Windows")
@pytest.mark.parametrize("dpi", [0])
def test_native_window_geometry_rejects_zero_dpi(
    monkeypatch: pytest.MonkeyPatch,
    dpi: int,
) -> None:
    """A zero DPI return is invalid and must not be converted to a default scale."""
    from ctypes import wintypes

    from mt5_human.desktop import window_manager as window_manager_module

    def get_frame_bounds(
        handle: object,
        attribute: int,
        pointer: object,
        size: int,
    ) -> int:
        rect = ctypes.cast(pointer, ctypes.POINTER(wintypes.RECT)).contents
        rect.left = 10
        rect.top = 20
        rect.right = 810
        rect.bottom = 620
        return 0

    monkeypatch.setattr(
        window_manager_module.ctypes,
        "windll",
        SimpleNamespace(
            user32=SimpleNamespace(
                GetDpiForWindow=lambda handle: dpi,
            ),
            dwmapi=SimpleNamespace(
                DwmGetWindowAttribute=Mock(side_effect=get_frame_bounds)
            ),
        ),
        raising=False,
    )

    with pytest.raises(OSError, match="invalid DPI value"):
        WindowManager._physical_geometry(SimpleNamespace(_hWnd=321))


def test_activate_rejects_ambiguous_verified_windows(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Activation refuses to choose when multiple windows share the verified identity."""
    calls: list[str] = []
    first = SimpleNamespace(
        title="MetaTrader 5",
        _hWnd=321,
        maximize=lambda: calls.append("first-maximize"),
        activate=lambda: calls.append("first-activate"),
    )
    second = SimpleNamespace(
        title="MetaTrader 5",
        _hWnd=321,
        maximize=lambda: calls.append("second-maximize"),
        activate=lambda: calls.append("second-activate"),
    )
    monkeypatch.setattr(
        WindowManager,
        "_window_process_id",
        staticmethod(lambda handle: 456),
    )
    monkeypatch.setitem(
        sys.modules,
        "pygetwindow",
        SimpleNamespace(getWindowsWithTitle=lambda title: [first, second]),
    )

    with caplog.at_level(logging.ERROR):
        result = WindowFocus().activate(
            WindowInfo(
                "MetaTrader 5",
                10,
                20,
                1280,
                720,
                window_handle=321,
                process_id=456,
            )
        )

    assert result is False
    assert calls == []
    assert "Expected one verified MT5 window for activation; found 2" in caplog.text


@pytest.mark.skipif(sys.platform != "win32", reason="native DWM APIs require Windows")
def test_native_window_geometry_rejects_invalid_dwm_bounds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ctypes import wintypes

    from mt5_human.desktop import window_manager as module

    def get_invalid_bounds(
        handle: object,
        attribute: int,
        pointer: object,
        size: int,
    ) -> int:
        rect = ctypes.cast(pointer, ctypes.POINTER(wintypes.RECT)).contents
        rect.left = 100
        rect.top = 100
        rect.right = 100
        rect.bottom = 500
        return 0

    monkeypatch.setattr(
        module.ctypes,
        "windll",
        SimpleNamespace(
            user32=SimpleNamespace(GetDpiForWindow=lambda handle: 96),
            dwmapi=SimpleNamespace(
                DwmGetWindowAttribute=Mock(side_effect=get_invalid_bounds)
            ),
        ),
        raising=False,
    )

    with pytest.raises(OSError, match="invalid visible frame bounds"):
        WindowManager._physical_geometry(SimpleNamespace(_hWnd=321))


def test_dwm_physical_geometry_preserves_negative_virtual_screen_coordinates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ctypes import wintypes

    from mt5_human.desktop import window_manager as module

    monkeypatch.setattr(module.sys, "platform", "win32")

    def get_frame_bounds(
        handle: object,
        attribute: int,
        pointer: object,
        size: int,
    ) -> int:
        rect = ctypes.cast(pointer, ctypes.POINTER(wintypes.RECT)).contents
        rect.left = -1280
        rect.top = -200
        rect.right = 520
        rect.bottom = 700
        return 0

    monkeypatch.setattr(
        module.ctypes,
        "windll",
        SimpleNamespace(
            user32=SimpleNamespace(GetDpiForWindow=lambda handle: 144),
            dwmapi=SimpleNamespace(
                DwmGetWindowAttribute=Mock(side_effect=get_frame_bounds)
            ),
        ),
        raising=False,
    )

    assert WindowManager._physical_geometry(SimpleNamespace(_hWnd=321)) == (
        -1280,
        -200,
        1800,
        900,
        1.5,
    )


def test_physical_geometry_uses_window_coordinates_outside_windows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Non-Windows geometry uses the desktop library's coordinates unchanged."""
    from mt5_human.desktop import window_manager as module

    monkeypatch.setattr(module.sys, "platform", "linux")
    window = SimpleNamespace(
        _hWnd=321,
        left=-1920,
        top=40,
        width=1280,
        height=720,
    )

    assert WindowManager._physical_geometry(window) == (
        -1920,
        40,
        1280,
        720,
        1.0,
    )
