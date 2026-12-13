"""Process one captured MT5 image into persisted visual observations and evidence.

Responsibility: Orchestrate OCR, chart-label extraction, evidence creation, and persistence.
Version: v1.00
Python: 3.13.17+
"""

import hashlib
from datetime import UTC, datetime
from pathlib import Path

from mt5_human.charts.chart_reader import ChartReader
from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation
from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport
from mt5_human.storage.analysis_repository import AnalysisRepository
from mt5_human.storage.observation_repository import ObservationRepository
from mt5_human.storage.screenshot_repository import ScreenshotRepository
from mt5_human.vision.text_recognition import TextRecognition


class ObservationPipeline:
    """Turn a captured image into stored OCR, chart metadata, and a report."""

    def __init__(
        self,
        text_recognition: TextRecognition | None = None,
        chart_reader: ChartReader | None = None,
        observation_repository: ObservationRepository | None = None,
        screenshot_repository: ScreenshotRepository | None = None,
        analysis_repository: AnalysisRepository | None = None,
        ocr_language: str = "fas+eng",
        confidence_threshold: float = 0.5,
        binarization_threshold: int | None = None,
    ) -> None:
        """Accept replaceable collaborators and validated OCR settings."""
        if not isinstance(ocr_language, str) or not ocr_language.strip():
            raise ValueError("ocr_language must be a non-empty string")
        if (
            isinstance(confidence_threshold, bool)
            or not isinstance(confidence_threshold, (int, float))
            or not 0.0 <= confidence_threshold <= 1.0
        ):
            raise ValueError("confidence_threshold must be between 0.0 and 1.0")

        if binarization_threshold is not None:
            if isinstance(binarization_threshold, bool) or not isinstance(
                binarization_threshold, int
            ):
                raise TypeError("binarization_threshold must be an integer or None")
            if not 0 <= binarization_threshold <= 255:
                raise ValueError("binarization_threshold must be between 0 and 255")

        self._text_recognition = (
            text_recognition
            if text_recognition is not None
            else TextRecognition(binarization_threshold=binarization_threshold)
        )
        self._chart_reader = chart_reader if chart_reader is not None else ChartReader()
        self._observation_repository = (
            observation_repository
            if observation_repository is not None
            else ObservationRepository()
        )
        self._screenshot_repository = (
            screenshot_repository
            if screenshot_repository is not None
            else ScreenshotRepository()
        )
        self._analysis_repository = (
            analysis_repository
            if analysis_repository is not None
            else AnalysisRepository()
        )
        self._ocr_language = ocr_language
        self._confidence_threshold = float(confidence_threshold)

    @property
    def observation_repository(self) -> ObservationRepository:
        """Expose the pipeline's persistence boundary for application composition."""
        return self._observation_repository

    @property
    def screenshot_repository(self) -> ScreenshotRepository:
        """Expose the pipeline's evidence repository for application composition."""
        return self._screenshot_repository

    @property
    def analysis_repository(self) -> AnalysisRepository:
        """Expose the pipeline's report repository for application composition."""
        return self._analysis_repository

    @staticmethod
    def _sha256(image_path: Path) -> str:
        """Calculate a streaming SHA-256 digest for the captured image."""
        digest = hashlib.sha256()
        with image_path.open("rb") as image_file:
            for chunk in iter(lambda: image_file.read(1024 * 1024), b""):
                digest.update(chunk)
        return f"sha256:{digest.hexdigest()}"

    @staticmethod
    def _conclusion(chart_observation: Observation) -> str:
        """Describe detected labels without generating a trading recommendation."""
        symbol = chart_observation.data.get("symbol")
        timeframe = chart_observation.data.get("timeframe")
        if symbol and timeframe:
            return (
                f"Visible chart labels detected: symbol={symbol}, "
                f"timeframe={timeframe}. Human review required; "
                "no trading recommendation was generated."
            )
        if symbol or timeframe:
            return (
                f"Partial chart labels detected: symbol={symbol or 'unknown'}, "
                f"timeframe={timeframe or 'unknown'}. Human review required; "
                "no trading recommendation was generated."
            )
        return (
            "Chart symbol and timeframe could not be identified confidently. "
            "Human review required; no trading recommendation was generated."
        )

    def process(self, image_path: Path) -> AnalysisReport:
        """Process and persist one image, then return its evidence-backed report."""
        path = Path(image_path)
        if not path.is_file():
            raise FileNotFoundError(path)

        evidence = VisualEvidence(
            image_path=path,
            timestamp=datetime.now(UTC),
            integrity_hash=self._sha256(path),
        )
        self._screenshot_repository.save(evidence)

        ocr_observation = self._text_recognition.extract_text(
            path,
            confidence_threshold=self._confidence_threshold,
            lang=self._ocr_language,
        )
        chart_observation = self._chart_reader.read_chart(ocr_observation)

        self._observation_repository.save(ocr_observation)
        self._observation_repository.save(chart_observation)

        report = AnalysisReport(
            observations=(ocr_observation, chart_observation),
            evidence=evidence,
            conclusion=self._conclusion(chart_observation),
        )
        self._analysis_repository.save(report)
        return report
