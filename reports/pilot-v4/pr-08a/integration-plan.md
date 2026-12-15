# PR-08A — Integration plan

## Safe sequence

1. Keep the original feature worktree untouched and retain the external backup.
2. Start a fresh integration worktree from `c83a540` plus the PR-07E patch.
3. Resolve `.gitattributes` by retaining both narrowly scoped rule sets.
4. Resolve persistence/SQLite together; prove booking-after-commit, idempotent
   replay, request generation fencing, operator handoff metrics and unverified
   address blocking.
5. Resolve driver address/map resolver/Vietmap together; retain raw input,
   house/alley evidence, child-entity distinction, gate uncertainty, provider
   error separation and main city fallback without fabricated coordinates.
6. Inspect `.env.example`, resources and `parrotgo_data_user/` for default,
   secret and PII changes. Do not migrate production data.
7. Run conflict-focused tests, full offline pytest, Node tests and diff/secret
   checks only after the tree is clean.
8. Create an integration commit only after review; do not push it automatically.

## Rollback

Discard only the temporary integration worktree/commit. The feature branch and
its uncommitted work remain unchanged; restore from the recorded external patch
and untracked archive if needed.

## Decision

NO-GO for integration commit, push and Pull Request until the six conflicts are
manually resolved and the complete regression matrix passes.
