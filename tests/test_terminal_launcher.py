"""Tests for launching the MetaTrader 5 terminal.

Responsibility: Verify MT5 process detection and safe terminal startup.
Version: v1.00
Python: 3.13.17+
"""

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from mt5_human.desktop.terminal_launcher import TerminalLauncher


def test_launch_skips_when_terminal_is_already_running(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """An existing terminal process is not launched a second time."""
    calls: list[list[str]] = []
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout="terminal64.exe 1234 Console 1 10,000 K"
        ),
    )
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.Popen",
        lambda *args, **kwargs: calls.append(args[0]),
    )

    launcher = TerminalLauncher(tmp_path / "terminal64.exe")

    assert launcher.launch() is True
    assert calls == []


def test_launch_starts_terminal_when_not_running(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A closed terminal is started from the configured executable path."""
    executable = tmp_path / "terminal64.exe"
    executable.touch()
    calls: list[tuple[list[str], str]] = []

    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout="INFO: No tasks are running"
        ),
    )

    def fake_popen(args: list[str], cwd: str) -> None:
        calls.append((args, cwd))

    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.Popen",
        fake_popen,
    )

    assert TerminalLauncher(executable).launch() is True
    assert calls == [([str(executable)], str(tmp_path))]


def test_launch_returns_false_when_executable_is_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A missing executable is never passed to Popen."""
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="No tasks"),
    )
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.Popen",
        lambda *args, **kwargs: pytest.fail("Popen must not be called"),
    )

    assert TerminalLauncher(tmp_path / "missing.exe").launch() is False


def test_launch_returns_false_when_process_check_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A failed process check does not risk starting a duplicate terminal."""
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=1, stdout="", stderr="tasklist failed"
        ),
    )
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.Popen",
        lambda *args, **kwargs: pytest.fail("Popen must not be called"),
    )

    executable = tmp_path / "terminal64.exe"
    executable.touch()

    assert TerminalLauncher(executable).launch() is False


def test_launch_returns_false_when_process_start_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """An operating-system launch error is handled safely."""
    executable = tmp_path / "terminal64.exe"
    executable.touch()
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="No tasks"),
    )

    def fail_popen(*args: object, **kwargs: object) -> None:
        raise OSError("process start failed")

    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.Popen",
        fail_popen,
    )

    assert TerminalLauncher(executable).launch() is False
