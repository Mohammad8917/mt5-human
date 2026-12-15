# MT5-Human

A Python visual-assistance foundation for a human-operated MetaTrader 5 terminal.

The application observes the terminal through its visible desktop window. It does not use the MetaTrader 5 Python API or an MQL5 bridge for terminal control, and it does not place, modify, or close trades. All trading decisions and order actions remain under human control.

## Current end-to-end workflow

Running the application from the repository root performs this workflow:

1. Load and validate `config/application.yaml`.
2. Check whether `terminal64.exe` is already running; launch it when it is not.
3. Wait for the configured MT5 window title, maximize and activate the window, and verify foreground focus.
4. Capture the window to a PNG file.
5. Calculate a SHA-256 digest for the captured image.
6. Run Tesseract OCR using the configured language and confidence threshold; retain validated word bounding boxes and the source image dimensions when Tesseract supplies them.
6a. When verified window geometry is available, map OCR rectangles from screenshot pixels to physical desktop pixels. These coordinates are observational metadata only and are never dispatched as mouse input.
7. Extract visible chart symbol and timeframe labels from OCR text.
8. Persist screenshot evidence, OCR and chart observations, and an evidence-backed analysis report in SQLite.
9. Publish application lifecycle and completion events, display recent observations and reports with persistent record IDs, and show stored-record counts. The pipeline, dashboard, and panels share one application-composed set of SQLite repositories.
10. Expose read-only ID-based retrieval for observations, analysis reports, and screenshot evidence through the application and dashboard.

The chart reader currently extracts visible labels only. It does not perform technical analysis or produce trading signals. The report explicitly requires human review and does not generate a trading recommendation.

## Run

Use Python 3.13.17, matching the exact `requires-python = "==3.13.17"` constraint in `pyproject.toml`. On Windows, ensure MetaTrader 5 and Tesseract OCR are installed and that Tesseract is available on `PATH`.

Install the project and development dependencies:

```powershell
uv sync --extra dev
```

Run the automated test suite and quality checks:

```powershell
uv run pytest -v
uv run ruff check src/ tests/
uv run mypy src/
```

Start the live MT5 workflow from the repository root:

```powershell
uv run python -m mt5_human.main
```

The program prints `MT5_SCREENSHOT=...` when the screenshot is saved and `MT5_ANALYSIS=...` after the OCR and persistence workflow completes.

## Configuration

Edit `config/application.yaml`:

- `desktop.terminal_executable`: path to `terminal64.exe`.
- `desktop.window_title`: text used to locate the intended MT5 window. The committed default matches the current Metagold demo terminal title.
- `desktop.screenshot_directory`: destination for captured PNG files.
- `ocr.languages`: Tesseract language expression, currently `fas+eng`.
- `ocr.confidence_threshold`: minimum OCR confidence, from `0.0` to `1.0`.
- `ocr.binarization_threshold`: optional grayscale threshold from `0` to `255`; `null` disables binarization. Keep it disabled unless the target terminal theme and OCR language have been validated with representative screenshots.

The application expects to be started from the repository root so the relative configuration and data paths resolve consistently.

## Current source layout

```text
src/mt5_human/
├── main.py
├── charts/
│   └── chart_reader.py
├── contracts/
│   ├── evidence.py
│   └── observations.py
├── core/
│   ├── application.py
│   ├── configuration.py
│   ├── event_bus.py
│   ├── lifecycle.py
│   ├── observation_pipeline.py
│   └── state_manager.py
├── desktop/
│   ├── desktop_state.py
│   ├── screen_capture.py
│   ├── terminal_launcher.py
│   ├── window_focus.py
│   └── window_manager.py
├── intelligence/reasoning/
│   └── analysis_report.py
├── interaction/permissions/
│   ├── allowed_actions.py
│   └── interaction_guard.py
├── interface/
│   ├── analysis_panel.py
│   ├── dashboard.py
│   └── terminal_panel.py
├── manual_trading/
│   └── trading_policy.py
├── storage/
│   ├── analysis_repository.py
│   ├── database.py
│   ├── observation_repository.py
│   └── screenshot_repository.py
└── vision/
    ├── coordinate_mapper.py
    ├── image_preprocessor.py
    └── text_recognition.py
```

## Current boundaries and remaining work

- The live capture-to-OCR-to-chart-label-to-SQLite-report path is implemented as the current vertical slice. OCR word boxes are mapped to physical screen rectangles only when matching capture geometry is supplied.
- Observation, analysis-report, and screenshot-evidence lists expose persistent IDs; each record type supports strict ID lookup and read-only display.
- The interaction permission policy is deny-first. Authorization decisions are published as audit-only events with `execution_performed=false`; authorization is not execution. Although safe UI action names may appear in the allow-list, a general mouse/keyboard executor is not part of this workflow. Any scoped executor requires a separately reviewed action contract, target validation, fail-closed behavior, and a human-confirmation boundary.
- Chart interpretation is limited to OCR-derived symbol and timeframe labels. The reader can identify a visible M5 label when it is present; this does not mean the application can switch timeframes or control the chart.
- The current capture workflow records the chart as it is visibly presented. It does not yet adapt zoom, candle density, price scale, or historical position before capture.
- Adaptive chart framing (PROD-008) and multi-timeframe navigation/evidence capture (PROD-009) are planned capabilities, not implemented features. Their requirements are tracked in `docs/MT5-Human_Engineering_Debt_Register.md`; the roadmap defines their dependencies and acceptance boundary.

## Planned multi-timeframe workflow — not implemented

The intended default review sequence is:

| Timeframe | Intended role |
|---|---|
| H4 | Primary market structure, broader direction, significant swing highs/lows, and major ranges |
| H1 | Intermediate structure, support/resistance, breakouts, and structure changes |
| M15 | Setup confirmation, price-action detail, liquidity, and reactions around relevant areas |
| M5 | Finer inspection of short-term price behavior; preserve the existing M5 label-recognition path |

These are default review timeframes, not a claim that the current application can navigate among them. Availability must be verified for the active symbol and broker terminal; unsupported timeframes must be reported rather than substituted silently.

When implemented and separately accepted, the workflow must be: select the timeframe → change it through the visible MT5 UI → independently verify symbol/timeframe → prepare the chart view using PROD-008 → revalidate the view → capture a fresh screenshot → bind its hash, timestamp, OCR, observation, and report records. A screenshot from before view preparation is not final evidence.

No timeframe switch, chart adjustment, or screenshot requirement authorizes automated order execution. The human remains in control of trading decisions and order entry.
- Advanced market-structure analysis, signals, backtesting, and automated trading are not implemented. Automated order execution is prohibited by design.
- Automated unit and integration tests verify software behavior, including the capture-to-analysis pipeline with test-controlled dependencies and data. A successful live run on the target Windows machine is still required to validate the installed MT5 terminal, actual window discovery/focus, configured Tesseract languages, display geometry, and screenshot/OCR quality. CI success does not establish that live-terminal acceptance has passed.
