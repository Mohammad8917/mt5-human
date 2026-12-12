"""Tests for the read-only command-line interface.

Responsibility: Verify dashboard and interface panel console rendering.
Version: v1.00
Python: 3.13.17+
"""

from datetime import UTC, datetime

from mt5_human.contracts.observations import Observation
from mt5_human.desktop.window_manager import WindowInfo
from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport
from mt5_human.interface import AnalysisPanel, Dashboard, TerminalPanel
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


def test_show_window_info(capsys) -> None:
    panel = TerminalPanel(
        observation_repository=FakeObservationRepository()
    )
    window = WindowInfo(
        title="MetaTrader 5",
        left=100,
        top=200,
        width=1280,
        height=720,
    )

    panel.show_window_info(window)

    output = capsys.readouterr().out
    assert "MetaTrader 5" in output
    assert "left=100" in output
    assert "top=200" in output
    assert "width=1280" in output
    assert "height=720" in output


def test_show_window_info_none(capsys) -> None:
    panel = TerminalPanel(
        observation_repository=FakeObservationRepository()
    )

    panel.show_window_info(None)

    assert "window not found" in capsys.readouterr().out.lower()


def test_show_recent_observations(capsys) -> None:
    first = Observation(
        source="ocr",
        timestamp=datetime(2026, 12, 12, 10, 30, tzinfo=UTC),
        confidence=0.8,
        data={"symbol": "EURUSD"},
    )
    second = Observation(
        source="screen",
        timestamp=datetime(2026, 12, 12, 10, 31, tzinfo=UTC),
        confidence=0.9,
        data={"symbol": "GBPUSD"},
    )
    panel = TerminalPanel(
        observation_repository=FakeObservationRepository([first, second])
    )

    panel.show_recent_observations()

    output = capsys.readouterr().out
    assert "Recent observations (2):" in output
    assert "source=screen" in output
    assert "GBPUSD" in output
    assert "source=ocr" in output
    assert output.index("source=screen") < output.index("source=ocr")


def test_terminal_panel_init() -> None:
    panel = TerminalPanel(
        observation_repository=ObservationRepository()
    )

    assert isinstance(panel, TerminalPanel)


def test_show_report(capsys) -> None:
    report = AnalysisReport(
        observations=(Observation(source="ocr"), Observation(source="screen")),
        conclusion="ساختار بازار صعودی است",
        timestamp=datetime(2026, 12, 12, 10, 32, tzinfo=UTC),
    )
    panel = AnalysisPanel(
        analysis_repository=FakeAnalysisRepository()
    )

    panel.show_report(report)

    output = capsys.readouterr().out
    assert "ساختار بازار صعودی است" in output
    assert "observations=2" in output
    assert "2026-12-12T10:32:00+00:00" in output
    assert "evidence=none" in output


def test_show_report_none(capsys) -> None:
    panel = AnalysisPanel(
        analysis_repository=FakeAnalysisRepository()
    )

    panel.show_report(None)

    assert "no analysis report available" in capsys.readouterr().out.lower()


def test_show_recent_reports(capsys) -> None:
    first = AnalysisReport(
        observations=(Observation(source="ocr"),),
        conclusion="گزارش اول",
        timestamp=datetime(2026, 12, 12, 10, 30, tzinfo=UTC),
    )
    second = AnalysisReport(
        observations=(Observation(source="screen"),),
        conclusion="گزارش دوم",
        timestamp=datetime(2026, 12, 12, 10, 31, tzinfo=UTC),
    )
    panel = AnalysisPanel(
        analysis_repository=FakeAnalysisRepository([first, second])
    )

    panel.show_recent_reports()

    output = capsys.readouterr().out
    assert "Recent analysis reports (2):" in output
    assert "گزارش دوم" in output
    assert "گزارش اول" in output
    assert output.index("گزارش دوم") < output.index("گزارش اول")


def test_analysis_panel_init() -> None:
    panel = AnalysisPanel(
        analysis_repository=AnalysisRepository()
    )

    assert isinstance(panel, AnalysisPanel)
