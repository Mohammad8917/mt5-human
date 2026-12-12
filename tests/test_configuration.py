"""Tests for application configuration loading and validation.

Responsibility: Verify Configuration loading, required fields, and empty YAML behavior.
Version: v1.00
Python: 3.13.17+
"""

from pathlib import Path

import pytest

from mt5_human.core.configuration import Configuration


def write_config(tmp_path: Path, content: str) -> Path:
    config_path = tmp_path / "application.yaml"
    config_path.write_text(content, encoding="utf-8")
    return config_path


def test_load_valid_config(tmp_path: Path) -> None:
    config_path = write_config(
        tmp_path,
        "app:\n  name: mt5-human\n  version: '1.00'\n",
    )

    config = Configuration(str(config_path)).load()

    assert config == {"app": {"name": "mt5-human", "version": "1.00"}}


def test_load_nonexistent_file(tmp_path: Path) -> None:
    config = Configuration(str(tmp_path / "missing.yaml"))

    with pytest.raises(FileNotFoundError):
        config.load()


def test_missing_app_name(tmp_path: Path) -> None:
    config_path = write_config(
        tmp_path,
        "app:\n  version: '1.00'\n",
    )

    with pytest.raises(ValueError, match="app.name"):
        Configuration(str(config_path)).load()


def test_missing_app_version(tmp_path: Path) -> None:
    config_path = write_config(
        tmp_path,
        "app:\n  name: mt5-human\n",
    )

    with pytest.raises(ValueError, match="app.version"):
        Configuration(str(config_path)).load()


def test_empty_yaml_returns_empty_dict(tmp_path: Path) -> None:
    config_path = write_config(tmp_path, "")

    assert Configuration(str(config_path)).load() == {}


def test_configuration_init() -> None:
    config = Configuration()

    assert config.config_path == Path("config/application.yaml")
