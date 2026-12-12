"""Tests for the MT5-Human application entry point.

Responsibility: Verify live terminal startup and screenshot-to-analysis orchestration.
Version: v1.00
Python: 3.13.17+
"""

from pathlib import Path

import pytest

from mt5_human import main as main_module
from mt5_human.contracts.observations import Observation
from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport


def test_main_starts_mt5_and_processes_capture_before_exit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The live MT5 capture is passed into the application analysis pipeline."""
    calls: list[str] = []
    image_path = Path("live-test.png")
    captured_window = object()

    class FakeLauncher:
        def __init__(self, executable_path: Path) -> None:
            calls.append(f"launcher:{executable_path}")

        def launch(self) -> bool:
            calls.append("terminal")
            return True

    class FakeWindowManager:
        def __init__(
            self,
            executable_path: Path = main_module.DEFAULT_TERMINAL_PATH,
        ) -> None:
            pass
        def find_mt5_window(self, title: str) -> object:
            calls.append(f"find:{title}")
            return captured_window

    class FakeWindowFocus:
        def activate(self, window: object) -> bool:
            calls.append("activate")
            return True

        def is_active(self, window: object) -> bool:
            calls.append("active")
            return True

    class FakeScreenCapture:
        def __init__(self, output_dir: Path) -> None:
            calls.append(f"output:{output_dir}")
            self.desktop_state = object()

        def capture_window(self, window: object) -> Path:
            calls.append("capture")
            return image_path

    class FakeApplication:
        def __init__(self) -> None:
            self.config = {
                "desktop": {
                    "terminal_executable": str(main_module.DEFAULT_TERMINAL_PATH),
                    "window_title": "Metagold-Server",
                    "screenshot_directory": "data/screenshots",
                }
            }

        def run(
            self,
            captured_image: Path,
            window_info: object | None = None,
            desktop_state: object | None = None,
        ) -> AnalysisReport:
            calls.append(f"application:{captured_image}")
            assert window_info is captured_window
            assert desktop_state is not None
            return AnalysisReport(
                observations=(Observation(source="test"),),
                conclusion="Human review required.",
            )

    monkeypatch.setattr(main_module, "TerminalLauncher", FakeLauncher)
    monkeypatch.setattr(main_module, "WindowManager", FakeWindowManager)
    monkeypatch.setattr(main_module, "WindowFocus", FakeWindowFocus)
    monkeypatch.setattr(main_module, "ScreenCapture", FakeScreenCapture)
    monkeypatch.setattr(main_module, "Application", FakeApplication)
    monkeypatch.setattr(main_module.time, "sleep", lambda seconds: None)

    main_module.main()

    assert calls[0].startswith("launcher:")
    assert "terminal" in calls
    assert "find:Metagold-Server" in calls
    assert "activate" in calls
    assert "active" in calls
    assert "capture" in calls
    assert calls[-1] == f"application:{image_path}"


def test_main_stops_when_mt5_cannot_be_started(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The application does not start when terminal startup fails."""

    class FakeLauncher:
        def __init__(self, executable_path: Path) -> None:
            pass

        def launch(self) -> bool:
            return False

    class FakeApplication:
        def __init__(self) -> None:
            self.config = {"desktop": {}}

    monkeypatch.setattr(main_module, "TerminalLauncher", FakeLauncher)
    monkeypatch.setattr(main_module, "Application", FakeApplication)

    with pytest.raises(SystemExit, match="Unable to start or verify"):
        main_module.main()


