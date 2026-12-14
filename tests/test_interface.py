"""Tests for the read-only command-line interface.

Responsibility: Verify dashboard and interface panel console rendering.
Dependencies: datetime; mt5_human.contracts.evidence; mt5_human.contracts.observations; mt5_human.desktop.desktop_state; mt5_human.desktop.window_manager; mt5_human.intelligence.reasoning.analysis_report; mt5_human.interface; mt5_human.storage.analysis_repository; mt5_human.storage.observation_repository; pathlib
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation
from mt5_human.desktop.desktop_state import DesktopState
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

    def get_all_with_ids(self) -> list[tuple[int, Observation]]:
        return list(enumerate(self.observations, start=1))

    def get_by_id(self, observation_id: int) -> Observation | None:
        if 1 <= observation_id <= len(self.observations):
            return self.observations[observation_id - 1]
        return None


class FakeAnalysisRepository:
    """Provide reports without performing database I/O."""

    def __init__(self, reports: list[AnalysisReport] | None = None) -> None:
        self.reports = reports or []

    def get_all(self) -> list[AnalysisReport]:
        return self.reports

    def get_all_with_ids(self) -> list[tuple[int, AnalysisReport]]:
        return list(enumerate(self.reports, start=1))

    def get_by_id(self, report_id: int) -> AnalysisReport | None:
        if 1 <= report_id <= len(self.reports):
            return self.reports[report_id - 1]
        return None


class FakeScreenshotRepository:
    """Provide screenshot evidence records without database I/O."""

    def __init__(self, evidence: list[VisualEvidence] | None = None) -> None:
        self.evidence = evidence or []

    def get_all_with_ids(self) -> list[tuple[int, VisualEvidence]]:
        return list(enumerate(self.evidence, start=1))

    def get_by_id(self, evidence_id: int) -> VisualEvidence | None:
        if 1 <= evidence_id <= len(self.evidence):
            return self.evidence[evidence_id - 1]
        return None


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
    assert "Recent observations (1):" in output
    assert "source=ocr" in output
    assert "confidence=0.95" in output
    assert "EURUSD" in output
    assert "id=1" in output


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
    assert "Recent analysis reports (1):" in output
    assert "ساختار بازار صعودی است" in output
    assert "observations=1" in output
    assert "id=1" in output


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
    assert "dpi_scale=1.0" in output


def test_show_desktop_state(capsys) -> None:
    panel = TerminalPanel(
        observation_repository=FakeObservationRepository()
    )
    state = DesktopState(
        screen_width=1920,
        screen_height=1080,
        screen_left=-1920,
        screen_top=0,
        dpi_scale=1.5,
    )

    panel.show_desktop_state(state)

    output = capsys.readouterr().out
    assert "screen_left=-1920" in output
    assert "screen_width=1920" in output
    assert "screen_height=1080" in output
    assert "dpi_scale=1.5" in output


def test_show_desktop_state_none(capsys) -> None:
    panel = TerminalPanel(observation_repository=FakeObservationRepository())
    panel.show_desktop_state(None)
    assert "Desktop state unavailable." in capsys.readouterr().out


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
    assert f"timestamp={to_display_timezone(report.timestamp).isoformat()}" in output
    assert "evidence=none" in output


def test_show_report_always_displays_utc(capsys) -> None:
    """Report and evidence timestamps are UTC regardless of their source offset."""
    source_timezone = timezone(timedelta(hours=-8))
    evidence = VisualEvidence(
        image_path=Path("capture.png"),
        timestamp=datetime(2026, 12, 12, 2, 32, tzinfo=source_timezone),
        region=(10, 20, 800, 600),
        integrity_hash="sha256:abc123",
    )
    report = AnalysisReport(
        observations=(Observation(source="ocr"),),
        conclusion="UTC display contract",
        timestamp=datetime(2026, 12, 12, 2, 32, tzinfo=source_timezone),
        evidence=evidence,
    )
    panel = AnalysisPanel(analysis_repository=FakeAnalysisRepository())

    panel.show_report(report)

    output = capsys.readouterr().out
    assert "timestamp=2026-12-12T10:32:00+00:00" in output
    assert "evidence_timestamp=2026-12-12T10:32:00+00:00" in output
    assert "-08:00" not in output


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



def test_show_status_with_stored_data(capsys) -> None:
    """Dashboard status reports both non-empty repository counts."""
    observation = Observation(source="ocr")
    report = AnalysisReport(observations=(observation,), conclusion="review")
    dashboard = Dashboard(
        observation_repository=FakeObservationRepository([observation]),
        analysis_repository=FakeAnalysisRepository([report]),
    )

    dashboard.show_status()

    output = capsys.readouterr().out
    assert "Observations: 1" in output
    assert "Analysis reports: 1" in output


def test_show_observations_empty_and_zero_limit(capsys) -> None:
    """Dashboard handles empty data and a zero display limit."""
    dashboard = Dashboard(
        observation_repository=FakeObservationRepository(),
        analysis_repository=FakeAnalysisRepository(),
    )

    dashboard.show_observations()
    assert "No observations available." in capsys.readouterr().out

    observation = Observation(source="ocr")
    dashboard = Dashboard(
        observation_repository=FakeObservationRepository([observation]),
        analysis_repository=FakeAnalysisRepository(),
    )
    dashboard.show_observations(limit=0)
    assert "No observations available." in capsys.readouterr().out


def test_show_reports_empty_and_zero_limit(capsys) -> None:
    """Dashboard handles empty reports and a zero display limit."""
    dashboard = Dashboard(
        observation_repository=FakeObservationRepository(),
        analysis_repository=FakeAnalysisRepository(),
    )

    dashboard.show_reports()
    assert "No analysis reports available." in capsys.readouterr().out

    report = AnalysisReport(observations=(), conclusion="review")
    dashboard = Dashboard(
        observation_repository=FakeObservationRepository(),
        analysis_repository=FakeAnalysisRepository([report]),
    )
    dashboard.show_reports(limit=0)
    assert "No analysis reports available." in capsys.readouterr().out


def test_show_report_includes_visual_evidence(capsys, tmp_path: Path) -> None:
    """Analysis report output includes all available evidence metadata."""
    evidence = VisualEvidence(
        image_path=tmp_path / "capture.png",
        timestamp=datetime(2026, 12, 12, 10, 32, tzinfo=UTC),
        region=(10, 20, 800, 600),
        integrity_hash="sha256:abc123",
    )
    report = AnalysisReport(
        observations=(Observation(source="ocr"),),
        conclusion="Human review required.",
        evidence=evidence,
    )
    panel = AnalysisPanel(
        analysis_repository=FakeAnalysisRepository([report])
    )

    panel.show_report(report)

    output = capsys.readouterr().out
    assert f"evidence_path={evidence.image_path}" in output
    assert "evidence_region=(10, 20, 800, 600)" in output
    assert "evidence_integrity_hash=sha256:abc123" in output
    assert "evidence_timestamp=2026-12-12T10:32:00+00:00" in output


def test_show_recent_reports_empty_and_zero_limit(capsys) -> None:
    """Analysis panel handles empty storage and a zero report limit."""
    panel = AnalysisPanel(
        analysis_repository=FakeAnalysisRepository()
    )
    panel.show_recent_reports()
    assert "No stored analysis reports." in capsys.readouterr().out

    report = AnalysisReport(observations=(), conclusion="review")
    panel = AnalysisPanel(
        analysis_repository=FakeAnalysisRepository([report])
    )
    panel.show_recent_reports(limit=0)
    assert "No stored analysis reports." in capsys.readouterr().out


def test_show_recent_reports_rejects_negative_limit() -> None:
    """A negative recent-report limit is rejected explicitly."""
    panel = AnalysisPanel(
        analysis_repository=FakeAnalysisRepository()
    )

    import pytest

    with pytest.raises(ValueError, match="greater than or equal to zero"):
        panel.show_recent_reports(limit=-1)


def test_show_recent_observations_empty_and_zero_limit(capsys) -> None:
    """Terminal panel handles empty storage and a zero observation limit."""
    panel = TerminalPanel(
        observation_repository=FakeObservationRepository()
    )
    panel.show_recent_observations()
    assert "No stored observations." in capsys.readouterr().out

    observation = Observation(source="ocr")
    panel = TerminalPanel(
        observation_repository=FakeObservationRepository([observation])
    )
    panel.show_recent_observations(limit=0)
    assert "No stored observations." in capsys.readouterr().out


def test_show_recent_observations_rejects_negative_limit() -> None:
    """A negative recent-observation limit is rejected explicitly."""
    panel = TerminalPanel(
        observation_repository=FakeObservationRepository()
    )

    import pytest

    with pytest.raises(ValueError, match="greater than or equal to zero"):
        panel.show_recent_observations(limit=-1)


def test_dashboard_retrieves_each_persisted_record_type_by_id(capsys, tmp_path: Path) -> None:
    observation = Observation(source="ocr", data={"symbol": "XAUUSD"})
    report = AnalysisReport(observations=(observation,), conclusion="Human review.")
    evidence = VisualEvidence(
        image_path=tmp_path / "capture.png",
        integrity_hash="sha256:example",
    )
    dashboard = Dashboard(
        observation_repository=FakeObservationRepository([observation]),
        analysis_repository=FakeAnalysisRepository([report]),
        screenshot_repository=FakeScreenshotRepository([evidence]),
    )

    assert dashboard.show_observation_by_id(1) == observation
    assert dashboard.show_report_by_id(1) == report
    assert dashboard.show_evidence_by_id(1) == evidence
    output = capsys.readouterr().out
    assert "Observation: id=1" in output
    assert "Analysis report: id=1" in output
    assert "Screenshot evidence: id=1" in output


def test_dashboard_reports_missing_record_ids(capsys) -> None:
    dashboard = Dashboard(
        observation_repository=FakeObservationRepository(),
        analysis_repository=FakeAnalysisRepository(),
        screenshot_repository=FakeScreenshotRepository(),
    )

    assert dashboard.show_observation_by_id(42) is None
    assert dashboard.show_report_by_id(42) is None
    assert dashboard.show_evidence_by_id(42) is None
    output = capsys.readouterr().out
    assert "Observation not found." in output
    assert "No analysis report available." in output
    assert "Screenshot evidence not found." in output


def test_show_recent_screenshot_evidence_displays_ids(capsys, tmp_path: Path) -> None:
    evidence = VisualEvidence(
        image_path=tmp_path / "capture.png",
        integrity_hash="sha256:example",
    )
    panel = TerminalPanel(
        observation_repository=FakeObservationRepository(),
        screenshot_repository=FakeScreenshotRepository([evidence]),
    )

    panel.show_recent_evidence()

    output = capsys.readouterr().out
    assert "Recent screenshot evidence (1):" in output
    assert "id=1" in output
    assert str(evidence.image_path) in output
