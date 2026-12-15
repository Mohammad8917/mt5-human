# MT5-Human — Roadmap

## Current baseline

- Repository: `Mohammad8917/mt5-human`
- Reviewed branch: `fix/consistent-local-time-display-20261215`
- Reviewed source SHA: `54b7bba3498a4f2aa06c4cd9881ed325bae91a6b`
- Baseline date: 2026-12-15

This baseline is no longer an empty package scaffold. The source tree contains an implemented visual-observation application, a SQLite persistence layer, a read-only dashboard, interaction permission contracts, and automated unit/integration tests. The inventory below describes code present at this SHA; it does not claim that every capability has passed live acceptance on a physical Windows/MT5 installation.

## Implemented software capabilities

1. Configuration loading and validation for the application.
2. MT5 terminal process discovery/launch, window discovery, activation, foreground checks, and capture-boundary validation.
3. PNG screenshot capture and SHA-256 evidence hashing.
4. Tesseract-backed OCR with configurable language/confidence settings and validated word-box handling.
5. Optional mapping of OCR rectangles to physical desktop coordinates when verified window geometry is supplied.
6. OCR-derived extraction of visible chart symbol and timeframe labels. This is label recognition only, not market-structure interpretation.
7. SQLite persistence for screenshot evidence, observations, and analysis reports, with a shared application-composed repository set.
8. Lifecycle/event publication and a read-only dashboard with recent-record display and ID-based retrieval.
9. Deny-first interaction authorization contracts. Authorization is audit-only; a general mouse/keyboard action executor is not part of the current workflow.
10. A manual-only trading policy that prohibits automated order execution.

## Verification status at the reviewed baseline

- The repository contains 18 test modules under `tests/`; the tree proves their presence, not the completeness of their coverage.
- GitHub Actions reported four successful checks for this SHA in run `49597986642`: Windows, Ubuntu, UTC, and America/Los_Angeles. These are CI results, not proof of a successful live MT5 session.
- Tests exist for chart-label extraction and the observation pipeline, including failure/rollback scenarios. Their existence does not establish OCR accuracy across brokers, terminal themes, languages, or display configurations.
- Live acceptance on the target Windows machine with the actual installed MT5 terminal and Tesseract environment remains **NOT PROVEN** by this CI run.
- Advanced market-structure analysis, support/resistance, trendlines, liquidity events, BOS/CHoCH, order blocks, backtesting, trading signals, and automated trading are not implemented in this baseline.

## Remaining work and sequence

### Gate 1 — Live Windows/MT5 acceptance

1. Run the exact reviewed commit on the target Windows machine.
2. Record the source SHA, Windows build, Python version, MT5 terminal version/build, terminal executable/window identity, Tesseract version/languages, display geometry, and configuration.
3. Preserve the raw run output, screenshot, screenshot SHA-256, OCR output, extracted labels, and SQLite record identifiers.
4. Verify success and failure cases: terminal absent, terminal/window unavailable, focus lost, window replaced, capture failure, OCR failure/empty result, and persistence failure.
5. Keep this gate BLOCKED until evidence from the real target environment is reviewed. CI cannot close it.

### Gate 2 — OCR and chart-label reliability

1. Evaluate representative screenshots across the supported broker symbols, timeframe labels, terminal themes, scaling settings, and OCR languages.
2. Measure false-positive, false-negative, and ambiguous extraction outcomes separately for symbol and timeframe.
3. Preserve source-image/OCR provenance for every reported label.
4. Do not describe the chart reader as a technical-analysis or market-structure engine.

### Planned capability — Adaptive chart framing and multi-timeframe evidence (PROD-008 / PROD-009)

**Status: OPEN — stage A typed intent contract and offline verification are complete for the reviewed source snapshot `e6753d88802641ecad381b016cec5cb51db00118` on `feature/typed-ui-intent-contract-20261215`. The user's Windows-local full suite reports 570 passed; Ruff passed for `src/mt5_human/interaction/ui_intent.py` and `tests/test_ui_intent.py`; Mypy passed for 44 source files. GitHub CI has not run for this SHA, and live Gate 1/Gate 2 acceptance is not proven. No executor exists; stage C remains prohibited.** This capability is not part of the current vertical slice described above.

The intended default review sequence is H4 → H1 → M15 → M5:
- **H4:** primary structure, broader direction, significant swing highs/lows, and major ranges.
- **H1:** intermediate structure, support/resistance, breakouts, and structure changes.
- **M15:** setup confirmation, price-action detail, liquidity, and reactions around relevant areas.
- **M5:** finer inspection of short-term price behavior. Preserve the existing M5 visible-label recognition; do not treat it as proof of timeframe navigation.

The four timeframes are defaults, not a closed list. The active symbol and terminal must be checked for actual timeframe availability. User-selected settings must not be silently overwritten.

The future workflow must be ordered and evidence-bound:

1. Select the timeframe for a stated analysis purpose and record why it is needed.
2. Change timeframe only through the visible MT5 UI under a separately reviewed, narrowly scoped interaction contract.
3. Independently re-observe and verify the actual symbol and timeframe; fail closed if either is ambiguous or differs from expectation.
4. Prepare the chart view under PROD-008 only when necessary: horizontal zoom/candle density, vertical price scale, and historical position. Do not make arbitrary or repeated adjustments.
5. Revalidate chart readability, symbol/timeframe, relevant price/time region, and preservation of user-drawn objects.
6. Capture a fresh final screenshot only after successful validation; hash it and bind it to timestamp, OCR, observation, and analysis-report records.
7. Reject stale, incomplete, mismatched, ambiguous, or hash-invalid evidence. Never attribute a screenshot or analysis to a timeframe that was not independently verified.

