"""Load and validate application configuration.

Responsibility: Load and validate config/application.yaml only.
Dependencies: logging; pathlib; typing; yaml
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import logging
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)


class Configuration:
    """Load application settings from a YAML configuration file."""

    def __init__(self, config_path: str = "config/application.yaml") -> None:
        self.config_path = Path(config_path)

    def load(self) -> dict[str, Any]:
        """Load YAML settings and validate the required app fields."""
        if not self.config_path.is_file():
            raise FileNotFoundError(self.config_path)

        with self.config_path.open("r", encoding="utf-8") as config_file:
            loaded_config = yaml.safe_load(config_file)

        if loaded_config is None:
            raise ValueError("Configuration file is empty or contains YAML null")

        if not isinstance(loaded_config, dict):
            raise TypeError("Configuration root must be a YAML mapping")

        app_config = loaded_config.get("app")
        if app_config is None:
            raise ValueError("Required configuration section 'app' is missing")
        if not isinstance(app_config, dict):
            raise TypeError("Configuration section 'app' must be a mapping")

        for field in ("name", "version"):
            value = app_config.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Required configuration field 'app.{field}' is missing")

        logger.info("Configuration loaded from %s", self.config_path)
        return loaded_config
