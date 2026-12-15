"""Regression tests for the public VisualEvidence dataclass contract."""

import inspect
from dataclasses import fields
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

import mt5_human.contracts.evidence as evidence_module
from mt5_human.contracts.evidence import VisualEvidence


def test_visual_evidence_signature_uses_a_real_factory_sentinel() -> None:
    signature = inspect.signature(VisualEvidence)
    timestamp_default = signature.parameters["timestamp"].default

    assert repr(timestamp_default) == "<factory>"
    assert not isinstance(timestamp_default, datetime)
    assert VisualEvidence.__dataclass_params__.init is True


def test_visual_evidence_timestamp_default_is_fresh_per_instance(
    monkeypatch,
) -> None:
    first_timestamp = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
    second_timestamp = datetime(2026, 12, 15, 10, 0, 1, tzinfo=UTC)
    factory = Mock(side_effect=[first_timestamp, second_timestamp])
    monkeypatch.setattr(evidence_module, "_utc_now", factory)

    first = VisualEvidence(image_path=Path("first.png"))
    second = VisualEvidence(image_path=Path("second.png"))

    assert first.timestamp == first_timestamp
    assert second.timestamp == second_timestamp
    assert first.timestamp is not second.timestamp
    assert factory.call_count == 2


def test_visual_evidence_explicit_timestamp_bypasses_default_factory(
    monkeypatch,
) -> None:
    factory = Mock()
    monkeypatch.setattr(evidence_module, "_utc_now", factory)
    explicit_timestamp = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)

    evidence = VisualEvidence(
        image_path=Path("capture.png"),
        timestamp=explicit_timestamp,
    )

    assert evidence.timestamp == explicit_timestamp
    factory.assert_not_called()


def test_visual_evidence_timestamp_field_retains_default_factory_metadata() -> None:
    timestamp_field = next(
        item for item in fields(VisualEvidence) if item.name == "timestamp"
    )

    assert timestamp_field.default_factory is evidence_module._utc_now
