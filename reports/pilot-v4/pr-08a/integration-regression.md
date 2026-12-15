# PR-08A — Integration regression

## Status

BLOCKED before regression execution. The sandbox merge has six unresolved
conflicts in booking/SQLite/address/Vietmap code, so there is no valid integrated
tree on which to claim test results.

## Checks completed

- Feature HEAD, branch, status, stash and remote refs checked.
- Full working-tree changes backed up outside the repo before sandbox creation.
- PR-07E source/test changes were included in the sandbox; they were not skipped.
- Merge simulation reached the expected six conflicts.
- No Phoenix, Vietmap or other provider call was made.
- No production DB was opened or migrated.

## Checks not run

Booking/idempotency, address/evaluator, SQLite, voice/dashboard, full pytest,
Node tests and final `git diff --check` were not run on the unresolved merge
tree. Running them would not be evidence for a valid integration.

Feature-only baseline remains the previously verified `857 passed`; it is not an
integration result.

## Data review

Main adds `parrotgo_data_user/` CSV artifacts with call/booking/transcript-shaped
schemas. No rows were copied into this report and no real-data migration was
performed. Provenance, redaction and rollback must be reviewed before any PR.
