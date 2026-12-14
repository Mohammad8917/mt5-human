"""Tests for application configuration loading and validation.

Responsibility: Verify Configuration loading, required fields, and empty YAML behavior.
Dependencies: mt5_human.core.configuration; pathlib; pytest
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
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


@pytest.mark.parametrize("content", ["", "   \n  ", "null\n", "~\n", "# empty config\n"])
def test_load_rejects_empty_or_null_yaml(tmp_path: Path, content: str) -> None:
    config_path = write_config(tmp_path, content)

    with pytest.raises(ValueError, match="empty or contains YAML null"):
        Configuration(str(config_path)).load()


def test_configuration_init() -> None:
    config = Configuration()

    assert config.config_path == Path("config/application.yaml")


@pytest.mark.parametrize(
    "content",
    ["- item\n", "42\n", "app: invalid\n", "app: []\n"],
)
def test_load_rejects_non_mapping_configuration_sections(
    tmp_path: Path, content: str
) -> None:
    config_path = write_config(tmp_path, content)

    with pytest.raises(TypeError):
        Configuration(str(config_path)).load()


@pytest.mark.parametrize(
    ("app_fields", "missing_field"),
    [
        ("name: '   '\n  version: '1.00'\n", "app.name"),
        ("name: mt5-human\n  version: ''\n", "app.version"),
    ],
)
def test_load_rejects_blank_required_app_fields(
    tmp_path: Path, app_fields: str, missing_field: str
) -> None:
    config_path = write_config(tmp_path, "app:\n  " + app_fields)

    with pytest.raises(ValueError, match=missing_field):
        Configuration(str(config_path)).load()


def test_load_rejects_missing_app_section(tmp_path: Path) -> None:
    config_path = write_config(tmp_path, "environment: development\n")

    with pytest.raises(ValueError, match="configuration section 'app' is missing"):
        Configuration(str(config_path)).load()


@pytest.mark.parametrize(
    ("app_fields", "invalid_field"),
    [
        ("name: 123\n  version: '1.00'\n", "app.name"),
        ("name: mt5-human\n  version: []\n", "app.version"),
    ],
)
def test_load_rejects_non_string_required_app_fields(
    tmp_path: Path, app_fields: str, invalid_field: str
) -> None:
    config_path = write_config(tmp_path, "app:\n  " + app_fields)

    with pytest.raises(ValueError, match=invalid_field):
        Configuration(str(config_path)).load()
