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

_SYMBOL_PATTERN = re.compile(r"(?<![A-Z0-9])[A-Z]{3,6}[A-Z0-9]*(?![A-Z0-9])")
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
    """Extract chart symbol and timeframe from text produced by OCR."""

    @staticmethod
    def _select_symbol(symbols: list[str]) -> str | None:
        """Prefer recognized currency, crypto, and metal pairs over window labels."""
        for symbol in symbols:
            if (
                len(symbol) == 6
                and symbol[:3] in _MARKET_CODES
                and symbol[3:] in _MARKET_CODES
            ):
                return symbol
        return symbols[0] if symbols else None

    def read_chart(self, ocr_observation: Observation) -> Observation:
        """Return chart metadata while preserving the input observation context."""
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

        all_symbols: list[str] = []
        all_timeframes: list[str] = []

        for text in texts:
            normalized = text.upper()

            for match in _SYMBOL_PATTERN.findall(normalized):
                if match not in _SYMBOL_BLACKLIST and match not in all_symbols:
                    all_symbols.append(match)

            for match in _TIMEFRAME_PATTERN.findall(normalized):
                timeframe = match.upper()
                if timeframe not in all_timeframes:
                    all_timeframes.append(timeframe)

        return Observation(
            source="chart_reader",
            timestamp=ocr_observation.timestamp,
            confidence=ocr_observation.confidence,
            data={
                "symbol": self._select_symbol(all_symbols),
                "timeframe": all_timeframes[0] if all_timeframes else None,
                "all_symbols": all_symbols,
                "all_timeframes": all_timeframes,
            },
        )
