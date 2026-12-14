# MT5 Human — Roadmap and Stage Gates

## Current engineering baseline

The repository contains an implemented Python visual-observation workflow and associated automated tests. The current implementation is not accepted as a fully verified product baseline. CI success does not establish live Windows/MT5 operation, independent review, or closure of engineering debt.

## Non-negotiable product and safety constraints

- The application observes and interprets the desktop visually.
- MT5 interaction in the base product is through screen, mouse, and keyboard; the MT5 Python API and MQL5 bridge are not control interfaces.
- A human remains responsible for trading decisions and manual order entry.
- Automated order placement, modification, and closure are prohibited. `automated_order_execution=false` and `human_confirmation_required=true` must remain validated.
- Chart interaction uses MT5's own UI tools; no custom chart-rendering layer is introduced.
- Permission checks are deny-first and must be validated before any UI action is enabled.

## Mandatory stage sequence

### Stage 0 — Governance and baseline control (CURRENT: BLOCKED)

Stage 0 is the only authorized stage until every P0 gate below is closed with direct evidence and the supervisor explicitly approves exit.

1. **GOV-001 — Branch protection:** configure and verify actual GitHub branch protection or rulesets for protected target branches, including required CI, independent review, restrictions on bypass, and read-back evidence.
2. **BRANCH-001 — PR ancestry and integration order:** document the exact base/head SHAs, merge base, commit divergence, overlapping files, conflict/dependency analysis, and an approved integration order for PR #3 and PR #4.
3. **GOV-002 — No debt transfer:** align this roadmap, the Engineering Debt Register, and the project status record. Every stage gate must list open findings, evidence, dependencies, and an explicit pass/fail decision. No unresolved debt, failed test, open decision, contradiction, or unverified evidence may be carried into a later stage.
4. **GOV-003 — Independent review:** appoint a qualified reviewer who did not author the change under review and record the review evidence and decision.

**Stage 0 exit criteria:** all four P0 findings are CLOSED in the Engineering Debt Register; GitHub settings are verified live; PR ancestry and integration order are approved; all project-status documents agree; independent review is recorded; and the supervisor gives explicit approval. A document statement alone is not proof of a GitHub setting or independent review.

**Stop rule:** if any P0 is OPEN, IN_PROGRESS, BLOCKED, or lacks verifiable evidence, Stage 0 remains BLOCKED. Stage 1 and all development batches are prohibited. Work permitted during Stage 0 is limited to governance evidence, document consistency, and controls required to close Stage 0. Do not start PIPE/TIME/code remediation batches before Stage 0 exit.

### Stage 1 — Technical debt remediation (NOT AUTHORIZED)

Stage 1 may begin only after formal Stage 0 exit approval. It will address prioritized technical findings, including pipeline transaction contracts, evidence linkage, UTC timestamp policy, source-header standards, and architecture responsibility boundaries. Each finding requires its own acceptance criteria, positive/negative/boundary/regression tests, same-SHA CI evidence, and independent review.

### Later stages

Further feature and integration stages will be defined only after Stage 1 has been accepted. No later-stage work is authorized by this roadmap revision.

## No-debt-transfer law

1. Every finding has exactly one current status: `OPEN`, `IN_PROGRESS`, `BLOCKED`, or `CLOSED`; historical status changes must be labelled as history.
2. No unresolved finding or failed test may be silently deferred, renamed, split, merged, or transferred to a later stage.
3. A gate cannot pass while a required finding is open, blocked, unsupported by evidence, or awaiting independent review.
4. Each acceptance record must identify the exact source SHA, environment, test/CI run, raw evidence, reviewer, and decision.
5. CI success proves only the automated checks that actually ran on the recorded SHA. It does not prove live Windows/MT5 behavior.
6. Changes to a protected baseline, branch settings, or pull-request integration require explicit authorization and an auditable record.

## Product workflow and implementation sequence

The current application workflow and source layout are described in the repository README. Future work must follow approved stage gates, not infer completion from file presence.

Each roadmap item requires a design, implementation, tests, evidence, and review appropriate to its risk. No item is accepted solely because its code or documentation exists.
