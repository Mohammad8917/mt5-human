"""Application lifecycle.

Responsibility: Load configuration, start MT5, and initialize its desktop window.
Version: v1.00
Python: 3.13.17+
"""

import logging
import time
from pathlib import Path
from typing import Any

import yaml

from mt5_human.desktop.mt5_launcher import MT5Launcher
from mt5_human.desktop.window_focus import WindowFocus
from mt5_human.desktop.window_manager import WindowManager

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
        """Start MT5 if needed, then activate and maximize its desktop window."""
        desktop = self.config.get("desktop", {})
        if not desktop.get("auto_start_mt5", True):
            logger.info("Automatic MT5 startup is disabled")
            return

        launcher = MT5Launcher(desktop.get("executable_path"))
        if not launcher.ensure_running():
            logger.error("MT5 is not running; desktop initialization is incomplete")
            return

        title = desktop.get("window_title_contains") or "MetaTrader 5"
        window_manager = WindowManager()
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            window = window_manager.find_mt5_window(title)
            if window is not None:
                if WindowFocus().activate(window):
                    logger.info("MT5 window activated and maximized")
                else:
                    logger.error("MT5 process is running but its window could not be activated")
                return
            time.sleep(1)

        logger.warning("MT5 process is running, but its window was not found: %s", title)

    def run(self) -> None:
        """Start the application lifecycle."""
        self._setup_logging()
        self._initialize_mt5()
        logger.info("Application started")
