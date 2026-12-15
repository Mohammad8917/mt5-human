"""Tests for chart symbol and timeframe extraction.

Responsibility: Verify ChartReader interpretation of OCR and MT5 window labels.
Version: v1.00
Python: 3.13.17+
"""

from datetime import datetime

import pytest

from mt5_human.charts.chart_reader import ChartReader
from mt5_human.contracts.observations import Observation


@pytest.fixture
def reader() -> ChartReader:
    return ChartReader()


def make_ocr(*texts: str) -> Observation:
    return Observation(
        source="ocr:mt5.png",
        timestamp=datetime(2026, 12, 12, 12, 0, 0),
        confidence=0.85,
        data={"texts": list(texts)},
    )


def test_extract_symbol(reader: ChartReader) -> None:
    result = reader.read_chart(make_ocr("EURUSD"))
    assert result.data["symbol"] == "EURUSD"
    assert result.data["all_symbols"] == ["EURUSD"]


def test_extract_timeframe(reader: ChartReader) -> None:
    result = reader.read_chart(make_ocr("M15"))
    assert result.data["symbol"] is None
    assert result.data["timeframe"] == "M15"
    assert result.data["all_timeframes"] == ["M15"]


def test_extract_both(reader: ChartReader) -> None:
    result = reader.read_chart(make_ocr("EURUSD M15"))
    assert result.data["symbol"] == "EURUSD"
    assert result.data["timeframe"] == "M15"


def test_extracts_chart_labels_from_verified_mt5_window_title(
    reader: ChartReader,
) -> None:
    result = reader.read_chart(
        make_ocr("Metagold-Server", "Demo Account", "Hedge"),
        window_title=(
            "89084716 - Metagold-Server: Demo Account - Hedge - "
            "Metagold LLC - [XAUUSD.,M5]"
        ),
    )

    assert result.data["symbol"] == "XAUUSD"
    assert result.data["timeframe"] == "M5"
    assert result.data["all_symbols"] == ["XAUUSD"]
    assert result.data["all_timeframes"] == ["M5"]
    assert result.data["symbol_source"] == "window_title"
    assert result.data["timeframe_source"] == "window_title"


def test_ocr_remains_fallback_when_window_title_has_no_chart_segment(
    reader: ChartReader,
) -> None:
    result = reader.read_chart(
        make_ocr("EURUSD H1"),
        window_title="Metagold-Server: Demo Account",
    )

    assert result.data["symbol"] == "EURUSD"
    assert result.data["timeframe"] == "H1"
    assert result.data["symbol_source"] == "ocr"
    assert result.data["timeframe_source"] == "ocr"


def test_window_title_chart_labels_take_precedence_over_ocr(
    reader: ChartReader,
) -> None:
    result = reader.read_chart(
        make_ocr("EURUSD H1"),
        window_title="MetaTrader 5 - [XAUUSD.,M5]",
    )

    assert result.data["symbol"] == "XAUUSD"
    assert result.data["timeframe"] == "M5"
    assert result.data["all_symbols"] == ["XAUUSD", "EURUSD"]
    assert result.data["all_timeframes"] == ["M5", "H1"]


def test_window_title_without_final_bracketed_chart_segment_is_ignored(
    reader: ChartReader,
) -> None:
    result = reader.read_chart(
        make_ocr(""),
        window_title="MetaTrader 5 [XAUUSD.,M5] trailing text",
    )

    assert result.data["symbol"] is None
    assert result.data["timeframe"] is None


def test_rejects_non_string_window_title(reader: ChartReader) -> None:
    with pytest.raises(TypeError, match="window_title must be a string"):
        reader.read_chart(
            make_ocr("EURUSD"),
            window_title=123,  # type: ignore[arg-type]
        )


def test_no_symbol(reader: ChartReader) -> None:
    result = reader.read_chart(make_ocr("1.2345", "M15"))
    assert result.data["symbol"] is None
    assert result.data["all_symbols"] == []


