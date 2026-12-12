"""Tests for safe MetaTrader process startup.

Responsibility: Verify process detection, executable resolution, and launch behavior.
Version: v1.00
Python: 3.13.17+
"""

import subprocess
from pathlib import Path
from types import SimpleNamespace

from mt5_human.desktop.mt5_launcher import MT5Launcher


def test_ensure_running_returns_true_when_terminal_is_already_running(
    monkeypatch,
) -> None:
    monkeypatch.setattr("mt5_human.desktop.mt5_launcher.platform.system", lambda: "Windows")
    monkeypatch.setattr(MT5Launcher, "_process_is_running", staticmethod(lambda: True))
    monkeypatch.setattr(
        MT5Launcher,
        "resolve_executable",
        lambda self: (_ for _ in ()).throw(AssertionError("must not resolve")),
    )

    assert MT5Launcher().ensure_running() is True


def test_process_is_running_recognizes_terminal64(monkeypatch) -> None:
    monkeypatch.setattr("mt5_human.desktop.mt5_launcher.platform.system", lambda: "Windows")
    monkeypatch.setattr(
        "mt5_human.desktop.mt5_launcher.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0,
            stdout='"terminal64.exe","1234","Console","1","50,000 K"\n',
            stderr="",
        ),
    )

    assert MT5Launcher._process_is_running() is True


def test_resolve_executable_uses_configured_existing_path(
    monkeypatch,
    tmp_path: Path,
) -> None:
    executable = tmp_path / "terminal64.exe"
    executable.touch()
    launcher = MT5Launcher(str(executable))

    assert launcher.resolve_executable() == executable


def test_ensure_running_launches_resolved_executable(
    monkeypatch,
    tmp_path: Path,
) -> None:
    executable = tmp_path / "terminal64.exe"
    executable.touch()
    launched: list[list[str]] = []
    monkeypatch.setattr("mt5_human.desktop.mt5_launcher.platform.system", lambda: "Windows")
    monkeypatch.setattr(MT5Launcher, "_process_is_running", staticmethod(lambda: False))
    monkeypatch.setattr(
        "mt5_human.desktop.mt5_launcher.subprocess.Popen",
        lambda args, **kwargs: launched.append(args),
    )

    assert MT5Launcher(str(executable)).ensure_running() is True
    assert launched == [[str(executable)]]


def test_ensure_running_returns_false_when_executable_is_missing(monkeypatch) -> None:
    monkeypatch.setattr("mt5_human.desktop.mt5_launcher.platform.system", lambda: "Windows")
    monkeypatch.setattr(MT5Launcher, "_process_is_running", staticmethod(lambda: False))
    monkeypatch.setattr(MT5Launcher, "resolve_executable", lambda self: None)

    assert MT5Launcher().ensure_running() is False


def test_ensure_running_does_not_launch_on_non_windows(monkeypatch) -> None:
    monkeypatch.setattr("mt5_human.desktop.mt5_launcher.platform.system", lambda: "Linux")
    monkeypatch.setattr(
        "mt5_human.desktop.mt5_launcher.subprocess.Popen",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("must not launch on non-Windows")
        ),
    )

    assert MT5Launcher().ensure_running() is False
