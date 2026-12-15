# PR-08B — Conflict resolution status

## Preflight

- Sandbox: `/tmp/parrotgo08a-sandbox.CqgiHF/repo` exists.
- Backup: `/tmp/parrotgo08a-backup.l9BeDD` exists and was copied to
  `~/parrotgo-backups/pr08b-20261016`.
- Main: `37dc65a513853adccf9f157de8fcfebfa4ab5b5b`.
- Feature integration prerequisite: PR-07E patch was committed only in sandbox
  at `a789023`; repo gốc remains at `c83a540` with its uncommitted changes.
- No production data, provider or remote write was used.

## Resolution result

The six conflicts remain unresolved because each requires semantic combination,
not a mechanical ours/theirs choice:

1. `.gitattributes`: retain both feature CSV whitespace exceptions and main
   AddressBridge LF/checksum rules.
2. `src/core/nodes/persistence.py`: combine unverified-address handoff blocking
   with main persisted outcome metadata and post-commit return behavior.
3. `src/db/sqlite_manager.py`: combine operator handoff metrics with booking
   outcome allocation, idempotent replay and request-generation fencing.
4. `src/services/driver_address.py`: combine provider evidence/house-number guard
   with main place-reference and nationwide address behavior.
5. `src/services/map_resolver.py`: combine safety search queries, child-entity
   rejection and provenance with main city fallback and catalog handling.
6. `src/services/vietmap_v4.py`: combine verification verdict/gate safety with
   main candidate filtering and Place Detail behavior.

The unresolved state is intentional. No merge commit was created.
