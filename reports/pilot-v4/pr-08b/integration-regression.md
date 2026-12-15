# PR-08B — Integration regression

## Status: BLOCKED

There is no valid merged tree yet. The sandbox is conflict-marked in six files,
so tests on it would not represent an integration result.

Not run: conflict-focused tests, booking/idempotency, address/evaluator,
SQLite, voice/dashboard, full offline pytest, Node tests and final diff check.

The last valid feature-only baseline remains `857 passed`; it must not be used as
the result of this attempted integration.

No assertions were weakened, no tests skipped, and no production database or
provider was touched.
