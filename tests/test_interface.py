"""Tests for the read-only command-line interface.

Responsibility: Verify dashboard construction and console rendering.
Version: v1.00
Python: 3.13.17+
"""

from datetime import UTC, datetime

from mt5_human.contracts.observations import Observation
from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport
from mt5_human.interface import Dashboard
from mt5_human.storage.analysis_repository import AnalysisRepository
from mt5_human.storage.observation_repository import ObservationRepository


class FakeObservationRepository:
    """Provide observations without performing database I/O."""

    def __init__(self, observations: list[Observation] | None = None) -> None:
        self.observations = observations or []

    def get_all(self) -> list[Observation]:
        return self.observations


class FakeAnalysisRepository:
    """Provide reports without performing database I/O."""

    def __init__(self, reports: list[AnalysisReport] | None = None) -> None:
        self.reports = reports or []

    def get_all(self) -> list[AnalysisReport]:
        return self.reports


def test_show_status_empty(capsys) -> None:
    dashboard = Dashboard(
        observation_repository=FakeObservationRepository(),
        analysis_repository=FakeAnalysisRepository(),
    )

    dashboard.show_status()

    output = capsys.readouterr().out
    assert "no stored observations or analysis reports" in output


def test_show_observations(capsys) -> None:
    observation = Observation(
        source="ocr",
        timestamp=datetime(2026, 12, 12, 10, 30, tzinfo=UTC),
        confidence=0.95,
        data={"symbol": "EURUSD"},
    )
    dashboard = Dashboard(
        observation_repository=FakeObservationRepository([observation]),
        analysis_repository=FakeAnalysisRepository(),
    )

    dashboard.show_observations()

    output = capsys.readouterr().out
    assert "Observations (1):" in output
    assert "source=ocr" in output
    assert "confidence=0.95" in output
    assert "EURUSD" in output


def test_show_reports(capsys) -> None:
    report = AnalysisReport(
        observations=(Observation(source="ocr"),),
        conclusion="ساختار بازار صعودی است",
        timestamp=datetime(2026, 12, 12, 10, 32, tzinfo=UTC),
    )
    dashboard = Dashboard(
        observation_repository=FakeObservationRepository(),
        analysis_repository=FakeAnalysisRepository([report]),
    )

    dashboard.show_reports()

    output = capsys.readouterr().out
    assert "Analysis reports (1):" in output
    assert "ساختار بازار صعودی است" in output
    assert "observations=1" in output


def test_dashboard_init() -> None:
    dashboard = Dashboard(
        observation_repository=ObservationRepository(),
        analysis_repository=AnalysisRepository(),
    )

    assert isinstance(dashboard, Dashboard)
