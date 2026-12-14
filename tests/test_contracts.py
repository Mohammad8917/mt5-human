"""Tests for the Observation and VisualEvidence contracts.

Responsibility: Verify only the Observation and VisualEvidence data contracts.
Dependencies: dataclasses; datetime; json; mt5_human.contracts.evidence; mt5_human.contracts.observations; pathlib; pytest
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import json
from dataclasses import FrozenInstanceError
from datetime import datetime
from pathlib import Path

import pytest

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation


def test_valid_observation() -> None:
    timestamp = datetime(2026, 12, 12, 10, 30)
    data = {"symbol": "EURUSD"}
    observation = Observation(
        source="screen", timestamp=timestamp, confidence=0.85, data=data
    )
    assert observation.source == "screen"
    assert observation.timestamp == timestamp
    assert observation.confidence == 0.85
    assert observation.data == data
    assert observation.data is not data


def test_timestamp_rejects_non_datetime_values() -> None:
    with pytest.raises(TypeError, match="timestamp"):
        Observation(source="screen", timestamp="2026-12-12")  # type: ignore[arg-type]


def test_explicit_none_timestamp_is_rejected() -> None:
    with pytest.raises(TypeError, match="timestamp"):
        Observation(source="screen", timestamp=None)  # type: ignore[arg-type]


def test_confidence_too_high() -> None:
    with pytest.raises(ValueError, match="confidence"):
        Observation(source="screen", confidence=1.5)


def test_confidence_negative() -> None:
    with pytest.raises(ValueError, match="confidence"):
        Observation(source="screen", confidence=-0.1)


def test_confidence_bool() -> None:
    with pytest.raises(ValueError, match="confidence"):
        Observation(source="screen", confidence=True)


def test_confidence_non_numeric() -> None:
    with pytest.raises(ValueError, match="confidence"):
        Observation(source="screen", confidence="0.5")  # type: ignore[arg-type]


@pytest.mark.parametrize("confidence", [float("nan"), float("inf"), float("-inf")])
def test_confidence_rejects_non_finite_values(confidence: float) -> None:
    with pytest.raises(ValueError, match="finite"):
        Observation(source="screen", confidence=confidence)


def test_empty_source() -> None:
    with pytest.raises(ValueError, match="source"):
        Observation(source="")


def test_source_whitespace() -> None:
    with pytest.raises(ValueError, match="source"):
        Observation(source="   ")


def test_non_string_source() -> None:
    with pytest.raises(ValueError, match="source"):
        Observation(source=123)  # type: ignore[arg-type]


def test_immutability() -> None:
    observation = Observation(source="screen")
    with pytest.raises(FrozenInstanceError):
        observation.confidence = 0.9


def test_data_returns_detached_mutable_snapshots() -> None:
    observation = Observation(
        source="screen",
        data={"nested": {"items": ["first", {"value": 1}]}},
    )
    snapshot = observation.data
    snapshot["key"] = "value"
    snapshot["nested"]["key"] = "value"
    snapshot["nested"]["items"].append("second")
    snapshot["nested"]["items"][1]["value"] = 2

    assert observation.data == {"nested": {"items": ["first", {"value": 1}]}}


def test_internal_data_is_recursively_immutable() -> None:
    observation = Observation(source="screen", data={"nested": {"items": ["x"]}})
    with pytest.raises(TypeError):
        observation._data["new"] = "value"  # type: ignore[index]
    with pytest.raises(TypeError):
        observation._data["nested"]["new"] = "value"  # type: ignore[index]
    with pytest.raises(AttributeError):
        observation._data["nested"]["items"].append("y")


def test_data_does_not_retain_nested_input_aliases() -> None:
    nested = {"items": ["before"]}
    data = {"nested": nested}
    observation = Observation(source="screen", data=data)
    nested["items"].append("after")
    data["new"] = "value"
    assert observation.data == {"nested": {"items": ["before"]}}


def test_data_rejects_non_mapping_root() -> None:
    with pytest.raises(TypeError, match="data must be a dictionary"):
        Observation(source="screen", data=[])  # type: ignore[arg-type]


def test_explicit_none_data_is_rejected() -> None:
    with pytest.raises(TypeError, match="data must be a dictionary"):
        Observation(source="screen", data=None)  # type: ignore[arg-type]


def test_data_rejects_non_string_object_keys() -> None:
    with pytest.raises(TypeError, match="keys must be strings"):
        Observation(source="screen", data={1: "value"})  # type: ignore[dict-item]


def test_data_rejects_non_json_values() -> None:
    with pytest.raises(TypeError, match="unsupported value type"):
        Observation(source="screen", data={"value": object()})


@pytest.mark.parametrize("number", [float("nan"), float("inf"), float("-inf")])
def test_data_rejects_non_finite_numbers(number: float) -> None:
    with pytest.raises(ValueError, match="finite"):
        Observation(source="screen", data={"value": number})


def test_data_rejects_circular_references() -> None:
    data: dict[str, object] = {}
    data["self"] = data
    with pytest.raises(ValueError, match="circular"):
        Observation(source="screen", data=data)


def test_data_remains_json_serializable_through_public_export() -> None:
    observation = Observation(
        source="screen",
        data={"nested": {"items": ["first", 2]}, "symbol": "EURUSD"},
    )
    serialized = json.dumps(observation.to_dict()["data"], ensure_ascii=False)
    assert json.loads(serialized) == {
        "nested": {"items": ["first", 2]},
        "symbol": "EURUSD",
    }


def test_to_dict_returns_detached_mutable_json_data() -> None:
    observation = Observation(source="screen", data={"nested": {"items": ["a"]}})
    exported = observation.to_dict()
    exported["data"]["nested"]["items"].append("b")
    assert observation.data["nested"]["items"] == ["a"]


def test_nonexistent_file(tmp_path: Path) -> None:
    evidence = VisualEvidence(image_path=tmp_path / "missing.png")
    assert evidence.exists() is False


def test_existing_file(tmp_path: Path) -> None:
    image_path = tmp_path / "capture.png"
    image_path.write_bytes(b"visual evidence")
    evidence = VisualEvidence(image_path=image_path)
    assert evidence.exists() is True


def test_region_optional(tmp_path: Path) -> None:
    evidence = VisualEvidence(image_path=tmp_path / "capture.png")
    assert evidence.region is None


def test_region_with_values(tmp_path: Path) -> None:
    region = (10, 20, 100, 200)
    evidence = VisualEvidence(image_path=tmp_path / "capture.png", region=region)
    assert evidence.region == region


def test_evidence_immutability(tmp_path: Path) -> None:
    evidence = VisualEvidence(image_path=tmp_path / "capture.png")
    with pytest.raises(FrozenInstanceError):
        evidence.image_path = tmp_path / "replacement.png"
