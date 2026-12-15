# PR-06I — Provider error scoring safety

## Root cause

The evaluator previously scored from the resolver's business-facing slot/tool status. A provider HTTP 401 was converted by the adapter into `API_ERROR`; without transport-aware scoring, the same case could be interpreted as `correct_clarification`, `correct_rejection`, or another business outcome. That is invalid: no address decision was evaluated.

## Correction

`eval/address/evaluate.py` now inspects per-case provider transport events before business scoring:

- 401/403 → `PROVIDER_AUTH_ERROR`
- 429 → `PROVIDER_RATE_LIMIT`
- timeout evidence → `PROVIDER_TIMEOUT`
- 5xx → `PROVIDER_SERVER_ERROR`
- connection/network/transport evidence → `NETWORK_ERROR`

Provider failures retain request count, latency and redacted HTTP metadata, but are excluded from address accuracy/ranking denominators. They are counted separately in `infrastructure_failures` and `infrastructure_failure_rate`. `NOT_EVALUATED` remains reserved for cases not completed.

Verified and exploratory modes remain separate; exploratory disclaimer and label rules are unchanged.

## Tests

- Targeted evaluator/auth/safety/exploratory suite: **79 passed**.
- Full offline pytest: **782 passed, 0 failed, 0 skipped**.
- `git diff --check`: passed.
- No live request, key change, `.env` change, approval-ledger edit, commit, push or deploy.

## Remaining risk

Classification depends on transport telemetry being attached to the case. A provider adapter that suppresses status/exception evidence without an event remains unevaluable and must not be treated as a valid business result. Authentication smoke test remains blocked until the key/provider issue is fixed and separately approved.

## Decision

**NO-GO** for authentication smoke test and live evaluation. Do not retry the 401 run.
