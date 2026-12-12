"""Coordinate the application's configuration, lifecycle, and observation workflow.

Responsibility: Orchestrate the visual observation pipeline and publish application state.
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
from mt5_human.interface.dashboard import Dashboard
from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport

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
    ) -> None:
        """Load validated settings and initialize the application collaborators."""
        self.config: dict[str, Any] = Configuration(config_path).load()
        ocr_settings = self.config.get("ocr", {})
        if not isinstance(ocr_settings, dict):
            raise ValueError("Configuration section 'ocr' must be a mapping")

        language = ocr_settings.get("languages", "fas+eng")
        threshold = ocr_settings.get("confidence_threshold", 0.5)
        self.pipeline = pipeline or ObservationPipeline(
            ocr_language=language,
            confidence_threshold=threshold,
        )
        self.dashboard = dashboard or Dashboard()
        self.state_manager = state_manager or StateManager()
        self.event_bus = event_bus or EventBus()
        self.lifecycle = lifecycle or Lifecycle()
        self.state_manager.subscribe(self._publish_state_change)

    def _publish_state_change(self, state: AppState) -> None:
        """Forward state transitions to subscribers on the application event bus."""
        self.event_bus.publish("application.state_changed", state)

    def run(self, image_path: Path) -> AnalysisReport:
        """Process a captured MT5 image and persist its visual evidence and report."""
        logging.basicConfig(level=logging.INFO)
        path = Path(image_path)
        self.lifecycle.start()
        self.state_manager.set_state(AppState.RUNNING)
        self.event_bus.publish("application.started", {"image_path": str(path)})

        try:
            report = self.pipeline.process(path)
            self.state_manager.set_state(AppState.STOPPED)
            self.lifecycle.stop()
            self.event_bus.publish("analysis.completed", report)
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
