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

logger = logging.getLogger(__name__)


class TerminalLauncher:
    """Start the configured MT5 executable without opening duplicates."""

    def __init__(
        self,
        executable_path: Path = Path(r"C:\Program Files\MetaTrader 5\terminal64.exe"),
    ) -> None:
        """Store the path to the MT5 terminal executable."""
        self._executable_path = Path(executable_path)

    def _running_status(self) -> bool | None:
        """Match running terminal processes by their full executable path."""
        command = (
            "$processes = Get-CimInstance Win32_Process "
            "-Filter \"Name = 'terminal64.exe'\" | "
            "Select-Object -ExpandProperty ExecutablePath; "
            "ConvertTo-Json -InputObject @($processes) -Compress"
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

        try:
            paths = json.loads(result.stdout.strip() or "[]")
        except json.JSONDecodeError:
            logger.error("MT5 process inspection returned invalid JSON")
            return None

        if paths is None:
            paths = []
        if isinstance(paths, str):
            paths = [paths]
        if not isinstance(paths, list):
            logger.error("MT5 process inspection returned an unexpected result")
            return None

        configured = os.path.normcase(
            str(self._executable_path.resolve(strict=False))
        )
        for process_path in paths:
            if not isinstance(process_path, str) or not process_path.strip():
                continue
            running_path = os.path.normcase(
                str(Path(process_path).resolve(strict=False))
            )
            if running_path == configured:
                return True
        return False

    def is_running(self) -> bool:
        """Return whether the configured Windows MT5 executable is running."""
        return self._running_status() is True

    def launch(self) -> bool:
        """Start MT5 if needed; return whether it is running or was started."""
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
