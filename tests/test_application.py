"""Tests for the coordinated application observation workflow.

Responsibility: Verify lifecycle, event, pipeline, and dashboard integration.
Dependencies: mt5_human.contracts.evidence; mt5_human.contracts.observations; mt5_human.core.application; mt5_human.core.lifecycle; mt5_human.core.observation_pipeline; mt5_human.core.state_manager; mt5_human.desktop.desktop_state; mt5_human.desktop.window_manager; mt5_human.intelligence.reasoning.analysis_report; mt5_human.storage; mt5_human.storage.observation_repository; pathlib; pytest; mt5_human.interface.dashboard; mt5_human.storage.analysis_repository; mt5_human.storage.screenshot_repository
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from pathlib import Path

import pytest

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation
from mt5_human.core.application import Application
from mt5_human.core.lifecycle import Lifecycle
from mt5_human.core.observation_pipeline import ObservationPipeline
from mt5_human.core.state_manager import AppState, StateManager
from mt5_human.interface.dashboard import Dashboard
from mt5_human.desktop.desktop_state import DesktopState
from mt5_human.desktop.window_manager import WindowInfo
from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport
from mt5_human.storage import database
from mt5_human.storage.analysis_repository import AnalysisRepository
from mt5_human.storage.observation_repository import ObservationRepository
from mt5_human.storage.screenshot_repository import ScreenshotRepository


def write_config(tmp_path: Path) -> Path:
    config_path = tmp_path / "application.yaml"
    config_path.write_text(
        "app:\n  name: mt5-human\n  version: '1.00'\n",
        encoding="utf-8",
    )
    return config_path


def make_report() -> AnalysisReport:
    return AnalysisReport(
        observations=(Observation(source="ocr:test"),),
        conclusion="Human review required.",
    )


def test_application_rejects_dashboard_with_separate_repositories(
    tmp_path: Path,
) -> None:
    pipeline = ObservationPipeline()
    dashboard = Dashboard()
    with pytest.raises(ValueError, match="dashboard observation repository"):
        Application(
            config_path=str(write_config(tmp_path)),
            pipeline=pipeline,
            dashboard=dashboard,
        )


def test_application_accepts_one_shared_pipeline_dashboard_repository_graph(
    tmp_path: Path,
) -> None:
    observations = ObservationRepository()
    screenshots = ScreenshotRepository()
    reports = AnalysisRepository()
    pipeline = ObservationPipeline(
        observation_repository=observations,
        screenshot_repository=screenshots,
        analysis_repository=reports,
    )
    dashboard = Dashboard(
        observation_repository=observations,
        screenshot_repository=screenshots,
        analysis_repository=reports,
    )
    app = Application(
        config_path=str(write_config(tmp_path)),
        pipeline=pipeline,
        dashboard=dashboard,
    )
    assert app.dashboard is dashboard


def test_application_runs_pipeline_and_publishes_completion(
    tmp_path: Path,
) -> None:
    calls: list[object] = []
    report = make_report()

    class FakePipeline:
        def process(self, image_path: Path) -> AnalysisReport:
            calls.append(image_path)
            return report

    class FakeDashboard:
        def show_observations(self) -> None:
            calls.append("observations")

        def show_reports(self) -> None:
            calls.append("reports")

        def show_status(self) -> None:
            calls.append("dashboard-shown")

    app = Application(
        config_path=str(write_config(tmp_path)),
        pipeline=FakePipeline(),  # type: ignore[arg-type]
        dashboard=FakeDashboard(),  # type: ignore[arg-type]
    )
    completed: list[AnalysisReport] = []
    states: list[AppState] = []
    app.subscribe("analysis.completed", completed.append)
    app.subscribe("application.state_changed", states.append)

    image_path = tmp_path / "capture.png"
    result = app.run(image_path)

    assert result is report
    assert calls == [image_path, "observations", "reports", "dashboard-shown"]
    assert completed == [report]
    assert states == [AppState.RUNNING, AppState.STOPPED]
    assert app.state_manager.get_state() is AppState.STOPPED
    assert app.lifecycle.get_state().value == "STOPPED"


def test_application_renders_read_only_panels_after_analysis(tmp_path: Path) -> None:
    calls: list[object] = []
    report = make_report()
    window = WindowInfo("MetaTrader 5", 0, 0, 1280, 720, dpi_scale=1.5)
    desktop = DesktopState(1920, 1080, 1.5, window)

    class FakePipeline:
        def process(
            self,
            image_path: Path,
            *,
            window_info: WindowInfo | None = None,
        ) -> AnalysisReport:
            calls.append(("pipeline-window", window_info))
            return report

    class FakeDashboard:
        def show_observations(self) -> None:
            calls.append("dashboard-observations")

        def show_reports(self) -> None:
            calls.append("dashboard-reports")

        def show_status(self) -> None:
            calls.append("dashboard-status")

    class FakeTerminalPanel:
        def show_window_info(self, window_info: WindowInfo) -> None:
            calls.append(window_info)

        def show_desktop_state(self, desktop_state: DesktopState | None) -> None:
            calls.append(desktop_state)

    class FakeAnalysisPanel:
        def show_report(self, analysis_report: AnalysisReport) -> None:
            calls.append(analysis_report)

    app = Application(
        config_path=str(write_config(tmp_path)),
        pipeline=FakePipeline(),  # type: ignore[arg-type]
        dashboard=FakeDashboard(),  # type: ignore[arg-type]
        terminal_panel=FakeTerminalPanel(),  # type: ignore[arg-type]
        analysis_panel=FakeAnalysisPanel(),  # type: ignore[arg-type]
    )

    assert app.run(
        tmp_path / "capture.png", window_info=window, desktop_state=desktop
    ) is report
    assert calls == [
        ("pipeline-window", window),
        window,
        desktop,
        "dashboard-observations",
        report,
        "dashboard-reports",
        "dashboard-status",
    ]


def test_application_marks_error_and_stops_lifecycle_on_failure(
    tmp_path: Path,
) -> None:
    class FailingPipeline:
        def process(self, image_path: Path) -> AnalysisReport:
            raise RuntimeError("OCR pipeline failed")

    app = Application(
        config_path=str(write_config(tmp_path)),
        pipeline=FailingPipeline(),  # type: ignore[arg-type]
    )
    failures: list[dict[str, str]] = []
    app.subscribe("application.failed", failures.append)

    with pytest.raises(RuntimeError, match="OCR pipeline failed"):
        app.run(tmp_path / "capture.png")

    assert app.state_manager.get_state() is AppState.ERROR
    assert app.lifecycle.get_state().value == "STOPPED"
    assert len(failures) == 1
    assert failures[0]["error"] == "OCR pipeline failed"


def test_application_rejects_invalid_configuration(tmp_path: Path) -> None:
    config_path = tmp_path / "invalid.yaml"
    config_path.write_text("application: {}\n", encoding="utf-8")

    with pytest.raises(ValueError, match="app"):
        Application(config_path=str(config_path))


@pytest.mark.parametrize(
    ("safety_yaml", "message"),
    [
        ("automated_order_execution: true", "must remain disabled"),
        ("human_confirmation_required: false", "must remain required"),
    ],
)
def test_application_rejects_unsafe_trading_configuration(
    tmp_path: Path,
    safety_yaml: str,
    message: str,
) -> None:
    config_path = tmp_path / "unsafe.yaml"
    config_path.write_text(
        "app:\n  name: mt5-human\n  version: '1.00'\nsafety:\n  "
        + safety_yaml
        + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match=message):
        Application(config_path=str(config_path))


def test_application_rejects_non_mapping_safety_configuration(
    tmp_path: Path,
) -> None:
    config_path = write_config(tmp_path)
    config_path.write_text(
        "app:\n  name: mt5-human\n  version: '1.00'\nsafety: []\n",
        encoding="utf-8",
    )

    with pytest.raises(TypeError, match="safety"):
        Application(config_path=str(config_path))


def test_application_rejects_non_mapping_ocr_configuration(
    tmp_path: Path,
) -> None:
    config_path = write_config(tmp_path)
    config_path.write_text(
        "app:\n  name: mt5-human\n  version: '1.00'\nocr: []\n",
        encoding="utf-8",
    )

    with pytest.raises(TypeError, match="ocr"):
        Application(config_path=str(config_path))


def test_application_authorizes_only_safe_ui_actions_and_audits_decisions(
    tmp_path: Path,
) -> None:
    app = Application(config_path=str(write_config(tmp_path)))
    granted: list[dict[str, object]] = []
    denied: list[dict[str, object]] = []
    app.subscribe("interaction.authorization_granted", granted.append)
    app.subscribe("interaction.authorization_denied", denied.append)

    assert app.authorize_interaction(" SWITCH_SYMBOL ") == "switch_symbol"
    with pytest.raises(PermissionError):
        app.authorize_interaction("place_order")
    with pytest.raises(PermissionError):
        app.authorize_interaction("unknown_action")

    assert granted == [
        {"action": "switch_symbol", "execution_performed": False}
    ]
    assert denied == [
        {"action": "place_order", "execution_performed": False},
        {"action": "unknown_action", "execution_performed": False},
    ]


def test_application_requires_lifecycle_and_state_manager_to_share_state(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="must share one state source"):
        Application(
            config_path=str(write_config(tmp_path)),
            state_manager=StateManager(),
            lifecycle=Lifecycle(StateManager()),
        )


def test_application_rejects_a_second_concurrent_run(tmp_path: Path) -> None:
    class FakePipeline:
        def process(self, image_path: Path) -> AnalysisReport:
            raise AssertionError("pipeline must not run while another run is active")

    app = Application(
        config_path=str(write_config(tmp_path)),
        pipeline=FakePipeline(),  # type: ignore[arg-type]
    )
    assert app.lifecycle.start_exclusive() is True

    with pytest.raises(RuntimeError, match="already active"):
        app.run(tmp_path / "capture.png")


def test_application_initializes_default_collaborators(tmp_path: Path) -> None:
    app = Application(config_path=str(write_config(tmp_path)))

    assert app.pipeline is not None
    assert app.dashboard is not None
    assert app.state_manager is not None
    assert app.event_bus is not None
    assert app.lifecycle is not None
    assert app.interaction_guard is not None
    assert app.analysis_panel is not None
    assert app.terminal_panel is not None


def test_application_composes_one_shared_repository_graph(tmp_path: Path) -> None:
    app = Application(config_path=str(write_config(tmp_path)))

    assert app.pipeline.observation_repository is app.observation_repository
    assert app.pipeline.screenshot_repository is app.screenshot_repository
    assert app.pipeline.analysis_repository is app.analysis_repository
    assert app.dashboard._observation_repository is app.observation_repository
    assert app.dashboard._analysis_repository is app.analysis_repository
    assert app.dashboard._screenshot_repository is app.screenshot_repository
    assert app.terminal_panel._observation_repository is app.observation_repository
    assert app.terminal_panel._screenshot_repository is app.screenshot_repository
    assert app.analysis_panel._analysis_repository is app.analysis_repository


def test_application_reuses_state_manager_from_injected_lifecycle(
    tmp_path: Path,
) -> None:
    state_manager = StateManager()
    lifecycle = Lifecycle(state_manager)

    app = Application(
        config_path=str(write_config(tmp_path)),
        lifecycle=lifecycle,
    )

    assert app.state_manager is state_manager
    assert app.lifecycle is lifecycle


def test_application_rejects_split_injected_pipeline_repository_graph(
    tmp_path: Path,
) -> None:
    pipeline = ObservationPipeline()

    with pytest.raises(ValueError, match="must be shared with the injected pipeline"):
        Application(
            config_path=str(write_config(tmp_path)),
            pipeline=pipeline,
            observation_repository=ObservationRepository(),
        )


def test_application_rejects_mismatched_window_and_desktop_snapshot(
    tmp_path: Path,
) -> None:
    report = make_report()

    class FakePipeline:
        def process(
            self,
            image_path: Path,
            *,
            window_info: WindowInfo | None = None,
        ) -> AnalysisReport:
            del image_path, window_info
            return report

    window = WindowInfo("MetaTrader 5", 100, 100, 800, 600)
    other_window = WindowInfo("MetaTrader 5", 200, 100, 800, 600)
    desktop = DesktopState(1920, 1080, window_info=other_window)
    app = Application(
        config_path=str(write_config(tmp_path)),
        pipeline=FakePipeline(),  # type: ignore[arg-type]
    )

    with pytest.raises(ValueError, match="does not match the supplied desktop snapshot"):
        app.run(
            tmp_path / "capture.png",
            window_info=window,
            desktop_state=desktop,
        )


def test_application_retrieves_all_persisted_record_types_by_id(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "application-records.db")
    app = Application(config_path=str(write_config(tmp_path)))

    observation = Observation(source="ocr", data={"symbol": "XAUUSD"})
    report = AnalysisReport(observations=(observation,), conclusion="Human review.")
    evidence = VisualEvidence(
        image_path=tmp_path / "capture.png",
        integrity_hash="sha256:application-evidence",
    )
    observation_id = app.observation_repository.save(observation)
    report_id = app.analysis_repository.save(report)
    evidence_id = app.screenshot_repository.save(evidence)

    assert app.show_observation_by_id(observation_id) == observation
    assert app.show_report_by_id(report_id) == report
    assert app.show_evidence_by_id(evidence_id) == evidence

    output = capsys.readouterr().out
    assert f"id={observation_id}" in output
    assert f"id={report_id}" in output
    assert f"id={evidence_id}" in output
