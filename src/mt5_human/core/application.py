"""Application lifecycle.

Responsibility: Load configuration, setup logging, and initialize MT5.
Version: v1.00
Python: 3.13.17+
"""

import logging
from pathlib import Path
from typing import Any

import yaml

from mt5_human.desktop.mt5_launcher import MT5Launcher

logger = logging.getLogger(__name__)


class Application:
    """Manage the application lifecycle."""

    def __init__(self, config_path: str = "config/application.yaml") -> None:
        self.config = self._load_config(config_path)

    def _load_config(self, path: str) -> dict[str, Any]:
        """Load application settings from a YAML file."""
        config_path = Path(path)
        if not config_path.is_file():
            raise FileNotFoundError(config_path)

        with config_path.open("r", encoding="utf-8") as config_file:
            return yaml.safe_load(config_file) or {}

    def _setup_logging(self) -> None:
        """Configure application logging."""
        logging.basicConfig(level=logging.INFO)

    def _initialize_mt5(self) -> None:
        """Start MT5 when configured, without issuing any trading commands."""
        desktop = self.config.get("desktop", {})
        if not desktop.get("auto_start_mt5", True):
            logger.info("Automatic MT5 startup is disabled")
            return

        launcher = MT5Launcher(desktop.get("executable_path"))
        if not launcher.ensure_running():
            logger.error("MT5 is not running; desktop initialization is incomplete")

    def run(self) -> None:
        """Start the application lifecycle."""
        self._setup_logging()
        self._initialize_mt5()
        logger.info("Application started")
