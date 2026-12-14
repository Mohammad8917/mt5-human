# Runtime database inventory

Review date: 2026-12-14  
Repository: `Mohammad8917/mt5-human`  
Branch reviewed: `integration/branch-001-pr3-pr4-validation`  
Path: `data/database/mt5.db`  
Git blob ID: `78c04f07c3ed2ea312a206a4193c828044fa7b0a`  
File size: 20,480 bytes; SQLite page size: 4,096 bytes.

## Provenance and classification

The database entered the integration through PR #4 as a tracked binary. Its contents are operational state, not a deterministic test fixture: it contains terminal OCR/chart observations and an analysis report associated with a live screenshot capture. No fixture-generation recipe or fixture ownership metadata was present.

Classification: **runtime evidence and application state**. It can disclose terminal/account-environment labels, chart symbols/timeframes, capture timestamps, screenshot paths, and integrity hashes. It does not belong in the source repository or under `tests/fixtures/`.

## Schema and active record counts

| Table | Schema summary | Active rows |
|---|---|---:|
| `screenshot_evidence` | `id`, `image_path`, `timestamp`, `region`, `integrity_hash` | 0 |
| `observations` | `id`, `source`, `timestamp`, `confidence`, `data` | 2 |
| `analysis_reports` | `id`, `report_json` | 1 |
| `sqlite_sequence` | SQLite AUTOINCREMENT metadata | 3 |

The legacy `analysis_reports` table has no relational `evidence_id` column or foreign key. Its single JSON report embeds two observations and legacy evidence metadata (timestamp/hash); there is no active screenshot-evidence row to satisfy a relational link. The observations include OCR output and chart-reader output identifying XAUUSD/M5. The stored timestamps include naive values.

The database file also contains remnants of a screenshot path in unused SQLite page space; this is not an active row and is not treated as recoverable evidence. The active table counts above were read from the SQLite B-tree page headers.

## Decision

1. Remove `data/database/mt5.db` from the current tracked tree; do not rewrite history or erase its prior commit.
2. Keep the user's local runtime database untouched.
3. Ignore `data/database/` and `data/screenshots/` going forward.
4. Keep deterministic test data only in `tests/fixtures/`, with explicit fixture provenance.
5. Migrate legacy report evidence metadata into a nullable-path screenshot evidence row when the old JSON has no recoverable image path; retain the timestamp/hash and link it through the new foreign key.
6. Do not claim the original screenshot file itself was reviewed or preserved by this repository audit.

The binary was reviewed before untracking. No database contents were deleted from the user's local environment; only the repository's current tracked copy is being removed.