def test_main_stops_when_mt5_window_is_not_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The live flow fails closed when no MT5 window appears."""

    class FakeLauncher:
        def __init__(self, executable_path: Path) -> None:
            pass

        def launch(self) -> bool:
            return True

    class FakeWindowManager:
        def __init__(
            self,
            executable_path: Path = main_module.DEFAULT_TERMINAL_PATH,
        ) -> None:
            pass
        def find_mt5_window(self, title: str) -> None:
            """Simulate a missing MT5 window."""

    class FakeApplication:
        def __init__(self) -> None:
            self.config = {"desktop": {"window_title": "Metagold-Server"}}

    monkeypatch.setattr(main_module, "TerminalLauncher", FakeLauncher)
    monkeypatch.setattr(main_module, "Application", FakeApplication)
    monkeypatch.setattr(main_module, "WindowManager", FakeWindowManager)
    monkeypatch.setattr(main_module, "WINDOW_START_TIMEOUT_SECONDS", 0.0)
    monkeypatch.setattr(main_module.time, "monotonic", lambda: 0.0)

    with pytest.raises(SystemExit, match="window was not found"):
        main_module.main()



def test_required_setting_uses_default_and_accepts_non_empty_value() -> None:
    """Required settings accept configured values and documented defaults."""
    assert main_module._required_setting({}, "key", "fallback") == "fallback"
    assert (
        main_module._required_setting({"key": "configured"}, "key", "fallback")
        == "configured"
    )


@pytest.mark.parametrize("value", [None, 42, "", "   "])
def test_required_setting_rejects_invalid_values(value: object) -> None:
    """Missing, non-string, and whitespace-only settings are rejected."""
    with pytest.raises(ValueError, match="must be a non-empty string"):
        main_module._required_setting({"key": value}, "key", "fallback")  # type: ignore[dict-item]


def test_main_rejects_non_mapping_desktop_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A malformed desktop configuration stops before launching external tools."""

    class FakeApplication:
        def __init__(self) -> None:
            self.config = {"desktop": ["not", "a", "mapping"]}

    monkeypatch.setattr(main_module, "Application", FakeApplication)

    with pytest.raises(TypeError, match="must be a mapping"):
        main_module.main()


def test_main_rejects_invalid_terminal_executable_setting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An invalid executable setting stops before terminal launch."""

    class FakeApplication:
        def __init__(self) -> None:
            self.config = {"desktop": {"terminal_executable": 123}}

    monkeypatch.setattr(main_module, "Application", FakeApplication)

    with pytest.raises(ValueError, match="terminal_executable"):
        main_module.main()


def test_capture_live_terminal_stops_when_activation_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Screenshot capture is blocked when the MT5 window cannot be activated."""

    class FakeWindowManager:
        def __init__(
            self,
            executable_path: Path = main_module.DEFAULT_TERMINAL_PATH,
        ) -> None:
            pass
        def find_mt5_window(self, title: str) -> object:
            return object()

    class FakeWindowFocus:
        def activate(self, window: object) -> bool:
            return False

    monkeypatch.setattr(main_module, "WindowManager", FakeWindowManager)
    monkeypatch.setattr(main_module, "WindowFocus", FakeWindowFocus)

    with pytest.raises(SystemExit, match="Unable to maximize and activate"):
        main_module._capture_live_terminal("MetaTrader 5", Path("screenshots"))