def test_no_timeframe(reader: ChartReader) -> None:
    result = reader.read_chart(make_ocr("EURUSD", "1.2345"))
    assert result.data["timeframe"] is None
    assert result.data["all_timeframes"] == []


def test_blacklist(reader: ChartReader) -> None:
    result = reader.read_chart(make_ocr("MT5 THE EURUSD"))
    assert result.data["all_symbols"] == ["EURUSD"]


def test_observation_source(reader: ChartReader) -> None:
    result = reader.read_chart(make_ocr("EURUSD M15"))
    assert result.source == "chart_reader"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("XAUUSD", "XAUUSD"),
        ("BTCUSD", "BTCUSD"),
        ("GER40", "GER40"),
        ("eurusd", "EURUSD"),
        ("(EURUSD)", "EURUSD"),
        ("EURUSDm", "EURUSDM"),
        ("US30", "US30"),
        ("NAS100", "NAS100"),
        ("SPX500", "SPX500"),
    ],
)
def test_symbol_formats(reader: ChartReader, text: str, expected: str) -> None:
    result = reader.read_chart(make_ocr(text))
    assert result.data["symbol"] == expected


def test_market_pair_is_preferred_over_broker_window_labels(
    reader: ChartReader,
) -> None:
    result = reader.read_chart(
        make_ocr("Metagold-Server Demo Account XAUUSD M5")
    )

    assert result.data["symbol"] == "XAUUSD"
    assert result.data["all_symbols"] == ["XAUUSD"]
    assert result.data["timeframe"] == "M5"


def test_broker_window_labels_are_not_reported_as_market_symbols(
    reader: ChartReader,
) -> None:
    result = reader.read_chart(
        make_ocr("Metagold-Server Demo Account Hedge")
    )

    assert result.data["symbol"] is None
    assert result.data["all_symbols"] == []


@pytest.mark.parametrize(
    "timeframe",
    ["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1", "MN"],
)
def test_supported_timeframes(reader: ChartReader, timeframe: str) -> None:
    result = reader.read_chart(make_ocr(timeframe))
    assert result.data["timeframe"] == timeframe


def test_deduplicates_symbols_and_timeframes(reader: ChartReader) -> None:
    result = reader.read_chart(make_ocr("EURUSD M15", "EURUSD", "GBPUSD H1"))
    assert result.data["all_symbols"] == ["EURUSD", "GBPUSD"]
    assert result.data["all_timeframes"] == ["M15", "H1"]


def test_preserves_timestamp_and_confidence(reader: ChartReader) -> None:
    source = make_ocr("EURUSD M15")
    result = reader.read_chart(source)
    assert result.timestamp == source.timestamp
    assert result.confidence == source.confidence


def test_invalid_text_payload_returns_empty_metadata(reader: ChartReader) -> None:
    source = Observation(source="ocr:test", data={"texts": None})
    result = reader.read_chart(source)
    assert result.data == {
        "symbol": None,
        "timeframe": None,
        "all_symbols": [],
        "all_timeframes": [],
        "symbol_source": None,
        "timeframe_source": None,
    }


def test_rejects_non_observation_input(reader: ChartReader) -> None:
    with pytest.raises(TypeError, match="must be an Observation"):
        reader.read_chart("EURUSD M15")  # type: ignore[arg-type]


def test_accepts_single_string_text_payload(reader: ChartReader) -> None:
    source = Observation(
        source="ocr:test",
        data={"texts": "EURUSD M15"},
    )

    result = reader.read_chart(source)

    assert result.data["symbol"] == "EURUSD"
    assert result.data["timeframe"] == "M15"
    assert result.data["all_symbols"] == ["EURUSD"]
    assert result.data["all_timeframes"] == ["M15"]


def test_deduplicates_repeated_timeframe_matches(reader: ChartReader) -> None:
    result = reader.read_chart(make_ocr("EURUSD M15 M15"))

    assert result.data["timeframe"] == "M15"
    assert result.data["all_timeframes"] == ["M15"]
