# Runtime database inventory — historical snapshot

Historical review date: 2026-12-14  
Repository: `Mohammad8917/mt5-human`  
Branch reviewed: `integration/branch-001-pr3-pr4-validation`  
Path: `data/database/mt5.db`  
Git blob ID: `78c04f07c3ed2ea312a206a4193c828044fa7b0a`  
File size: 20,480 bytes; SQLite page size: 4,096 bytes.

## Scope boundary and later tree check

The database findings below are a historical inventory of the integration branch and blob identified above. They must not be read as a claim about every later branch or the current local machine.

A separate tracked-tree check at `fix/consistent-local-time-display-20261215`, SHA `54b7bba3498a4f2aa06c4cd9881ed325bae91a6b`, found:

- `data/database/mt5.db` is absent from that commit's tracked tree.
- `data/screenshots/` contains only `.gitkeep`; no screenshot file is tracked there.
- `.gitignore` excludes `/data/database/` and `/data/screenshots/`.

This later tree check does not inspect, delete, or make any claim about the user's local runtime database or screenshots. It also does not rewrite the historical database findings below.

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

1. The historical integration-tree decision was to remove `data/database/mt5.db` from the tracked tree without rewriting history or erasing its prior commit.
2. Keep the user's local runtime database untouched.
3. Ignore `data/database/` and `data/screenshots/` going forward.
4. Keep deterministic test data only in `tests/fixtures/`, with explicit fixture provenance.
5. Migrate legacy report evidence metadata into a nullable-path screenshot evidence row when the old JSON has no recoverable image path; retain the timestamp/hash and link it through the new foreign key.
6. Do not claim the original screenshot file itself was reviewed or preserved by this repository audit.

The binary was reviewed before untracking. No database contents were deleted from the user's local environment. The later tree check above independently confirms that the database file is absent from the reviewed 2026-12-15 commit; it does not establish the state of any local copy.
