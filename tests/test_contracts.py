"""Tests for the Observation and VisualEvidence contracts.

Responsibility: Verify only the Observation and VisualEvidence data contracts.
Dependencies: dataclasses; datetime; json; mt5_human.contracts.evidence; mt5_human.contracts.observations; mt5_human.contracts.time; pathlib; pytest; zoneinfo
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import json
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation
from mt5_human.contracts.time import to_display_timezone


def test_valid_observation() -> None:
    timestamp = datetime(2026, 12, 12, 10, 30)
    data = {"symbol": "EURUSD"}
    observation = Observation(
        source="screen", timestamp=timestamp, confidence=0.85, data=data
    )
    assert observation.source == "screen"
    assert observation.timestamp == timestamp.replace(tzinfo=UTC)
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



def test_naive_observation_timestamp_is_interpreted_as_utc() -> None:
    naive = datetime(2026, 12, 14, 12, 0)
    observation = Observation(source="screen", timestamp=naive)
    assert observation.timestamp == naive.replace(tzinfo=UTC)
    assert observation.timestamp.utcoffset() == timedelta(0)


def test_offset_observation_timestamp_is_normalized_to_utc() -> None:
    offset = timezone(timedelta(hours=5, minutes=30))
    local = datetime(2026, 12, 14, 12, 0, tzinfo=offset)
    observation = Observation(source="screen", timestamp=local)
    assert observation.timestamp == datetime(2026, 12, 14, 6, 30, tzinfo=UTC)


def test_dst_boundary_timestamps_normalize_without_losing_instant() -> None:
    eastern = ZoneInfo("America/New_York")
    before = datetime(2026, 3, 8, 1, 30, tzinfo=eastern)
    after = datetime(2026, 3, 8, 3, 30, tzinfo=eastern)
    assert Observation(source="screen", timestamp=before).timestamp == datetime(
        2026, 3, 8, 6, 30, tzinfo=UTC
    )
    assert Observation(source="screen", timestamp=after).timestamp == datetime(
        2026, 3, 8, 7, 30, tzinfo=UTC
    )


@pytest.mark.parametrize(
    ("instant", "expected_display", "expected_fold"),
    [
        (
            datetime(2026, 3, 8, 6, 30, tzinfo=UTC),
            "2026-03-08T01:30:00-05:00",
            0,
        ),
        (
            datetime(2026, 3, 8, 7, 30, tzinfo=UTC),
            "2026-03-08T03:30:00-04:00",
            0,
        ),
        (
            datetime(2026, 11, 1, 5, 30, tzinfo=UTC),
            "2026-11-01T01:30:00-04:00",
            0,
        ),
        (
            datetime(2026, 11, 1, 6, 30, tzinfo=UTC),
            "2026-11-01T01:30:00-05:00",
            1,
        ),
    ],
    ids=("spring-before", "spring-after", "autumn-first", "autumn-second"),
)
def test_display_timezone_preserves_instants_across_dst_transitions(
    instant: datetime, expected_display: str, expected_fold: int
) -> None:
    eastern = ZoneInfo("America/New_York")

    displayed = to_display_timezone(instant, eastern)

    assert displayed.isoformat() == expected_display
    assert displayed.fold == expected_fold
    assert displayed.astimezone(UTC) == instant


def test_visual_evidence_default_timestamp_is_utc_aware(tmp_path: Path) -> None:
    evidence = VisualEvidence(image_path=tmp_path / "capture.png")
    assert evidence.timestamp.tzinfo is UTC


def test_timestamp_is_converted_only_for_explicit_display_timezone() -> None:
    naive = datetime(2026, 12, 14, 12, 0)
    observation = Observation(source="screen", timestamp=naive)
    display_zone = timezone(timedelta(hours=-5))
    displayed = to_display_timezone(observation.timestamp, display_zone)
    assert displayed == datetime(2026, 12, 14, 7, 0, tzinfo=display_zone)
    assert observation.timestamp == datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def test_visual_evidence_without_recoverable_image_path_is_preserved() -> None:
    evidence = VisualEvidence(
        image_path=None,
        timestamp=datetime(2026, 12, 14, 12, 0),
        integrity_hash="sha256:legacy-metadata",
    )
    assert evidence.image_path is None
    assert evidence.exists() is False
    assert evidence.timestamp.tzinfo is UTC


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


@pytest.mark.parametrize(
    "instant",
    [
        datetime(2026, 1, 15, 8, 0, tzinfo=UTC),
        datetime(2026, 6, 15, 8, 0, tzinfo=UTC),
        datetime(2026, 11, 15, 8, 0, tzinfo=UTC),
    ],
    ids=("iran-winter", "iran-summer", "iran-autumn"),
)
def test_iran_display_timezone_has_fixed_utc_plus_three_thirty_offset(
    instant: datetime,
) -> None:
    iran = ZoneInfo("Asia/Tehran")

    displayed = to_display_timezone(instant, iran)

    assert displayed.utcoffset() == timedelta(hours=3, minutes=30)
    assert displayed.isoformat().endswith("+03:30")
    assert displayed.astimezone(UTC) == instant
