# PR-06B — Vietmap live evaluation

Run: `address-live-20261016-final` · 16/10/2026 02:57 (UTC+7)

## Gate and safety

Offline gate passed before this run: targeted tests 52 passed; full pytest 681 passed, 0 failed, 0 skipped. `ADDRESS_VERIFICATION_ENABLED` default is `false`. The run used one staging-local evaluation process, a synthetic development dataset, a separate `.tmp` SQLite path, `LLM_MODE=mock`, `RAG_ENABLED=false`, and a hard ceiling of 20 HTTP requests. No production database or other provider was used.

The configured Vietmap endpoints were `/api/autocomplete/v4` and `/api/place/v4`. The key was present in `.env` exactly once and was never printed or written to the report. Vietmap account quota and price were not available from the repository or account environment, so cost cannot be determined here.

## Usage and latency

| Measure | Result |
|---|---:|
| Maximum / actual HTTP requests | 20 / 20 |
| Autocomplete / Place | 11 / 9 |
| HTTP status | 20 × 200 |
| Retry / fallback / timeout | 0 / 0 / 0 |
| Latency p50 / p95 | 70.50 ms / 260.82 ms |

The evaluator stopped before sending request 21. It did not automatically rerun after the cap.

## Cases and results

Ten synthetic development cases ran before the cap stopped the next case. Outcomes: 3 `correct_resolution`, 6 `false_confident_match`, and 1 `retrieval_miss`. All 10 had synthetic ground truth under the evaluator schema; this is not verified real-world ground truth.

Provider retrieval and ranking were measured separately: source recall@1 and ranking top-1 were both 3/9 (0.3333) on evaluable POI cases. The evaluator reported 6/9 false-confident matches and one read-back missing place name. No entrance mismatch was evaluable in this run. The simulated E2E metric was 3/10 and must not be described as actual address accuracy.

## Evidence gaps and manual actions

- No human-verified or consented real-call ground truth was used; do not claim production accuracy.
- Vietmap quota, billing tier and unit price require manual confirmation in the Vietmap account.
- Review the six false-confident matches and the retrieval miss before any ranking/configuration change; do not tune on holdout.
- Keep `ADDRESS_VERIFICATION_ENABLED=false` in production until a separate approval and acceptance decision.

## Decision

**NO-GO for production rollout or further automatic live runs.** The request cap and telemetry gate passed, but the synthetic live sample shows unresolved retrieval/ranking errors, lacks real verified ground truth, and has no confirmed cost/quota evidence. This run is complete; no second live run was started.
