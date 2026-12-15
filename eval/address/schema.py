"""Address evaluation case schema. Cases are JSONL; one object per line.

Ground truth is only trusted when label_status is 'labeled' or 'verified' (human
reviewed) or 'synthetic_fixture' (explicitly synthetic; never reported as real
quality). 'unlabeled' cases are counted as missing ground truth.
"""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1

ADDRESS_TYPES = {"house_number", "alley", "street", "poi", "mega_poi_gate", "landmark", "admin_old", "admin_new",
                 "crm_alias", "coordinate", "out_of_area", "nonexistent", "chain_branch"}
DIFFICULTIES = {"easy", "medium", "hard"}
SOURCE_TYPES = {"synthetic", "cli_audit_input", "operator_labeled", "real_call"}
LABEL_STATUSES = {"unlabeled", "synthetic_fixture", "labeled", "verified", "ai_assisted"}
CONSENT_SCOPES = {"none_synthetic", "internal_eval", "internal_eval_redacted"}
SPLITS = {"development", "holdout"}
OUTCOMES = {"resolve", "clarify", "reject_out_of_area", "not_found", "handoff"}
ROLES = {"pickup", "destination", "stopover"}
TRUSTED_LABELS = {"synthetic_fixture", "labeled", "verified"}
# AI-assisted labels: scored only by `evaluate --exploratory`, never ground truth (see eval/address/exploratory.py).
EXPLORATORY_LABELS = {"ai_assisted"}

_PHONE = re.compile(r"(?<!\d)(?:\+?84|0)\d{9}(?!\d)")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


@dataclass
class AddressCase:
    case_id: str
    utterance: str
    role: str
    address_type: str
    difficulty: str
    source_type: str
    label_status: str
    consent_scope: str
    split: str
    city: str | None = None
    service_area: str | None = None
    transcript: str | None = None          # STT output when the utterance came from audio
    address_phrase: str | None = None      # gold extraction: the address words a correct NLU passes on
    expected_outcome: str | None = None    # resolve | clarify | reject_out_of_area | not_found
    expected: dict[str, Any] = field(default_factory=dict)
    reviewer: str | None = None
    reviewed_at: str | None = None
    notes: str | None = None

    @property
    def has_ground_truth(self) -> bool:
        if self.label_status not in TRUSTED_LABELS or self.expected_outcome not in OUTCOMES:
            return False
        if self.expected_outcome != "resolve":
            return True
        e = self.expected
        return bool(e.get("place_ids") or e.get("coords") or e.get("admin_units"))

    @property
    def has_exploratory_label(self) -> bool:
        if self.label_status not in EXPLORATORY_LABELS or self.expected_outcome not in OUTCOMES:
            return False
        e = self.expected
        return self.expected_outcome != "resolve" or bool(e.get("place_ids") or e.get("coords"))

    @property
    def synthetic(self) -> bool:
        return self.source_type == "synthetic" or self.label_status == "synthetic_fixture"


def validate_case(raw: dict[str, Any]) -> list[str]:
    errors = []
    for key in ("case_id", "utterance", "role", "address_type", "difficulty", "source_type", "label_status", "consent_scope", "split"):
        if not raw.get(key):
            errors.append(f"missing {key}")
    for key, allowed in (("role", ROLES), ("address_type", ADDRESS_TYPES), ("difficulty", DIFFICULTIES),
                         ("source_type", SOURCE_TYPES), ("label_status", LABEL_STATUSES),
                         ("consent_scope", CONSENT_SCOPES), ("split", SPLITS)):
        if raw.get(key) and raw[key] not in allowed:
            errors.append(f"invalid {key}={raw[key]!r}")
    if raw.get("expected_outcome") and raw["expected_outcome"] not in OUTCOMES:
        errors.append(f"invalid expected_outcome={raw['expected_outcome']!r}")
    if raw.get("source_type") == "synthetic" and raw.get("label_status") in {"labeled", "verified"}:
        errors.append("synthetic cases must use label_status synthetic_fixture, not labeled/verified")
    if raw.get("source_type") == "real_call" and raw.get("consent_scope") in {None, "none_synthetic"}:
        errors.append("real_call cases need an internal_eval consent scope")
    if raw.get("label_status") in {"labeled", "verified"} and not (raw.get("reviewer") and raw.get("reviewed_at")):
        errors.append("labeled/verified cases need reviewer and reviewed_at")
    text = " ".join(str(raw.get(k) or "") for k in ("utterance", "transcript", "notes"))
    if _PHONE.search(text) or _EMAIL.search(text):
        errors.append("possible personal data (phone/email) in text fields")
    coords = (raw.get("expected") or {}).get("coords")
    if coords is not None and not (isinstance(coords, dict) and -90 <= float(coords.get("lat", 999)) <= 90 and -180 <= float(coords.get("lng", 999)) <= 180):
        errors.append("invalid expected.coords")
    return errors


def load_cases(path: str | Path) -> tuple[list[AddressCase], list[str]]:
    """Return valid cases and errors; duplicate IDs and invalid rows are rejected, not merged."""
    cases, errors, seen = [], [], set()
    known = set(AddressCase.__dataclass_fields__)
    for number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"line {number}: invalid JSON ({exc.msg})")
            continue
        problems = validate_case(raw)
        if raw.get("case_id") in seen:
            problems.append(f"duplicate case_id {raw['case_id']!r}")
        if problems:
            errors.extend(f"line {number} ({raw.get('case_id')}): {p}" for p in problems)
            continue
        seen.add(raw["case_id"])
        cases.append(AddressCase(**{k: v for k, v in raw.items() if k in known}))
    return cases, errors


def select_tuning_cases(cases: list[AddressCase]) -> list[AddressCase]:
    """Only development cases may inform thresholds/rules. Holdout is report-only."""
    if any(c.split == "holdout" for c in cases):
        raise ValueError("Holdout cases must not be used to tune thresholds; pass development cases only")
    return [c for c in cases if c.split == "development"]
