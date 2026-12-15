"""Tests for immutable evidence-backed analysis reports.

Responsibility: Verify AnalysisReport structure, serialization, and public exports.
Dependencies: dataclasses; datetime; pathlib; pytest; mt5_human.contracts.evidence; mt5_human.contracts.observations; mt5_human.intelligence; mt5_human.intelligence.reasoning; mt5_human.intelligence.reasoning.analysis_report
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime
from pathlib import Path

import pytest

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation
from mt5_human.intelligence import AnalysisReport as PublicAnalysisReport
from mt5_human.intelligence.reasoning import AnalysisReport
from mt5_human.intelligence.reasoning.analysis_report import (
    AnalysisReport as DirectAnalysisReport,
)


@pytest.fixture
def report_timestamp() -> datetime:
    return datetime(2026, 12, 12, 12, 30, 45)


@pytest.fixture
def observation(report_timestamp: datetime) -> Observation:
    return Observation(
        source="ocr:mt5-window",
        timestamp=report_timestamp,
        confidence=0.93,
        data={"texts": ["EURUSD", "M15"], "symbol": "EURUSD"},
    )


@pytest.mark.parametrize("conclusion", [[], {}, None, 0, 1.5, True, object()])
def test_analysis_report_rejects_non_string_conclusions(
    conclusion: object,
) -> None:
    with pytest.raises(TypeError, match="conclusion"):
        AnalysisReport(
            observations=(),
            conclusion=conclusion,  # type: ignore[arg-type]
        )


def test_analysis_report_accepts_empty_string_conclusion() -> None:
    report = AnalysisReport(observations=(), conclusion="")
    assert report.conclusion == ""
    assert report.to_dict()["conclusion"] == ""
    positional_report = AnalysisReport((), "")
    assert positional_report.conclusion == ""


def test_analysis_report_is_frozen(
    observation: Observation, report_timestamp: datetime
) -> None:
    report = AnalysisReport(
        observations=(observation,),
        conclusion="EURUSD chart detected.",
        timestamp=report_timestamp,
    )

    with pytest.raises(FrozenInstanceError):
        report.conclusion = "Changed"  # type: ignore[misc]


def test_stores_observations_as_provided(observation: Observation) -> None:
    observations = (observation,)
    report = AnalysisReport(observations=observations, conclusion="Observed.")

    assert report.observations is observations


def test_evidence_defaults_to_none(observation: Observation) -> None:
    report = AnalysisReport(observations=(observation,), conclusion="Observed.")

    assert report.evidence is None


def test_timestamp_defaults_to_datetime(observation: Observation) -> None:
    report = AnalysisReport(observations=(observation,), conclusion="Observed.")

    assert isinstance(report.timestamp, datetime)


def test_to_dict_contains_expected_top_level_fields(
    observation: Observation, report_timestamp: datetime
) -> None:
    report = AnalysisReport(
        observations=(observation,),
        conclusion="EURUSD chart detected.",
        timestamp=report_timestamp,
    )

    result = report.to_dict()

    assert set(result) == {"observations", "evidence", "conclusion", "timestamp", "evidence_id"}


def test_to_dict_serializes_observation_fields(
    observation: Observation, report_timestamp: datetime
) -> None:
    report = AnalysisReport(
        observations=(observation,),
        conclusion="EURUSD chart detected.",
        timestamp=report_timestamp,
    )

    result = report.to_dict()

    assert result["observations"] == [
        {
            "source": "ocr:mt5-window",
            "timestamp": report_timestamp.replace(tzinfo=UTC).isoformat(),
            "confidence": 0.93,
            "data": {"texts": ["EURUSD", "M15"], "symbol": "EURUSD"},
        }
    ]


def test_to_dict_serializes_conclusion_and_timestamp(
    observation: Observation, report_timestamp: datetime
) -> None:
    report = AnalysisReport(
        observations=(observation,),
        conclusion="EURUSD chart detected.",
        timestamp=report_timestamp,
    )

    result = report.to_dict()

    assert result["conclusion"] == "EURUSD chart detected."
    assert result["timestamp"] == report_timestamp.replace(tzinfo=UTC).isoformat()


def test_to_dict_serializes_evidence_id() -> None:
    report = AnalysisReport(
        observations=(),
        conclusion="Linked evidence.",
        evidence_id=42,
    )
    assert report.to_dict()["evidence_id"] == 42


def test_to_dict_represents_missing_evidence_as_none(
    observation: Observation,
) -> None:
    report = AnalysisReport(observations=(observation,), conclusion="No image.")

    assert report.to_dict()["evidence"] is None


def test_to_dict_serializes_visual_evidence(
    observation: Observation, report_timestamp: datetime
) -> None:
    evidence = VisualEvidence(
        image_path=Path("artifacts/mt5-chart.png"),
        timestamp=report_timestamp,
        region=(10, 20, 640, 480),
        integrity_hash="sha256:example",
    )
    report = AnalysisReport(
        observations=(observation,),
        conclusion="Chart captured.",
        evidence=evidence,
        timestamp=report_timestamp,
    )

    result = report.to_dict()

    assert result["evidence"] == {
        "image_path": "artifacts/mt5-chart.png",
        "timestamp": report_timestamp.replace(tzinfo=UTC).isoformat(),
        "region": [10, 20, 640, 480],
        "integrity_hash": "sha256:example",
    }


def test_to_dict_serializes_evidence_without_optional_metadata(
    observation: Observation,
) -> None:
    evidence = VisualEvidence(image_path=Path("capture.png"))
    report = AnalysisReport(
        observations=(observation,),
        conclusion="Captured.",
        evidence=evidence,
    )

    evidence_dict = report.to_dict()["evidence"]

    assert isinstance(evidence_dict, dict)
    assert evidence_dict["region"] is None
    assert evidence_dict["integrity_hash"] is None


def test_to_dict_handles_empty_observations() -> None:
    report = AnalysisReport(observations=(), conclusion="No observations.")

    assert report.to_dict()["observations"] == []


def test_to_dict_returns_a_new_top_level_dictionary(
    observation: Observation,
) -> None:
    report = AnalysisReport(observations=(observation,), conclusion="Observed.")

    first = report.to_dict()
    second = report.to_dict()

    assert first is not second
    assert first == second


def test_package_exports_reference_same_class() -> None:
    assert PublicAnalysisReport is AnalysisReport
    assert DirectAnalysisReport is AnalysisReport


def test_observation_order_is_preserved() -> None:
    first = Observation(source="first")
    second = Observation(source="second")
    report = AnalysisReport(
        observations=(first, second),
        conclusion="Ordered observations.",
    )

    result = report.to_dict()

    assert [item["source"] for item in result["observations"]] == [
        "first",
        "second",
    ]


@pytest.mark.parametrize(
    ("region", "expected"),
    [
        ((0, 0, 100, 100), [0, 0, 100, 100]),
        ((5, 10, 320, 240), [5, 10, 320, 240]),
    ],
)
def test_to_dict_preserves_evidence_region(
    observation: Observation,
    region: tuple[int, int, int, int],
    expected: list[int],
) -> None:
    evidence = VisualEvidence(image_path=Path("capture.png"), region=region)
    report = AnalysisReport(
        observations=(observation,),
        conclusion="Region captured.",
        evidence=evidence,
    )

    evidence_dict = report.to_dict()["evidence"]

    assert isinstance(evidence_dict, dict)
    assert evidence_dict["region"] == expected
