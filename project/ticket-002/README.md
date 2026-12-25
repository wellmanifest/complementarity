# Ticket 002: Add S1 contextual relation schema, validator, and replay tests (comp-std-01)

- **ID**: ticket-002
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-25

## Goal and scope

Scope task `wellmanifest/complementarity/comp-std-01`. Add S1 contextual relation
contract (`schemas/complementarity-relation.schema.json`), fail-closed validator
and deterministic internal replay engine (`standard/complementarity_check.py`),
synthetic example (`examples/valid-relation.json`), and unit tests
(`tests/test_complementarity.py`). Keeps `semcod/complementarity` source mapping
honestly `status: "unknown", revision: null` until confirmed locally.

## Acceptance criteria

- [x] AC-01: Contextual relation binds `source`/`target` `scope://` endpoints, `urgGapId`/`urgRevision`, and `environmentDigest` with `executionAuthorized: false`.
- [x] AC-02: `proven` requires replayable independent pinned trial evidence (`verifiedBy != producer`); unproven relations stay `unknown` without hallucinated `relationType`.
- [x] AC-03: `sourceMapping` enforces `resolved` (40-hex revision) vs `unknown` (`revision: null`).
- [x] AC-04: Internal replay deduplicates identical records and fails closed (`COMP-006`) on conflicting records for the same `(relationId, task)`.
- [x] AC-05: `unittest` and `./project/governance-check.sh --actor agent` pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 72/100 |
| Complexity | L |
| Estimated effort | 80 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
