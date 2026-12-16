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

Use Python 3.13 or newer. On Windows, ensure MetaTrader 5 and Tesseract OCR are installed and that Tesseract is available on `PATH`.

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

## Engineering governance status

**Current gate: Stage 0 — BLOCKED.** No Stage 1 work or development batch is authorized until GOV-001, BRANCH-001, GOV-002, and GOV-003 are closed with verifiable evidence and the supervisor explicitly approves the stage exit.

- No unresolved engineering debt, failed test, open decision, contradiction, or unverified evidence may be transferred to a later stage.
- CI success is limited to the checks and exact SHA recorded by the workflow; it does not prove live Windows/MT5 execution or independent acceptance.
- Pull requests remain unmerged unless their integration order, required checks, branch protections, and independent review have been explicitly accepted.
- The authoritative finding statuses and evidence are maintained in [the Engineering Debt Register](docs/MT5-Human_Engineering_Debt_Register.md); the mandatory sequence and exit criteria are maintained in [the Roadmap](docs/ROADMAP.md).
- Stage 0 exit requires all four P0 gates to be CLOSED, document consistency, live GitHub control evidence, and a recorded independent review.

This status is a governance gate, not a claim that all listed controls are already implemented.

---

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
- The interaction permission policy is deny-first. Authorization decisions are published as audit-only events with `execution_performed=false`; authorization is not execution. A general mouse/keyboard executor is intentionally not part of this workflow and must not be added without a separately reviewed action contract, target validation, and human-confirmation boundary.
- Chart interpretation is limited to OCR-derived symbol and timeframe labels.
- Advanced market-structure analysis, signals, backtesting, and automated trading are not implemented. Automated order execution is prohibited by design.
- Unit and integration tests verify software behavior; a successful live run on the target Windows machine is still required to validate the installed MT5 terminal, window title, Tesseract languages, display geometry, and screenshot quality.
