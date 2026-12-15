"""Process one captured MT5 image into persisted visual observations and evidence.

Responsibility: Orchestrate OCR, chart-label extraction, evidence creation, and persistence.
Dependencies: datetime; hashlib; mt5_human.charts.chart_reader; mt5_human.contracts.evidence; mt5_human.contracts.observations; mt5_human.desktop.window_manager; mt5_human.intelligence.reasoning.analysis_report; mt5_human.storage.analysis_repository; mt5_human.storage.observation_repository; mt5_human.storage.screenshot_repository; mt5_human.vision.coordinate_mapper; mt5_human.vision.text_recognition; pathlib; mt5_human.storage.database
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

import hashlib
from datetime import UTC, datetime
from pathlib import Path

from mt5_human.charts.chart_reader import ChartReader
from mt5_human.contracts.evidence import VisualEvidence
from mt5_human.contracts.observations import Observation
from mt5_human.desktop.window_manager import WindowInfo
from mt5_human.intelligence.reasoning.analysis_report import AnalysisReport
from mt5_human.storage import database
from mt5_human.storage.analysis_repository import AnalysisRepository
from mt5_human.storage.observation_repository import ObservationRepository
from mt5_human.storage.screenshot_repository import ScreenshotRepository
from mt5_human.vision.coordinate_mapper import CoordinateMapper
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

    @staticmethod
    def _map_ocr_coordinates(
        observation: Observation,
        window_info: WindowInfo,
    ) -> Observation:
        """Attach physical-screen rectangles to OCR words without triggering input."""
        image_size_data = observation.data.get("image_size")
        word_boxes = observation.data.get("word_boxes")
        if image_size_data is None or word_boxes is None:
            return observation
        if (
            not isinstance(image_size_data, (list, tuple))
            or len(image_size_data) != 2
            or any(
                isinstance(value, bool) or not isinstance(value, int)
                for value in image_size_data
            )
        ):
            raise ValueError("OCR image_size must contain two integer dimensions")
        image_size = (image_size_data[0], image_size_data[1])
        if not isinstance(word_boxes, list):
            raise TypeError("OCR word_boxes must be a list")

        mapper = CoordinateMapper()
        screen_boxes: list[dict[str, object]] = []
        for word_box in word_boxes:
            if not isinstance(word_box, dict):
                raise TypeError("Each OCR word box must be a mapping")
            bbox = word_box.get("bbox")
            if (
                not isinstance(bbox, (list, tuple))
                or len(bbox) != 4
                or any(
                    isinstance(value, bool) or not isinstance(value, int)
                    for value in bbox
                )
            ):
                raise ValueError("Each OCR bbox must contain four integer values")
            mapped_box = dict(word_box)
            mapped_box["screen_bbox"] = list(
                mapper.image_rect_to_screen(
                    tuple(bbox),
                    window_info,
                    image_size=image_size,
                )
            )
            screen_boxes.append(mapped_box)

        observation_data = dict(observation.data)
        observation_data["screen_boxes"] = screen_boxes
        observation_data["screen_coordinate_space"] = "physical_pixels"
        return Observation(
            source=observation.source,
            timestamp=observation.timestamp,
            confidence=observation.confidence,
            data=observation_data,
        )

    def process(
        self,
        image_path: Path,
        window_info: WindowInfo | None = None,
    ) -> AnalysisReport:
        """Process one image and persist its complete record set atomically."""
        path = Path(image_path)
        if not path.is_file():
            raise FileNotFoundError(path)

        evidence = VisualEvidence(
            image_path=path,
            timestamp=datetime.now(UTC),
            integrity_hash=self._sha256(path),
        )
        ocr_observation = self._text_recognition.extract_text(
            path,
            confidence_threshold=self._confidence_threshold,
            lang=self._ocr_language,
        )
        if window_info is not None:
            ocr_observation = self._map_ocr_coordinates(
                ocr_observation,
                window_info,
            )
        chart_observation = self._chart_reader.read_chart(
            ocr_observation,
            window_title=window_info.title if window_info is not None else None,
        )

        # The pipeline is the transaction coordinator. Every repository write
        # below receives the same connection and must not commit independently.
        with database.transaction() as connection:
            evidence_id = self._screenshot_repository.save(
                evidence,
                connection=connection,
            )
            self._observation_repository.save(
                ocr_observation,
                connection=connection,
            )
            self._observation_repository.save(
                chart_observation,
                connection=connection,
            )

            report = AnalysisReport(
                observations=(ocr_observation, chart_observation),
                evidence=evidence,
                evidence_id=evidence_id,
                conclusion=self._conclusion(chart_observation),
            )
            self._analysis_repository.save(
                report,
                connection=connection,
            )

        return report
