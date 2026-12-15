# PR-08B — Remaining risks

- Booking transaction semantics may lose either feature fencing/handoff metrics
  or main outcome persistence if resolved one-sidedly.
- Address fallback may drop house/alley evidence or turn a child POI into its
  parent unless query provenance and verification verdicts are retained.
- Vietmap candidate/detail behavior must preserve provider-error classification
  and must not invent coordinates, gate IDs or verification.
- Main includes `parrotgo_data_user/` CSV artifacts with potentially sensitive
  call/booking/transcript data. Provenance and redaction are still unapproved.
- Main CI allows the robustness smoke step to continue after failure; this needs
  release-policy review.

## Required next action

A reviewer must approve the semantic merge policy for the six files, after which a
fresh sandbox should resolve each file, add regression coverage, run the complete
matrix and record a new final tree SHA.
