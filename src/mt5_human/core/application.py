"""Coordinate the application's configuration, lifecycle, and observation workflow.

Responsibility: Orchestrate visual observation, safety authorization, and read-only reporting.
Dependencies: logging; mt5_human.contracts.evidence; mt5_human.contracts.observations; mt5_human.core.configuration; mt5_human.core.event_bus; mt5_human.core.lifecycle; mt5_human.core.observation_pipeline; mt5_human.core.state_manager; mt5_human.desktop.desktop_state; mt5_human.desktop.window_manager; mt5_human.intelligence.reasoning.analysis_report; mt5_human.interaction.permissions.interaction_guard; mt5_human.interface.analysis_panel; mt5_human.interface.dashboard; mt5_human.interface.terminal_panel; mt5_human.storage.analysis_repository; mt5_human.storage.observation_repository; mt5_human.storage.screenshot_repository; pathlib; typing
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import logging
from pathlib import Path
from typing import Any

from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation
from mt5_human.core.configuration import Configuration
from mt5_human.core.event_bus import EventBus, EventHandler
from mt5_human.core.lifecycle import Lifecycle
from mt5_human.core.observation_pipeline import ObservationPipeline
from mt5_human.core.state_manager import AppState, StateManager
from mt5_human.desktop.desktop_state import DesktopState
from mt5_human.desktop.window_manager import WindowInfo
from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport
from mt5_human.interaction.permissions.interaction_guard import InteractionGuard
from mt5_human.interface.analysis_panel import AnalysisPanel
from mt5_human.interface.dashboard import Dashboard
from mt5_human.interface.terminal_panel import TerminalPanel
from mt5_human.storage.analysis_repository import AnalysisRepository
from mt5_human.storage.observation_repository import ObservationRepository
from mt5_human.storage.screenshot_repository import ScreenshotRepository

logger = logging.getLogger(__name__)


class Application:
    """Run one evidence-backed visual observation workflow at a time."""

    def __init__(
        self,
        config_path: str = "config/application.yaml",
        pipeline: ObservationPipeline | None = None,
        dashboard: Dashboard | None = None,
        state_manager: StateManager | None = None,
        event_bus: EventBus | None = None,
        lifecycle: Lifecycle | None = None,
        interaction_guard: InteractionGuard | None = None,
        analysis_panel: AnalysisPanel | None = None,
        terminal_panel: TerminalPanel | None = None,
        observation_repository: ObservationRepository | None = None,
        screenshot_repository: ScreenshotRepository | None = None,
        analysis_repository: AnalysisRepository | None = None,
    ) -> None:
        """Load settings and compose one shared persistence graph."""
        self.config: dict[str, Any] = Configuration(config_path).load()
        ocr_settings = self.config.get("ocr", {})
        if not isinstance(ocr_settings, dict):
            raise TypeError("Configuration section 'ocr' must be a mapping")

        safety_settings = self.config.get("safety", {})
        if not isinstance(safety_settings, dict):
            raise TypeError("Configuration section 'safety' must be a mapping")
        if safety_settings.get("automated_order_execution", False) is not False:
            raise ValueError("Automated order execution must remain disabled")
        if safety_settings.get("human_confirmation_required", True) is not True:
            raise ValueError("Human confirmation must remain required")

        language = ocr_settings.get("languages", "fas+eng")
        threshold = ocr_settings.get("confidence_threshold", 0.5)
        binarization_threshold = ocr_settings.get("binarization_threshold")

        if state_manager is not None:
            self.state_manager = state_manager
        elif lifecycle is not None:
            self.state_manager = lifecycle.state_manager
        else:
            self.state_manager = StateManager()

        if lifecycle is not None and lifecycle.state_manager is not self.state_manager:
            raise ValueError("lifecycle and state_manager must share one state source")

        # A supplied pipeline and explicit repositories must describe one graph.
        if isinstance(pipeline, ObservationPipeline):
            for name, supplied, owned in (
                (
                    "observation",
                    observation_repository,
                    pipeline.observation_repository,
                ),
                ("screenshot", screenshot_repository, pipeline.screenshot_repository),
                ("analysis", analysis_repository, pipeline.analysis_repository),
            ):
                if supplied is not None and supplied is not owned:
                    raise ValueError(
                        f"{name} repository must be shared with the injected pipeline"
                    )

        # Reuse repositories already owned by an injected pipeline when possible.
        # Explicit arguments take precedence and are passed to every read-side view.
        self.observation_repository = (
            observation_repository
            if observation_repository is not None
            else getattr(pipeline, "observation_repository", None)
        ) or ObservationRepository()
        self.screenshot_repository = (
            screenshot_repository
            if screenshot_repository is not None
            else getattr(pipeline, "screenshot_repository", None)
        ) or ScreenshotRepository()
        self.analysis_repository = (
            analysis_repository
            if analysis_repository is not None
            else getattr(pipeline, "analysis_repository", None)
        ) or AnalysisRepository()

        self.pipeline = pipeline if pipeline is not None else ObservationPipeline(
            observation_repository=self.observation_repository,
            screenshot_repository=self.screenshot_repository,
            analysis_repository=self.analysis_repository,
            ocr_language=language,
            confidence_threshold=threshold,
            binarization_threshold=binarization_threshold,
        )
        self.dashboard = (
            dashboard
            if dashboard is not None
            else Dashboard(
                observation_repository=self.observation_repository,
                analysis_repository=self.analysis_repository,
                screenshot_repository=self.screenshot_repository,
            )
        )

        if isinstance(self.dashboard, Dashboard) and (
            pipeline is None or isinstance(pipeline, ObservationPipeline)
        ):
            for name, dashboard_repository, application_repository in (
                (
                    "observation",
                    self.dashboard.observation_repository,
                    self.observation_repository,
                ),
                (
                    "analysis",
                    self.dashboard.analysis_repository,
                    self.analysis_repository,
                ),
                (
                    "screenshot",
                    self.dashboard.screenshot_repository,
                    self.screenshot_repository,
                ),
            ):
                if dashboard_repository is not application_repository:
                    raise ValueError(
                        f"dashboard {name} repository must be shared with the pipeline"
                    )
        self.event_bus = event_bus if event_bus is not None else EventBus()
        self.lifecycle = lifecycle if lifecycle is not None else Lifecycle(self.state_manager)
        self.interaction_guard = (
            interaction_guard if interaction_guard is not None else InteractionGuard()
        )
        self.analysis_panel = (
            analysis_panel
            if analysis_panel is not None
            else AnalysisPanel(self.analysis_repository)
        )
        self.terminal_panel = (
            terminal_panel
            if terminal_panel is not None
            else TerminalPanel(
                self.observation_repository,
                self.screenshot_repository,
            )
        )
        self._state_subscription_active = True
        self._event_subscriptions: list[tuple[str, EventHandler]] = []
        self._closed = False
        self.state_manager.subscribe(self._publish_state_change)

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        """Register and track an EventBus subscription owned by this application."""
        if self._closed:
            raise RuntimeError("Application is closed")
        self.event_bus.subscribe(event_type, handler)
        self._event_subscriptions.append((event_type, handler))

    def unsubscribe(self, event_type: str, handler: EventHandler) -> None:
        """Release one EventBus subscription owned by this application."""
        try:
            subscription_index = self._event_subscriptions.index((event_type, handler))
        except ValueError:
            return
        self.event_bus.unsubscribe(event_type, handler)
        del self._event_subscriptions[subscription_index]

    def close(self) -> None:
        """Release every EventBus and state subscription owned by this application."""
        if self._closed:
            return
        for event_type, handler in tuple(self._event_subscriptions):
            self.event_bus.unsubscribe(event_type, handler)
        self._event_subscriptions.clear()
        if self._state_subscription_active:
            self.state_manager.unsubscribe(self._publish_state_change)
            self._state_subscription_active = False
        self._closed = True

    def _publish_state_change(self, state: AppState) -> None:
        """Forward state transitions to subscribers on the application event bus."""
        self.event_bus.publish("application.state_changed", state)

    def authorize_interaction(self, action: str) -> str:
        """Authorize an allow-listed UI action and publish an audit-only event.

        Authorization never performs mouse, keyboard, or trading operations.
        A separately reviewed executor would be required to consume an action.
        """
        try:
            self.interaction_guard.require_allowed(action)
        except PermissionError:
            self.event_bus.publish(
                "interaction.authorization_denied",
                {"action": action, "execution_performed": False},
            )
            raise

        normalized_action = action.strip().lower()
        self.event_bus.publish(
            "interaction.authorization_granted",
            {
                "action": normalized_action,
                "execution_performed": False,
            },
        )
        return normalized_action

    def show_observation_by_id(self, observation_id: int) -> Observation | None:
        """Retrieve and display one stored observation through the dashboard."""
        return self.dashboard.show_observation_by_id(observation_id)

    def show_report_by_id(self, report_id: int) -> AnalysisReport | None:
        """Retrieve and display one stored report through the dashboard."""
        return self.dashboard.show_report_by_id(report_id)

    def show_evidence_by_id(self, evidence_id: int) -> VisualEvidence | None:
        """Retrieve and display screenshot evidence through the dashboard."""
        return self.dashboard.show_evidence_by_id(evidence_id)

    def run(
        self,
        image_path: Path,
        window_info: WindowInfo | None = None,
        desktop_state: DesktopState | None = None,
    ) -> AnalysisReport:
        """Analyze a captured MT5 image and render read-only operational reports."""
        if not self.lifecycle.start_exclusive():
            raise RuntimeError("An application observation run is already active")

        logging.basicConfig(level=logging.INFO)
        path = Path(image_path)

        try:
            effective_window = window_info
            if desktop_state is not None:
                if window_info is not None and not desktop_state.contains_window(
                    window_info
                ):
                    raise ValueError("MT5 window is outside the supplied desktop snapshot")
                if (
                    window_info is not None
                    and desktop_state.window_info is not None
                    and window_info != desktop_state.window_info
                ):
                    raise ValueError(
                        "window_info does not match the supplied desktop snapshot"
                    )
                if effective_window is None:
                    effective_window = desktop_state.window_info

            self.event_bus.publish("application.started", {"image_path": str(path)})
            if effective_window is None:
                report = self.pipeline.process(path)
            else:
                report = self.pipeline.process(
                    path,
                    window_info=effective_window,
                )
            self.lifecycle.stop()
            self.event_bus.publish("analysis.completed", report)
            if window_info is not None:
                self.terminal_panel.show_window_info(window_info)
            self.terminal_panel.show_desktop_state(desktop_state)
            self.dashboard.show_observations()
            self.analysis_panel.show_report(report)
            self.dashboard.show_reports()
            self.dashboard.show_status()
            logger.info("Visual analysis completed: %s", report.conclusion)
            return report
        except Exception as error:
            self.state_manager.set_state(AppState.ERROR)
            self.lifecycle.stop()
            self.event_bus.publish(
                "application.failed",
                {"image_path": str(path), "error": str(error)},
            )
            logger.exception("Application observation workflow failed")
            raise
