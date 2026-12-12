"""Application lifecycle.

Responsibility: Load config, setup logging, run application.
Version: v1.00
Python: 3.13.17+
"""

import logging
from pathlib import Path

import yaml


logger = logging.getLogger(__name__)


class Application:
    """Manage the application lifecycle."""

    def __init__(self, config_path: str = "config/application.yaml") -> None:
        self.config = self._load_config(config_path)

    def _load_config(self, path: str) -> dict:
        """Load application settings from a YAML file."""
        config_path = Path(path)

        if not config_path.is_file():
            raise FileNotFoundError(config_path)

        with config_path.open("r", encoding="utf-8") as config_file:
            return yaml.safe_load(config_file) or {}

    def _setup_logging(self) -> None:
        """Configure application logging."""
        logging.basicConfig(level=logging.INFO)

    def run(self) -> None:
        """Start the application lifecycle."""
        self._setup_logging()
        logger.info("Application started")
