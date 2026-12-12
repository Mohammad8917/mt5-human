"""Launch the configured MetaTrader 5 terminal when it is not running.

Responsibility: Detect and start the configured MT5 terminal process only.
Version: v1.00
Python: 3.13.17+
"""

import logging
import subprocess
from pathlib import Path


logger = logging.getLogger(__name__)


class TerminalLauncher:
    """Start MT5 without opening duplicate terminal processes."""

    def __init__(
        self,
        executable_path: Path = Path(r"C:\Program Files\MetaTrader 5\terminal64.exe"),
    ) -> None:
        """Store the path to the MT5 terminal executable."""
        self._executable_path = executable_path

    def is_running(self) -> bool:
        """Return whether the Windows MT5 terminal process is running."""
        try:
            result = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq terminal64.exe", "/NH"],
                capture_output=True,
                check=False,
                text=True,
            )
        except OSError:
            logger.exception("Unable to check whether the MT5 terminal is running")
            return False

        if result.returncode != 0:
            logger.error("MT5 process check failed: %s", result.stderr.strip())
            return False

        return "terminal64.exe" in result.stdout.lower()

    def launch(self) -> bool:
        """Start MT5 if needed; return whether it is running or was started."""
        if self.is_running():
            logger.info("MT5 terminal is already running")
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
