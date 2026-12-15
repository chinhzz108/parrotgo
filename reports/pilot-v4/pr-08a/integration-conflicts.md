# PR-08A — Integration conflicts

## Sandbox

- Base integration: `feature/parrotgo-v4-pilot` at `c83a540`.
- PR-07E evaluator/flaky-test patch was committed only in sandbox as an
  integration prerequisite.
- Target: `origin/main` at `37dc65a`.
- Main was verified against `git ls-remote`; no newer commit was found.
- Repo gốc was not checked out or modified.

## Result

Merge simulation stopped with six conflicts. No conflict was resolved by taking
all ours/theirs, and no merge commit was created.

1. `.gitattributes` — combine feature CSV whitespace exceptions with main
   AddressBridge resource LF/checksum rules.
2. `src/core/nodes/persistence.py` — combine feature unverified-address handoff
   defense with main persisted outcome metadata; return only after commit.
3. `src/db/sqlite_manager.py` — preserve feature handoff metrics and main
   booking outcome/idempotent replay inside the same transaction.
4. `src/services/driver_address.py` — preserve feature provider evidence and
   house-number safety while adding main place-reference handling.
5. `src/services/map_resolver.py` — reconcile feature verification search,
   child-entity rejection and request/query provenance with main nationwide
   city/address fallback.
6. `src/services/vietmap_v4.py` — reconcile feature address verification verdict
   and gate safety with main candidate/place filtering and detail lookup.

The `.gitattributes` merge also emitted `origin/main is not a valid attribute
name` because the main-side file is syntactically conflict-marked until resolved.

## Safety decision

These are semantic conflicts, not formatting-only conflicts. Resolving them by
one-sided checkout could remove booking commit fencing, raw-address evidence,
POI/child-entity checks, request provenance or provider-error behavior. The
sandbox is intentionally left uncommitted and conflict-marked for a dedicated
manual integration pass.
