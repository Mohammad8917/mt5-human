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
    r"(?<![A-Z0-9])"
    r"(?:M1|M2|M3|M4|M5|M6|M10|M12|M15|M20|M30|"
    r"H1|H2|H3|H4|H6|H8|H12|D1|W1|MN1|MN)"
    r"(?![A-Z0-9])",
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
    """Extract chart symbol and timeframe from text produced by OCR."""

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

    def read_chart(
        self,
        ocr_observation: Observation,
        window_title: str | None = None,
    ) -> Observation:
        """Extract chart metadata, using the MT5 window title only as fallback."""
        if not isinstance(ocr_observation, Observation):
            raise TypeError("ocr_observation must be an Observation")
        if window_title is not None and not isinstance(window_title, str):
            raise TypeError("window_title must be a string or None")

        raw_texts: Any = ocr_observation.data.get("texts", [])
        if isinstance(raw_texts, str):
            ocr_texts = [raw_texts]
        elif isinstance(raw_texts, (list, tuple)):
            ocr_texts = [item for item in raw_texts if isinstance(item, str)]
        else:
            logger.warning("OCR observation contains an invalid 'texts' value")
            ocr_texts = []

        def extract(texts: list[str]) -> tuple[list[str], list[str]]:
            symbols: list[str] = []
            timeframes: list[str] = []
            for text in texts:
                normalized = text.upper()
                for match in _SYMBOL_PATTERN.findall(normalized):
                    if (
                        match not in _SYMBOL_BLACKLIST
                        and match not in symbols
                        and self._is_supported_symbol(match)
                    ):
                        symbols.append(match)
                for match in _TIMEFRAME_PATTERN.findall(normalized):
                    timeframe = match.upper()
                    if timeframe not in timeframes:
                        timeframes.append(timeframe)
            return symbols, timeframes

        ocr_symbols, ocr_timeframes = extract(ocr_texts)
        title_symbols, title_timeframes = extract(
            [window_title] if window_title else []
        )
        all_symbols = list(dict.fromkeys(ocr_symbols + title_symbols))
        all_timeframes = list(dict.fromkeys(ocr_timeframes + title_timeframes))

        selected_ocr_symbol = self._select_symbol(ocr_symbols)
        selected_title_symbol = self._select_symbol(title_symbols)
        selected_ocr_timeframe = ocr_timeframes[0] if ocr_timeframes else None
        selected_title_timeframe = (
            title_timeframes[0] if title_timeframes else None
        )
        symbol = selected_ocr_symbol or selected_title_symbol
        timeframe = selected_ocr_timeframe or selected_title_timeframe

        return Observation(
            source="chart_reader",
            timestamp=ocr_observation.timestamp,
            confidence=ocr_observation.confidence,
            data={
                "symbol": symbol,
                "timeframe": timeframe,
                "all_symbols": all_symbols,
                "all_timeframes": all_timeframes,
                "symbol_source": (
                    "ocr" if selected_ocr_symbol else
                    "window_title" if selected_title_symbol else None
                ),
                "timeframe_source": (
                    "ocr" if selected_ocr_timeframe else
                    "window_title" if selected_title_timeframe else None
                ),
            },
        )
