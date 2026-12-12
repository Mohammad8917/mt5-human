"""Tests for the Observation and VisualEvidence contracts.

Responsibility: Verify only the Observation and VisualEvidence data contracts.
Version: v1.00
Python: 3.13.17+
"""

from dataclasses import FrozenInstanceError
from datetime import datetime
from pathlib import Path

import pytest

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation


def test_valid_observation() -> None:
    """A valid observation is constructed with the supplied values."""
    timestamp = datetime(2026, 12, 12, 10, 30)
    data = {"symbol": "EURUSD"}

    observation = Observation(
        source="screen",
        timestamp=timestamp,
        confidence=0.85,
        data=data,
    )

    assert observation.source == "screen"
    assert observation.timestamp == timestamp
    assert observation.confidence == 0.85
    assert observation.data is data


def test_confidence_too_high() -> None:
    """Confidence greater than one is rejected."""
    with pytest.raises(ValueError, match="confidence"):
        Observation(source="screen", confidence=1.5)


def test_confidence_negative() -> None:
    """Negative confidence is rejected."""
    with pytest.raises(ValueError, match="confidence"):
        Observation(source="screen", confidence=-0.1)


def test_confidence_bool() -> None:
    """Boolean confidence is rejected even though bool subclasses int."""
    with pytest.raises(ValueError, match="confidence"):
        Observation(source="screen", confidence=True)


def test_confidence_non_numeric() -> None:
    """Non-numeric confidence is rejected."""
    with pytest.raises(ValueError, match="confidence"):
        Observation(source="screen", confidence="0.5")  # type: ignore[arg-type]


def test_empty_source() -> None:
    """An empty source is rejected."""
    with pytest.raises(ValueError, match="source"):
        Observation(source="")


def test_source_whitespace() -> None:
    """A whitespace-only source is rejected."""
    with pytest.raises(ValueError, match="source"):
        Observation(source="   ")


def test_non_string_source() -> None:
    """A non-string source is rejected."""
    with pytest.raises(ValueError, match="source"):
        Observation(source=123)  # type: ignore[arg-type]


def test_immutability() -> None:
    """Frozen dataclass fields cannot be reassigned."""
    observation = Observation(source="screen")

    with pytest.raises(FrozenInstanceError):
        observation.confidence = 0.9


def test_data_mutable() -> None:
    """Known limitation: data is mutable despite frozen=True."""
    observation = Observation(source="screen")

    observation.data["key"] = "value"

    assert observation.data == {"key": "value"}


def test_nonexistent_file(tmp_path: Path) -> None:
    """exists returns false when the referenced file is absent."""
    evidence = VisualEvidence(image_path=tmp_path / "missing.png")

    assert evidence.exists() is False


def test_existing_file(tmp_path: Path) -> None:
    """exists returns true when the referenced file exists."""
    image_path = tmp_path / "capture.png"
    image_path.write_bytes(b"visual evidence")
    evidence = VisualEvidence(image_path=image_path)

    assert evidence.exists() is True


def test_region_optional(tmp_path: Path) -> None:
    """Region may be omitted and defaults to None."""
    evidence = VisualEvidence(image_path=tmp_path / "capture.png")

    assert evidence.region is None


def test_region_with_values(tmp_path: Path) -> None:
    """A four-coordinate region is retained unchanged."""
    region = (10, 20, 100, 200)
    evidence = VisualEvidence(image_path=tmp_path / "capture.png", region=region)

    assert evidence.region == region


def test_evidence_immutability(tmp_path: Path) -> None:
    """Frozen evidence fields cannot be reassigned."""
    evidence = VisualEvidence(image_path=tmp_path / "capture.png")

    with pytest.raises(FrozenInstanceError):
        evidence.image_path = tmp_path / "replacement.png"
