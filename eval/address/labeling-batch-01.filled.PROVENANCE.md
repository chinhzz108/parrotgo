# Provenance — `labeling-batch-01.filled.csv`

| Field | Value |
|---|---|
| status | **REVIEW_REQUIRED** |
| file | `eval/address/labeling-batch-01.filled.csv` |
| sha256 | `12f6964e4057a654b6b95d5a15ef10e4015d5b9bccb9dc608bd4c66e520ea861` |
| rows | 30 (batch-01 selection, `eval/address/batches/batch-01.json`) |
| utterances | written by the project's testers (CLI audit, 11/10/2026); `source_type=cli_audit_input`, `consent_scope=none_synthetic`; not customer calls |
| label source | AI-assisted draft (reviewer column: "Claude (AI – bản nháp, cần người duyệt)"), skimmed by the project owner |
| label_status in file | `ai_draft` (10), `ai_draft_needs_map_check` (20); unchanged |
| independent human review | **none** |
| allowed use | exploratory evaluation only (`eval/address/exploratory_review.py`, `evaluate --exploratory`) and the tests that pin that behaviour |
| not allowed | ground truth, verified accuracy, real-world accuracy claims, tuning on holdout |
| evidence sources | public web pages, Wikipedia, repo audit transcripts (system output); see `evidence_ref`. No credentials, phone numbers, e-mails or ID numbers (scanned 16/10/2026) |
| committed | 16/10/2026, PR-07C, commit 7 of the V4.1 pilot packaging |

## Promotion rule

The file must not be edited to change labels or status. A label becomes ground truth only when it is
re-entered through `eval/address/labeling-template.csv` and passes `eval/address/ground_truth.py`:
`labeled` needs one independent human reviewer and an independent `evidence_ref`; `verified` needs two
agreeing human reviewers (see `reports/pilot-v4/pr-06e/labeling-guide.md`). The reviewer who promotes
labels records their reviewer code and date in the new file, not here.

Proposed long-term location: `eval/address/labels/ai_assisted/batch-01.csv` with a machine-readable
`batch-01.provenance.json` (`source`, `reviewer_type`, `review_status`, `sha256`, `created_at`,
`promoted_by`, `promoted_at`). Moving it changes test paths and is left to a separate PR.
