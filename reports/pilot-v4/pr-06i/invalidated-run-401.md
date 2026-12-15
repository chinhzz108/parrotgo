# Invalidated run — `exploratory-live-01-development`

The historical artifact is preserved unchanged at `.tmp/exploratory-live-01-development/metrics.json` and in the PR-06H reports. Its transport evidence is:

- 4 Autocomplete requests
- 4 × HTTP 401
- 0 Place Detail requests
- 0 retry/fallback
- no valid provider address response

The prior outcome summary (`correct_clarification`, `retrieval_miss`, `correct_rejection`) is **invalid for address-quality interpretation** because the provider authentication failure prevented an address decision. The corrected interpretation is:

- infrastructure category: `PROVIDER_AUTH_ERROR`
- address accuracy: **not evaluated**
- ranking/retrieval accuracy: **not evaluated**
- request/latency telemetry: retained as historical evidence

No historical file or approval ledger entry was modified. This report supersedes only the interpretation of business metrics; it does not rewrite the original run.