def test_capture_live_terminal_stops_when_window_is_not_foreground(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A successful activation call is insufficient unless foreground is verified."""

    class FakeWindowManager:
        def __init__(
            self,
            executable_path: Path = main_module.DEFAULT_TERMINAL_PATH,
        ) -> None:
            pass
        def find_mt5_window(self, title: str) -> object:
            return object()

    class FakeWindowFocus:
        def activate(self, window: object) -> bool:
            return True

        def is_active(self, window: object) -> bool:
            return False

    monkeypatch.setattr(main_module, "WindowManager", FakeWindowManager)
    monkeypatch.setattr(main_module, "WindowFocus", FakeWindowFocus)
    monkeypatch.setattr(main_module.time, "sleep", lambda seconds: None)

    with pytest.raises(SystemExit, match="did not become the foreground"):
        main_module._capture_live_terminal("MetaTrader 5", Path("screenshots"))


def test_capture_live_terminal_stops_if_window_disappears_after_activation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The window is rediscovered after maximizing before using its geometry."""
    class FakeWindowManager:
        def __init__(
            self,
            executable_path: Path = main_module.DEFAULT_TERMINAL_PATH,
        ) -> None:
            self.calls = 0

        def find_mt5_window(self, title: str) -> object | None:
            self.calls += 1
            return object() if self.calls == 1 else None

    class FakeWindowFocus:
        def activate(self, window: object) -> bool:
            return True

        def is_active(self, window: object) -> bool:
            return True

    monkeypatch.setattr(main_module, "WindowManager", FakeWindowManager)
    monkeypatch.setattr(main_module, "WindowFocus", FakeWindowFocus)
    monkeypatch.setattr(main_module.time, "sleep", lambda seconds: None)

    with pytest.raises(SystemExit, match="window disappeared"):
        main_module._capture_live_terminal("MetaTrader 5", Path("screenshots"))




def test_capture_live_terminal_rechecks_foreground_before_screenshot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The target must remain foreground after geometry refresh and before capture."""
    from mt5_human.desktop.window_manager import WindowInfo

    window = WindowInfo(
        "Metagold-Server",
        0,
        0,
        1280,
        720,
        window_handle=100,
        process_id=200,
    )

    class FakeWindowManager:
        def __init__(
            self,
            executable_path: Path = main_module.DEFAULT_TERMINAL_PATH,
        ) -> None:
            pass

        def find_mt5_window(self, title: str) -> WindowInfo:
            return window

    class FakeWindowFocus:
        def __init__(self) -> None:
            self.active_checks = iter([True, False])

        def activate(self, target: object) -> bool:
            return True

        def is_active(self, target: object) -> bool:
            return next(self.active_checks)

    class ForbiddenCapture:
        def __init__(self, output_dir: Path) -> None:
            pytest.fail("Screenshot capture must not start after foreground loss")

    monkeypatch.setattr(main_module, "WindowManager", FakeWindowManager)
    monkeypatch.setattr(main_module, "WindowFocus", FakeWindowFocus)
    monkeypatch.setattr(main_module, "ScreenCapture", ForbiddenCapture)
    monkeypatch.setattr(main_module.time, "sleep", lambda seconds: None)

    with pytest.raises(SystemExit, match="lost foreground"):
        main_module._capture_live_terminal("Metagold-Server", Path("screenshots"))

def test_capture_live_terminal_rejects_replaced_native_window(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A different HWND/PID after maximize must never be captured."""
    from mt5_human.desktop.window_manager import WindowInfo

    first_window = WindowInfo(
        "Metagold-Server",
        0,
        0,
        1280,
        720,
        window_handle=100,
        process_id=200,
    )
    replacement_window = WindowInfo(
        "Metagold-Server",
        0,
        0,
        1920,
        1080,
        window_handle=101,
        process_id=201,
    )

    class FakeWindowManager:
        def __init__(
            self,
            executable_path: Path = main_module.DEFAULT_TERMINAL_PATH,
        ) -> None:
            self.results = iter([first_window, replacement_window])

        def find_mt5_window(self, title: str) -> object:
            return next(self.results)

    class FakeWindowFocus:
        def activate(self, window: object) -> bool:
            return True

        def is_active(self, window: object) -> bool:
            return True

    monkeypatch.setattr(main_module, "WindowManager", FakeWindowManager)
    monkeypatch.setattr(main_module, "WindowFocus", FakeWindowFocus)
    monkeypatch.setattr(main_module.time, "sleep", lambda seconds: None)

    with pytest.raises(SystemExit, match="identity changed"):
        main_module._capture_live_terminal("Metagold-Server", Path("screenshots"))

def test_capture_live_terminal_stops_when_screenshot_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed screenshot is not passed to the observation pipeline."""

    class FakeWindowManager:
        def __init__(
            self,
            executable_path: Path = main_module.DEFAULT_TERMINAL_PATH,
        ) -> None:
            pass
        def find_mt5_window(self, title: str) -> object:
            return object()

    class FakeWindowFocus:
        def activate(self, window: object) -> bool:
            return True

        def is_active(self, window: object) -> bool:
            return True

    class FakeScreenCapture:
        def __init__(self, output_dir: Path) -> None:
            pass

        def capture_window(self, window: object) -> None:
            """Simulate a failed screenshot capture."""

    monkeypatch.setattr(main_module, "WindowManager", FakeWindowManager)
    monkeypatch.setattr(main_module, "WindowFocus", FakeWindowFocus)
    monkeypatch.setattr(main_module, "ScreenCapture", FakeScreenCapture)
    monkeypatch.setattr(main_module.time, "sleep", lambda seconds: None)

    with pytest.raises(SystemExit, match="Unable to capture"):
        main_module._capture_live_terminal("MetaTrader 5", Path("screenshots"))


def test_capture_live_terminal_polls_until_window_appears_or_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The capture loop retries a missing window and sleeps between polls."""
    calls: list[str] = []
    timestamps = iter([0.0, 0.5, 2.0])

    class FakeWindowManager:
        def __init__(
            self,
            executable_path: Path = main_module.DEFAULT_TERMINAL_PATH,
        ) -> None:
            pass
        def find_mt5_window(self, title: str) -> None:
            calls.append("find")

    monkeypatch.setattr(main_module, "WindowManager", FakeWindowManager)
    monkeypatch.setattr(main_module, "WINDOW_START_TIMEOUT_SECONDS", 1.0)
    monkeypatch.setattr(main_module.time, "monotonic", lambda: next(timestamps))
    monkeypatch.setattr(main_module.time, "sleep", lambda seconds: calls.append("sleep"))

    with pytest.raises(SystemExit, match="window was not found"):
        main_module._capture_live_terminal("MetaTrader 5", Path("screenshots"))

    assert calls == ["find", "sleep"]


def test_module_entry_point_invokes_main(monkeypatch: pytest.MonkeyPatch) -> None:
    """Executing the module as a script invokes its main entry point."""
    import runpy

    from mt5_human.core import application as application_module
    from mt5_human.desktop import screen_capture as screen_capture_module
    from mt5_human.desktop import terminal_launcher as terminal_launcher_module
    from mt5_human.desktop import window_focus as window_focus_module
    from mt5_human.desktop import window_manager as window_manager_module

    calls: list[str] = []

    class FakeApplication:
        def __init__(self) -> None:
            self.config = {"desktop": {}}

        def run(
            self,
            image_path: Path,
            window_info: object | None = None,
            desktop_state: object | None = None,
        ) -> AnalysisReport:
            calls.append("application-run")
            return AnalysisReport(
                observations=(Observation(source="entry-point-test"),),
                conclusion="Human review required.",
            )

    class FakeLauncher:
        def __init__(self, executable_path: Path) -> None:
            pass

        def launch(self) -> bool:
            calls.append("launch")
            return True

    class FakeWindowManager:
        def __init__(
            self,
            executable_path: Path = main_module.DEFAULT_TERMINAL_PATH,
        ) -> None:
            pass
        def find_mt5_window(self, title: str) -> object:
            return object()

    class FakeWindowFocus:
        def activate(self, window: object) -> bool:
            return True

        def is_active(self, window: object) -> bool:
            return True

    class FakeScreenCapture:
        def __init__(self, output_dir: Path) -> None:
            self.desktop_state = object()

        def capture_window(self, window: object) -> Path:
            return Path("entry-point.png")

    monkeypatch.setattr(application_module, "Application", FakeApplication)
    monkeypatch.setattr(terminal_launcher_module, "TerminalLauncher", FakeLauncher)
    monkeypatch.setattr(window_manager_module, "WindowManager", FakeWindowManager)
    monkeypatch.setattr(window_focus_module, "WindowFocus", FakeWindowFocus)
    monkeypatch.setattr(screen_capture_module, "ScreenCapture", FakeScreenCapture)
    monkeypatch.setattr(main_module.time, "sleep", lambda seconds: None)

    runpy.run_path(str(Path(main_module.__file__)), run_name="__main__")

    assert calls == ["launch", "application-run"]

def test_capture_live_terminal_rejects_unvalidated_desktop_geometry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeWindowManager:
        def __init__(
            self,
            executable_path: Path = main_module.DEFAULT_TERMINAL_PATH,
        ) -> None:
            pass
        def find_mt5_window(self, title: str) -> object:
            return object()

    class FakeWindowFocus:
        def activate(self, window: object) -> bool:
            return True

        def is_active(self, window: object) -> bool:
            return True

    class FakeScreenCapture:
        desktop_state = None

        def __init__(self, output_dir: Path) -> None:
            pass

        def capture_window(self, window: object) -> Path:
            return Path("capture.png")

    monkeypatch.setattr(main_module, "WindowManager", FakeWindowManager)
    monkeypatch.setattr(main_module, "WindowFocus", FakeWindowFocus)
    monkeypatch.setattr(main_module, "ScreenCapture", FakeScreenCapture)
    monkeypatch.setattr(main_module.time, "sleep", lambda seconds: None)

    with pytest.raises(SystemExit, match="Desktop geometry could not be validated"):
        main_module._capture_live_terminal("MetaTrader 5", Path("screenshots"))
