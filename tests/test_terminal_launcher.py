"""Tests for launching the MetaTrader 5 terminal.

Responsibility: Verify exact-process detection and safe terminal startup.
Version: v1.00
Python: 3.13.17+
"""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from mt5_human.desktop.terminal_launcher import TerminalLauncher


def _process_result(*paths: str) -> SimpleNamespace:
    """Build the PowerShell JSON response used by process detection."""
    processes = [
        {"ProcessId": index + 100, "ExecutablePath": path}
        for index, path in enumerate(paths)
    ]
    return SimpleNamespace(
        returncode=0,
        stdout=json.dumps(processes),
        stderr="",
    )


def test_launch_skips_when_configured_terminal_is_already_running(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """An exact executable-path match is not launched a second time."""
    executable = tmp_path / "terminal64.exe"
    executable.touch()
    calls: list[list[str]] = []
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: _process_result(str(executable)),
    )
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.Popen",
        lambda *args, **kwargs: calls.append(args[0]),
    )

    assert TerminalLauncher(executable).launch() is True
    assert calls == []


def test_launch_starts_configured_terminal_when_only_another_copy_is_running(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A different terminal64.exe path must not suppress configured startup."""
    executable = tmp_path / "configured" / "terminal64.exe"
    executable.parent.mkdir()
    executable.touch()
    other = tmp_path / "other" / "terminal64.exe"
    calls: list[tuple[list[str], str]] = []

    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: _process_result(str(other)),
    )
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.Popen",
        lambda args, cwd: calls.append((args, cwd)),
    )

    assert TerminalLauncher(executable).launch() is True
    assert calls == [([str(executable)], str(executable.parent))]


def test_launch_starts_terminal_when_no_terminal_is_running(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A closed terminal is started from the configured executable path."""
    executable = tmp_path / "terminal64.exe"
    executable.touch()
    calls: list[tuple[list[str], str]] = []
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: _process_result(),
    )
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.Popen",
        lambda args, cwd: calls.append((args, cwd)),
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
        lambda *args, **kwargs: _process_result(),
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
            returncode=1, stdout="", stderr="PowerShell failed"
        ),
    )
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.Popen",
        lambda *args, **kwargs: pytest.fail("Popen must not be called"),
    )

    executable = tmp_path / "terminal64.exe"
    executable.touch()
    assert TerminalLauncher(executable).launch() is False


def test_launch_returns_false_when_process_output_is_invalid(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Malformed process-inspection output fails closed."""
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout="{invalid", stderr=""
        ),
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
        lambda *args, **kwargs: _process_result(),
    )

    def fail_popen(*args: object, **kwargs: object) -> None:
        raise OSError("process start failed")

    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.Popen",
        fail_popen,
    )

    assert TerminalLauncher(executable).launch() is False



def test_running_status_handles_process_inspection_os_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An operating-system error makes process status unknown."""
    def fail_run(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise OSError("PowerShell unavailable")

    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        fail_run,
    )

    assert TerminalLauncher()._running_status() is None


def test_running_status_accepts_single_process_json_object(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """PowerShell JSON containing one path as a string is normalized."""
    executable = tmp_path / "terminal64.exe"
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0,
            stdout=json.dumps(
                {"ProcessId": 123, "ExecutablePath": str(executable)}
            ),
            stderr="",
        ),
    )

    assert TerminalLauncher(executable).is_running() is True


def test_running_status_treats_json_null_as_unknown(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A null process result is ambiguous and must not trigger duplicate startup."""
    executable = tmp_path / "terminal64.exe"
    executable.touch()
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout="null", stderr=""
        ),
    )
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.Popen",
        lambda *args, **kwargs: pytest.fail("Popen must not be called"),
    )

    launcher = TerminalLauncher(executable)
    assert launcher._running_status() is None
    assert launcher.is_running() is None
    assert launcher.launch() is False



def test_running_status_rejects_process_with_unavailable_executable_path(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """An inaccessible ExecutablePath is not mistaken for an absent terminal."""
    executable = tmp_path / "terminal64.exe"
    executable.touch()
    payload = json.dumps([{"ProcessId": 987, "ExecutablePath": None}])
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout=payload, stderr=""
        ),
    )
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.Popen",
        lambda *args, **kwargs: pytest.fail("Popen must not be called"),
    )

    assert TerminalLauncher(executable).launch() is False


def test_running_status_rejects_empty_success_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An empty successful response is not proof that no terminal is running."""
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout="", stderr=""
        ),
    )

    assert TerminalLauncher()._running_status() is None

def test_running_status_rejects_unexpected_json_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A JSON scalar other than a string fails closed."""
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout="42", stderr=""
        ),
    )

    assert TerminalLauncher()._running_status() is None


def test_running_status_rejects_malformed_process_records(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Malformed process records make identity uncertain and fail closed."""
    payload = json.dumps([None, {"ProcessId": 42, "ExecutablePath": ""}])
    monkeypatch.setattr(
        "mt5_human.desktop.terminal_launcher.subprocess.run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout=payload, stderr=""
        ),
    )

    assert TerminalLauncher()._running_status() is None
