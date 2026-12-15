"""Read symbol and timeframe labels from an OCR observation.

Responsibility: Extract chart symbol and timeframe metadata from existing OCR text.
Version: v1.00
Python: 3.13.17+
"""

import logging
import re
from typing import Any

from mt5_human.contracts.observations import Observation

logger = logging.getLogger(__name__)

_SYMBOL_PATTERN = re.compile(r"(?<![A-Z0-9])[A-Z]{2,6}[A-Z0-9]*(?![A-Z0-9])")
_INDEX_SYMBOL_PATTERN = re.compile(r"[A-Z]{2,5}\d{1,3}[A-Z]{0,2}")
_TIMEFRAME_PATTERN = re.compile(
    r"(?<![A-Z0-9])(?:M1|M5|M15|M30|H1|H4|D1|W1|MN)(?![A-Z0-9])",
    re.IGNORECASE,
)
_SYMBOL_BLACKLIST = frozenset({"MT5", "THE"})
_MARKET_CODES = frozenset(
    {
        "AUD",
        "BTC",
        "CAD",
        "CHF",
        "ETH",
        "EUR",
        "GBP",
        "JPY",
        "NZD",
        "USD",
        "XAG",
        "XAU",
    }
)


class ChartReader:
    """Extract chart labels from OCR text and verified MT5 window metadata."""

    @staticmethod
    def _is_supported_symbol(symbol: str) -> bool:
        """Accept known market-code pairs and compact alphanumeric index symbols."""
        base = symbol[:6]
        is_market_pair = (
            len(symbol) >= 6
            and base[:3] in _MARKET_CODES
            and base[3:6] in _MARKET_CODES
        )
        return is_market_pair or bool(_INDEX_SYMBOL_PATTERN.fullmatch(symbol))

    @staticmethod
    def _select_symbol(symbols: list[str]) -> str | None:
        """Prefer recognized currency, crypto, and metal pairs over index symbols."""
        for symbol in symbols:
            base = symbol[:6]
            if (
                len(symbol) >= 6
                and base[:3] in _MARKET_CODES
                and base[3:6] in _MARKET_CODES
            ):
                return symbol
        return symbols[0] if symbols else None

    @staticmethod
    def _window_title_labels(
        window_title: str | None,
    ) -> tuple[list[str], list[str]]:
        """Extract labels only from MT5's final bracketed chart-title segment."""
        if window_title is None:
            return [], []
        if not isinstance(window_title, str):
            raise TypeError("window_title must be a string or None")

        title_match = re.search(r"\[([^\[\]]+)\]\s*$", window_title.strip())
        if title_match is None:
            return [], []

        chart_segment = title_match.group(1).upper()
        symbols: list[str] = []
        for match in _SYMBOL_PATTERN.findall(chart_segment):
            if (
                match not in _SYMBOL_BLACKLIST
                and match not in symbols
                and ChartReader._is_supported_symbol(match)
            ):
                symbols.append(match)

        timeframes: list[str] = []
        for match in _TIMEFRAME_PATTERN.findall(chart_segment):
            timeframe = match.upper()
            if timeframe not in timeframes:
                timeframes.append(timeframe)
        return symbols, timeframes

    def read_chart(
        self,
        ocr_observation: Observation,
        *,
        window_title: str | None = None,
    ) -> Observation:
        """Read OCR labels, preferring chart metadata from the verified MT5 title."""
        if not isinstance(ocr_observation, Observation):
            raise TypeError("ocr_observation must be an Observation")

        raw_texts: Any = ocr_observation.data.get("texts", [])
        if isinstance(raw_texts, str):
            texts = [raw_texts]
        elif isinstance(raw_texts, (list, tuple)):
            texts = [item for item in raw_texts if isinstance(item, str)]
        else:
            logger.warning("OCR observation contains an invalid 'texts' value")
            texts = []

        ocr_symbols: list[str] = []
        ocr_timeframes: list[str] = []

        for text in texts:
            normalized = text.upper()

            for match in _SYMBOL_PATTERN.findall(normalized):
                if (
                    match not in _SYMBOL_BLACKLIST
                    and match not in ocr_symbols
                    and self._is_supported_symbol(match)
                ):
                    ocr_symbols.append(match)

            for match in _TIMEFRAME_PATTERN.findall(normalized):
                timeframe = match.upper()
                if timeframe not in ocr_timeframes:
                    ocr_timeframes.append(timeframe)

        title_symbols, title_timeframes = self._window_title_labels(window_title)
        all_symbols = title_symbols + [
            symbol for symbol in ocr_symbols if symbol not in title_symbols
        ]
        all_timeframes = title_timeframes + [
            timeframe
            for timeframe in ocr_timeframes
            if timeframe not in title_timeframes
        ]

        selected_title_symbol = self._select_symbol(title_symbols)
        selected_ocr_symbol = self._select_symbol(ocr_symbols)
        selected_title_timeframe = (
            title_timeframes[0] if title_timeframes else None
        )
        selected_ocr_timeframe = (
            ocr_timeframes[0] if ocr_timeframes else None
        )

        return Observation(
            source="chart_reader",
            timestamp=ocr_observation.timestamp,
            confidence=ocr_observation.confidence,
            data={
                "symbol": selected_title_symbol or selected_ocr_symbol,
                "timeframe": selected_title_timeframe or selected_ocr_timeframe,
                "all_symbols": all_symbols,
                "all_timeframes": all_timeframes,
                "symbol_source": (
                    "window_title"
                    if selected_title_symbol is not None
                    else "ocr" if selected_ocr_symbol is not None else None
                ),
                "timeframe_source": (
                    "window_title"
                    if selected_title_timeframe is not None
                    else "ocr" if selected_ocr_timeframe is not None else None
                ),
            },
        )