**Dependencies and constraints**
- PROD-009 depends on PROD-008, the existing window discovery/focus and screen-capture path, OCR/ChartReader, and the screenshot/observation/report persistence contracts.
- The current interaction policy is authorization-only/audit-only. An allow-listed action is not executed. A general mouse/keyboard executor is not present and must not be assumed; any required UI execution needs a reviewed action contract, target validation, fail-closed handling, and human-confirmation boundary.
- MT5 Python API, MQL5 bridge, or direct internal chart-state manipulation must not be used to claim or perform the required visual UI change.
- Manual user interaction must be detected; the application must not compete with the user or overwrite their explicit choices.
- User chart objects and annotations must be preserved.
- Automated trading remains prohibited; `automated_order_execution=false` and `human_confirmation_required=true` remain unchanged.

**Implementation sequence and stop conditions**

A. **Contract and offline verification:** define a narrowly typed UI intent, destination identity checks, preconditions, observable postconditions, cancellation, fail-closed behavior, and audit events. Add deterministic tests for positive, negative, boundary, and failure cases. Do not send real desktop input in this stage.

**Current implementation snapshot (2026-12-15):** `src/mt5_human/interaction/ui_intent.py` and `tests/test_ui_intent.py` have been added on `feature/typed-ui-intent-contract-20261215` (implementation commits `b895debded2c8414c72610a010d2d3a7db6f1151` and `057f03b37632d7928d78d1cb87213b6c9b7a06b3`). The contract currently models only `switch_timeframe`, `zoom_in`, and `zoom_out`; it adds no executor, no desktop input, and no dependency. `COMPLETED` audit records now require a structured evidence reference (intent ID/action, target, expected/observed chart labels, screenshot reference, SHA-256 syntax, and timezone-aware capture time). The reference validates metadata only: it does not read or hash image bytes and does not prove live process identity; a future verifier must establish those facts independently. Local offline verification was reported by the user for exact Windows checkout `e6753d88802641ecad381b016cec5cb51db00118`: `uv run pytest -q -rs` — **570 passed in 2.59s**; `uv run ruff check src/mt5_human/interaction/ui_intent.py tests/test_ui_intent.py` — **All checks passed**; `uv run mypy src/mt5_human` — **Success: no issues found in 44 source files**. `git branch --show-current` returned `feature/typed-ui-intent-contract-20261215`; `git rev-parse HEAD` matched the SHA; `git status --short` was empty. These are user-provided local results, not an independently reproduced run. GitHub Actions has zero workflow runs and the commit has zero status checks; the current `ci.yml` push filter names only `main` and `integration/branch-001-pr3-pr4-validation`, so a push to this feature branch does not trigger CI. No PR or manual workflow dispatch was performed. Live Gate 1/Gate 2 acceptance remains pending; this does not authorize stage C.

B. **Environment gates:** complete Gate 1 (live Windows/MT5 acceptance) and Gate 2 (OCR/chart-label reliability) on the exact source SHA intended for testing. If either gate is blocked or evidence is incomplete, do not enable chart-control execution.

C. **Bounded live interaction:** only after design review and required gates pass, validate one narrowly scoped visual action at a time against the exact MT5 HWND/PID/executable identity and foreground state. Re-observe the actual result; no blind retries or arbitrary coordinate execution.

D. **Multi-timeframe and adaptive framing:** verify H4, H1, M15, and preserved M5 transitions one by one; then test PROD-008 framing changes. Each accepted view must have a fresh screenshot, SHA-256, OCR, timestamp, and linked SQLite observation/report identifiers, followed by independent review.

Authorization is not execution. The current `Application.authorize_interaction` publishes `execution_performed=false`; this audit-only behavior must not be reinterpreted as a successful UI action. The existing allow-list does not constitute an executor. The detailed implementation-readiness audit and required executor contract are recorded under PROD-009 in the Engineering Debt Register.

**Exit evidence**
- Unit/integration tests for supported/unsupported timeframes, failed or ambiguous UI transitions, manual user changes, stale screenshots, OCR mismatch, capture/hash failures, restoration, and prevention of unnecessary switching/capture.
- Real Windows/MT5 acceptance on one exact source SHA, recording terminal build, symbol, actual timeframe transition sequence, before/after screenshots, hashes, OCR output, timestamps, SQLite identifiers, and raw run output.
- Independent review of the evidence. CI or the existence of tests alone cannot close PROD-008 or PROD-009.

The detailed requirements and acceptance criteria remain in the Engineering Debt Register. Do not mark either finding closed until its own evidence is reviewed.

### Gate 3 — Data and application reliability

1. Verify runtime database and screenshot paths remain outside the tracked source tree.
2. Retain deterministic fixtures only when their generation method and provenance are documented.
3. Continue testing transaction boundaries, rollback, ID-based retrieval, and timestamp storage/display contracts.
4. Reconcile every open Engineering Debt Register finding with the exact source SHA, test result, CI run, and independent evidence before changing its status.

### Gate 4 — Governance and independent review

1. Verify branch protection and rulesets from live GitHub settings; documentation alone is not proof.
2. Define and enforce stage exit criteria so unresolved findings are not silently carried forward.
3. Require independent review for findings whose closure criteria demand it.
4. Do not merge any pull request or change `main` without the user's separate final approval.

## Operating constraints

- The application observes and interprets the desktop visually; it does not use the MetaTrader 5 Python API or an MQL5 bridge for terminal control.
- A human remains responsible for trading decisions and manual order entry.
- Automated order placement, modification, cancellation, and closure are prohibited.
- Permission checks remain deny-first. An authorization decision is not execution.
- No roadmap item is considered complete merely because a file or test exists. Completion requires the evidence and acceptance criteria for that item.
- Any change to the approved architecture, public contracts, data model, or repository layout requires a documented change-impact review and explicit approval before implementation.
