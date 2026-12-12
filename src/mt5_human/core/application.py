"""Coordinate the application's configuration, lifecycle, and observation workflow.

Responsibility: Orchestrate visual observation, safety authorization, and read-only reporting.
Version: v1.00
Python: 3.13.17+
"""

import logging
from pathlib import Path
from typing import Any

from mt5_human.core.configuration import Configuration
from mt5_human.core.event_bus import EventBus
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
    ) -> None:
        """Load settings and initialize the application collaborators."""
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
        if state_manager is not None:
            self.state_manager = state_manager
        elif lifecycle is not None:
            self.state_manager = lifecycle.state_manager
        else:
            self.state_manager = StateManager()

        if lifecycle is not None and lifecycle.state_manager is not self.state_manager:
            raise ValueError("lifecycle and state_manager must share one state source")

        self.pipeline = pipeline if pipeline is not None else ObservationPipeline(
            ocr_language=language,
            confidence_threshold=threshold,
        )
        self.dashboard = dashboard if dashboard is not None else Dashboard()
        self.event_bus = event_bus if event_bus is not None else EventBus()
        self.lifecycle = lifecycle if lifecycle is not None else Lifecycle(self.state_manager)
        self.interaction_guard = (
            interaction_guard if interaction_guard is not None else InteractionGuard()
        )
        self.analysis_panel = analysis_panel if analysis_panel is not None else AnalysisPanel()
        self.terminal_panel = terminal_panel if terminal_panel is not None else TerminalPanel()
        self.state_manager.subscribe(self._publish_state_change)

    def _publish_state_change(self, state: AppState) -> None:
        """Forward state transitions to subscribers on the application event bus."""
        self.event_bus.publish("application.state_changed", state)

    def authorize_interaction(self, action: str) -> None:
        """Fail closed unless a requested UI action is explicitly permitted."""
        self.interaction_guard.require_allowed(action)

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
            self.event_bus.publish("application.started", {"image_path": str(path)})
            report = self.pipeline.process(path)
            self.lifecycle.stop()
            self.event_bus.publish("analysis.completed", report)
            if window_info is not None:
                self.terminal_panel.show_window_info(window_info)
            self.terminal_panel.show_desktop_state(desktop_state)
            self.terminal_panel.show_recent_observations()
            self.analysis_panel.show_report(report)
            self.analysis_panel.show_recent_reports()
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
