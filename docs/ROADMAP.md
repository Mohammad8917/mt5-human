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
