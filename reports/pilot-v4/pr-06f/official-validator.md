# Address ground-truth readiness

Rows: 30 · cases: 30 · valid ground truth: **0** (verified 0, holdout 0) · missing: 30 · rows with errors: 30 · PII warnings: 0

Live evaluation ready: **NO**

- valid cases 0 < 30
- verified (2 reviewers) 0 < 10
- holdout cases 0 < 6
- group poi: 0 < 3
- group house_number: 0 < 3
- group entrance: 0 < 3
- group admin_old: 0 < 2
- group duplicate_name: 0 < 2
- 30 rows with validation errors

Label status: {"ai_draft_needs_map_check": 20, "ai_draft": 10}

Missing fields on rows not ready: {"evidence_ref": 5}

Duplicates: 0 · conflicts: 0 · reviewer conflicts: 0 · split leakage: 0

| Group | development | holdout |
|---|---:|---:|
| admin_old | 0 | 0 |
| duplicate_name | 0 | 0 |
| entrance | 0 | 0 |
| house_number | 0 | 0 |
| landmark | 0 | 0 |
| other | 0 | 0 |
| poi | 0 | 0 |
| street | 0 | 0 |

Expected actions (valid cases): {"CLARIFY": 0, "CONFIRM": 0, "HANDOFF": 0, "NOT_FOUND": 0}

## Row problems

- `cli-house`: invalid expected_action='CONFIRM_PLACE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['repo_audit']
- `cli-alley`: invalid expected_action='CONFIRM_PLACE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['repo_audit']
- `cli-fraction`: invalid expected_action='ASK_MORE_DETAIL'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['repo_audit']
- `cli-typo`: invalid expected_action='CONFIRM_PLACE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['repo_audit']
- `cli-range_house`: invalid expected_action='CONFIRM_PLACE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['repo_audit']
- `cli-regional_word`: invalid expected_action='ASK_MORE_DETAIL'; invalid label_status='ai_draft'; invalid evidence_source ['general_knowledge']; (warning) expected_house_number not present in utterance (fine only if evidence supplies it)
- `cli-industrial`: invalid expected_action='CONFIRM_WITH_ENTRANCE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['repo_audit']
- `cli-airport`: invalid expected_action='CONFIRM_WITH_ENTRANCE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['repo_audit']
- `cli-hospital`: invalid expected_action='CONFIRM_WITH_ENTRANCE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['repo_audit']
- `cli-university`: invalid expected_action='CONFIRM_WITH_ENTRANCE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['repo_audit']
- `cli-apartment`: invalid expected_action='CONFIRM_WITH_ENTRANCE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['repo_audit']
- `cli-park`: invalid expected_action='CONFIRM_WITH_ENTRANCE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['general_knowledge']
- `cli-old_admin`: invalid expected_action='CONFIRM_PLACE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['web']
- `cli-new_admin`: invalid expected_action='CONFIRM_PLACE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['web']
- `cli-old_province`: invalid expected_action='ASK_MORE_DETAIL'; invalid label_status='ai_draft'; invalid evidence_source ['web']
- `cli-historical_alias`: invalid expected_action='CONFIRM_PLACE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['web']; (warning) expected_house_number not present in utterance (fine only if evidence supplies it)
- `cli-generic_chain`: invalid expected_action='ASK_DISAMBIGUATION'; invalid label_status='ai_draft'; invalid evidence_source ['repo_audit']
- `cli-coffee_chain`: invalid expected_action='ASK_DISAMBIGUATION'; invalid label_status='ai_draft'; invalid evidence_source ['repo_audit']
- `cli-ambiguous_city`: invalid expected_action='ASK_DISAMBIGUATION'; invalid label_status='ai_draft'; invalid evidence_source ['web']
- `cli-duplicate_ward`: invalid expected_action='ASK_MORE_DETAIL'; invalid label_status='ai_draft'; invalid evidence_source ['general_knowledge']
- `cli-hospital_branch`: invalid expected_action='CONFIRM_PLACE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['web']; (warning) expected_house_number not present in utterance (fine only if evidence supplies it)
- `cli-number_name`: invalid expected_action='CONFIRM_PLACE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['general_knowledge']
- `cli-bus_station`: invalid expected_action='CONFIRM_PLACE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['web']; (warning) expected_house_number not present in utterance (fine only if evidence supplies it)
- `cli-mall`: invalid expected_action='CONFIRM_PLACE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['repo_audit']; (warning) expected_house_number not present in utterance (fine only if evidence supplies it)
- `cli-building_floor`: invalid expected_action='CONFIRM_PLACE'; invalid label_status='ai_draft'; invalid evidence_source ['web']; (warning) expected_entrance set but address_group is not 'entrance'
- `cli-lake`: invalid expected_action='ASK_MORE_DETAIL'; invalid label_status='ai_draft'; invalid evidence_source ['web']
- `cli-relative`: invalid expected_action='CONFIRM_WITH_ENTRANCE'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['repo_audit']; (warning) expected_entrance set but address_group is not 'entrance'
- `cli-intersection`: invalid expected_action='ASK_MORE_DETAIL'; invalid label_status='ai_draft_needs_map_check'; invalid evidence_source ['repo_audit']
- `cli-fake`: invalid expected_action='NOT_FOUND_ASK_AGAIN'; invalid label_status='ai_draft'; invalid evidence_source ['repo_audit']
- `cli-conflict`: invalid expected_action='CLARIFY_CONFLICT'; invalid label_status='ai_draft'; invalid evidence_source ['general_knowledge']
