"""Launch the configured MetaTrader 5 terminal when it is not running.

Responsibility: Detect and start the configured MT5 terminal process only.
Version: v1.00
Python: 3.13.17+
"""

import json
import logging
import os
import subprocess
from pathlib import Path

from mt5_human.desktop.window_manager import DEFAULT_TERMINAL_PATH

logger = logging.getLogger(__name__)


class TerminalLauncher:
    """Start the configured MT5 executable without opening duplicates."""

    def __init__(
        self,
        executable_path: Path = DEFAULT_TERMINAL_PATH,
    ) -> None:
        """Store the path to the MT5 terminal executable."""
        self._executable_path = Path(executable_path)

    def _running_status(self) -> bool | None:
        """Return True/False when known, or None when process identity is uncertain."""
        command = (
            "$ErrorActionPreference = 'Stop'; "
            "try { "
            "$processes = @(Get-CimInstance -ClassName Win32_Process "
            "-Filter \"Name = 'terminal64.exe'\" -ErrorAction Stop | "
            "Select-Object ProcessId, ExecutablePath); "
            "if ($processes.Count -eq 0) { '[]' } else { "
            "ConvertTo-Json -InputObject $processes -Compress -Depth 3 } "
            "} catch { "
            "[Console]::Error.WriteLine($_.Exception.Message); exit 1 "
            "}"
        )
        try:
            result = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    command,
                ],
                capture_output=True,
                check=False,
                text=True,
            )
        except OSError:
            logger.exception("Unable to inspect running MT5 processes")
            return None

        if result.returncode != 0:
            logger.error("MT5 process inspection failed: %s", result.stderr.strip())
            return None

        raw_output = result.stdout.strip()
        if not raw_output:
            logger.error("MT5 process inspection returned empty output")
            return None

        try:
            processes = json.loads(raw_output)
        except json.JSONDecodeError:
            logger.error("MT5 process inspection returned invalid JSON")
            return None

        if processes is None:
            logger.error("MT5 process inspection returned null instead of a process list")
            return None
        if isinstance(processes, dict):
            processes = [processes]
        if not isinstance(processes, list):
            logger.error("MT5 process inspection returned an unexpected result")
            return None

        configured = os.path.normcase(
            str(self._executable_path.resolve(strict=False))
        )
        for process in processes:
            if not isinstance(process, dict):
                logger.error("MT5 process inspection returned a malformed process record")
                return None

            process_id = process.get("ProcessId")
            process_path = process.get("ExecutablePath")
            if (
                isinstance(process_id, bool)
                or not isinstance(process_id, int)
                or process_id <= 0
                or not isinstance(process_path, str)
                or not process_path.strip()
            ):
                logger.error(
                    "MT5 process identity is incomplete; refusing duplicate startup"
                )
                return None

            running_path = os.path.normcase(
                str(Path(process_path).resolve(strict=False))
            )
            if running_path == configured:
                return True
        return False

    def is_running(self) -> bool | None:
        """Return process status, preserving None when identity cannot be verified."""
        return self._running_status()

    def launch(self) -> bool:
        """Start MT5 only when inspection proves the configured executable is absent."""
        running = self._running_status()
        if running is None:
            return False
        if running:
            logger.info("Configured MT5 terminal is already running")
            return True

        if not self._executable_path.is_file():
            logger.error("MT5 executable not found: %s", self._executable_path)
            return False

        try:
            subprocess.Popen(
                [str(self._executable_path)],
                cwd=str(self._executable_path.parent),
            )
        except OSError:
            logger.exception("Failed to launch MT5: %s", self._executable_path)
            return False

        logger.info("MT5 terminal launch requested: %s", self._executable_path)
        return True
