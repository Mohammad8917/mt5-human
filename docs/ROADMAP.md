# MT5 Human — Roadmap

## Current baseline

This commit establishes the repository layout and Python package metadata only.
The modules are structural boundaries, not completed features. The test files
are placeholders and do not represent test coverage.

## Non-negotiable operating constraints

- The application observes and interprets the desktop visually.
- A human remains responsible for trading decisions and manual order entry.
- Automated order placement or modification is out of scope.
- The base architecture does not use the MetaTrader 5 Python API or an MQL5
  bridge to control the terminal.
- Permission checks must be designed and tested before enabling any UI action.

## Implementation sequence

1. Define observation and evidence contracts.
2. Implement read-only desktop/window discovery and screenshot capture.
3. Add visual text recognition and chart interpretation with evidence provenance.
4. Define explicit interaction allow-lists and fail-closed permission guards.
5. Add safety, integration, and regression tests before enabling approved UI actions.
6. Add application orchestration, configuration validation, packaging checks, and CI.

Each step requires its own design, implementation, tests, and review. No roadmap
item should be treated as implemented merely because its file exists.
