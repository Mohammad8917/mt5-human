"""Locate and start the MetaTrader 5 terminal process.

Responsibility: Ensure terminal64.exe is running; do not interact with trading controls.
Version: v1.00
Python: 3.13.17+
"""

import csv
import logging
import os
import platform
import subprocess
from pathlib import Path
from typing import Sequence

logger = logging.getLogger(__name__)


class MT5Launcher:
    """Detect an existing MT5 process or launch a configured terminal executable."""

    def __init__(self, executable_path: str | None = None) -> None:
        self._executable_path = executable_path

    @staticmethod
    def _process_is_running() -> bool:
        """Return whether Windows reports a running terminal64.exe process."""
        if platform.system() != "Windows":
            return False

        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq terminal64.exe", "/FO", "CSV", "/NH"],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode != 0:
            logger.error("Unable to inspect running Windows processes: %s", result.stderr)
            return False

        try:
            rows = csv.reader(result.stdout.splitlines())
            return any(
                row and row[0].casefold() == "terminal64.exe"
                for row in rows
            )
        except csv.Error:
            logger.exception("Unable to parse tasklist output")
            return False

    def _candidate_paths(self) -> Sequence[Path]:
        """Return configured and conventional Windows terminal locations."""
        candidates: list[Path] = []
        if self._executable_path:
            configured = Path(os.path.expandvars(self._executable_path)).expanduser()
            candidates.append(configured)

        for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)"):
            root = os.environ.get(variable)
            if root:
                candidates.append(Path(root) / "MetaTrader 5" / "terminal64.exe")

        return candidates

    def resolve_executable(self) -> Path | None:
        """Return the first existing terminal executable, if one can be found."""
        for candidate in self._candidate_paths():
            if candidate.is_file():
                return candidate
        return None

    def ensure_running(self) -> bool:
        """Keep an existing MT5 process or start it from its executable path."""
        if platform.system() != "Windows":
            logger.error("Automatic MT5 startup is supported only on Windows")
            return False

        if self._process_is_running():
            logger.info("MetaTrader 5 is already running")
            return True

        executable = self.resolve_executable()
        if executable is None:
            logger.error(
                "MetaTrader 5 executable not found; configure desktop.executable_path"
            )
            return False

        try:
            subprocess.Popen([str(executable)], close_fds=True)
            logger.info("Started MetaTrader 5: %s", executable)
            return True
        except OSError:
            logger.exception("Failed to start MetaTrader 5: %s", executable)
            return False
