"""Human ground-truth labels for address evaluation: CSV template, importer, validator, readiness report.

    python -m eval.address.ground_truth template --from eval/address/cases.cli-audit-unlabeled.jsonl --out eval/address/labeling-template.csv
    python -m eval.address.ground_truth template --from eval/address/cases.cli-audit-unlabeled.jsonl \
        --select eval/address/batches/batch-01.json --out eval/address/labeling-batch-01.csv
    python -m eval.address.ground_truth report --csv /outside/repo/batch-01.csv --markdown /outside/repo/readiness.md
    python -m eval.address.ground_truth import --csv /outside/repo/batch-01.csv --out /outside/repo/labels.jsonl --eval-cases /outside/repo/cases.jsonl

Labeling policy (reports/pilot-v4/pr-06e/labeling-guide.md):
- labeled: one reviewer, an evidence source independent of the system under test, and where it was checked
  (evidence_ref). The provider (Vietmap) answer alone never makes a label.
- verified: at least two different reviewers labeled the same case_id independently and agree. A row that
  claims verified without that is an error. Disagreeing reviewers make the case disputed (not ground truth).
Nothing here creates labels: rows the reviewer did not fill stay unlabeled and are reported as missing.
"""

import argparse
import csv
import json
import math
import re
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
GT_SCHEMA_VERSION = 2

ACTIONS = {"CONFIRM", "CLARIFY", "NOT_FOUND", "HANDOFF"}
LABEL_STATUSES = {"unlabeled", "draft", "labeled", "verified", "disputed", "synthetic_fixture"}
TRUSTED = {"labeled", "verified"}
EVIDENCE = {"field_visit", "official_map", "operator_confirmed", "customer_confirmed", "business_listing",
            "street_imagery", "provider_response", "synthetic_fixture"}
NOT_INDEPENDENT = {"provider_response", "synthetic_fixture"}
ENTRANCE_EVIDENCE = {"field_visit", "street_imagery", "official_map", "operator_confirmed"}
ENTRANCE_UNVERIFIED = "UNVERIFIED"   # customer named a gate; reviewer could not verify which one
SPLITS = {"development", "holdout"}
ROLES = {"pickup", "destination", "stopover"}
SOURCE_TYPES = {"synthetic", "cli_audit_input", "operator_labeled", "real_call"}
CONSENT_SCOPES = {"none_synthetic", "internal_eval", "internal_eval_redacted"}
# Coverage groups the readiness report and metrics break down by.
ADDRESS_GROUPS = {"poi", "house_number", "entrance", "admin_old", "duplicate_name", "landmark", "street", "other"}
GROUP_TO_ADDRESS_TYPE = {"poi": "poi", "house_number": "house_number", "entrance": "mega_poi_gate", "admin_old": "admin_old",
                         "duplicate_name": "chain_branch", "landmark": "landmark", "street": "street", "other": "poi"}
ACTION_TO_OUTCOME = {"CONFIRM": "resolve", "CLARIFY": "clarify", "NOT_FOUND": "not_found", "HANDOFF": "handoff"}
VIETNAM_BBOX = (8.0, 24.0, 102.0, 110.0)
# Groups a first live evaluation must touch (with the minimum number of valid cases each).
LIVE_GROUPS = {"poi": 3, "house_number": 3, "entrance": 3, "admin_old": 2, "duplicate_name": 2}

CSV_COLUMNS = ["case_id", "utterance", "role", "address_group", "dataset_split", "expected_action", "expected_place_name",
               "expected_place_id", "expected_coordinates", "tolerance_m", "expected_house_number", "expected_entrance",
               "expected_category", "evidence_source", "evidence_ref", "reviewer", "reviewed_at", "label_status",
               "reviewer_notes", "source_type", "consent_scope"]
COLUMN_ALIASES = {"customer_utterance": "utterance", "expected_poi_category": "expected_category", "notes": "reviewer_notes"}
LIST_SEP = "|"   # several valid places: "Name A|Name B", "id1|id2", "21.03,105.85|21.04,105.80"

_PII = [
    ("phone", re.compile(r"(?<!\d)(?:\+?84|0)[\s.-]?\d(?:[\s.-]?\d){8}(?!\d)")),
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")),
    ("id_number", re.compile(r"(?<!\d)\d{12}(?!\d)")),
    ("license_plate", re.compile(r"\b\d{2}[A-Z]{1,2}[-\s]?\d{3,5}(?:\.\d{2})?\b")),
    ("person_name", re.compile(r"\b(?:anh|chị|chi|ông|bà|cô|chú|em)\s+[A-ZĐ][a-zà-ỹ]+(?:\s+[A-ZĐ][a-zà-ỹ]+)+")),
]
_HOUSE = re.compile(r"^\s*(?:số\s+(?:nhà\s+)?)?(\d+[a-zA-Z]?(?:/\d+[a-zA-Z]?)*(?:-\d+)?)\s+(?!km\b)\D", re.I)
_GATE = re.compile(r"(?<!\w)(cổng|sảnh|cửa chính|cửa|lối vào)(?!\w)", re.I)


def _norm(text: Any) -> str:
    text = unicodedata.normalize("NFD", str(text or "").lower()).replace("đ", "d")
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def _split(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [part.strip() for part in str(value or "").split(LIST_SEP) if part.strip()]


def pii_warnings(text: str) -> list[str]:
    return [f"possible personal data ({kind})" for kind, pattern in _PII if pattern.search(text or "")]


def spoken_house_number(utterance: str) -> str | None:
    match = _HOUSE.match(utterance or "")
    return match.group(1) if match else None


def mentions_entrance(utterance: str) -> bool:
    return bool(_GATE.search(utterance or ""))


def _parse_coords(value: str) -> dict[str, float]:
    lat, lng = (float(part) for part in value.replace(";", ",").split(","))
    return {"lat": lat, "lng": lng}


def from_csv_row(row: dict[str, str]) -> tuple[dict[str, Any], list[str]]:
    """CSV row -> label record. Returns (record, parse errors); blanks stay blank, nothing is inferred."""
    errors = []
    row = {COLUMN_ALIASES.get(k, k): v for k, v in row.items() if k}
    get = lambda key: (row.get(key) or "").strip()  # noqa: E731
    names, ids, coords = _split(get("expected_place_name")), _split(get("expected_place_id")), []
    for value in _split(get("expected_coordinates")):
        try:
            coords.append(_parse_coords(value))
        except ValueError:
            errors.append(f"invalid expected_coordinates {value!r} (use lat,lng)")
    places = []
    for i in range(max(len(names), len(ids), len(coords))):
        place = {"name": names[i] if i < len(names) else None, "place_id": ids[i] if i < len(ids) else None,
                 "coordinates": coords[i] if i < len(coords) else None}
        places.append({k: v for k, v in place.items() if v is not None})
    tolerance = None
    if get("tolerance_m"):
        try:
            tolerance = float(get("tolerance_m"))
        except ValueError:
            errors.append("invalid tolerance_m")
    record = {"gt_schema_version": GT_SCHEMA_VERSION, "case_id": get("case_id"), "customer_utterance": get("utterance"),
              "role": get("role") or "pickup", "expected_action": get("expected_action").upper() or None,
              "expected_places": places, "tolerance_m": tolerance,
              "expected_house_number": get("expected_house_number") or None, "expected_entrance": get("expected_entrance") or None,
              "expected_poi_category": get("expected_category") or None, "address_group": get("address_group") or None,
              "evidence_source": _split(get("evidence_source").replace(",", LIST_SEP)), "evidence_ref": get("evidence_ref") or None,
              "reviewer": get("reviewer") or None, "reviewed_at": get("reviewed_at") or None,
              "label_status": get("label_status") or "unlabeled", "dataset_split": get("dataset_split") or None,
              "source_type": get("source_type") or None, "consent_scope": get("consent_scope") or None,
              "notes": get("reviewer_notes") or None}
    return record, errors


def validate_label(rec: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for one label row. Errors block use as ground truth.

    Cross-row rules (duplicates, second reviewer for verified, reviewer conflicts, split leakage)
    live in check_dataset().
    """
    errors, warnings = [], []
    status = rec.get("label_status")
    for key in ("case_id", "customer_utterance"):
        if not rec.get(key):
            errors.append(f"missing {key}")
    for key, allowed in (("expected_action", ACTIONS), ("label_status", LABEL_STATUSES), ("dataset_split", SPLITS),
                         ("role", ROLES), ("source_type", SOURCE_TYPES), ("consent_scope", CONSENT_SCOPES),
                         ("address_group", ADDRESS_GROUPS)):
        if rec.get(key) and rec[key] not in allowed:
            errors.append(f"invalid {key}={rec[key]!r}")
    sources = set(rec.get("evidence_source") or [])
    if sources - EVIDENCE:
        errors.append(f"invalid evidence_source {sorted(sources - EVIDENCE)}")
    places = rec.get("expected_places") or []
    for place in places:
        c = place.get("coordinates")
        if c and not (VIETNAM_BBOX[0] <= c["lat"] <= VIETNAM_BBOX[1] and VIETNAM_BBOX[2] <= c["lng"] <= VIETNAM_BBOX[3]):
            errors.append(f"coordinates outside Vietnam: {c}")

    synthetic = rec.get("source_type") == "synthetic"
    if synthetic and status in TRUSTED:
        errors.append("synthetic rows must use label_status synthetic_fixture, never labeled/verified")
    if status == "synthetic_fixture" and not synthetic:
        errors.append("label_status synthetic_fixture is only for source_type synthetic")
    if rec.get("source_type") == "real_call" and rec.get("consent_scope") in {None, "none_synthetic"}:
        errors.append("real_call rows need an internal_eval consent scope")

    labelled = status in TRUSTED | {"synthetic_fixture"}
    if labelled:
        for key in ("expected_action", "dataset_split", "address_group"):
            if not rec.get(key):
                errors.append(f"{status} label needs {key}")
        if not sources:
            errors.append(f"{status} label needs evidence_source")
    if status in TRUSTED:
        if not (rec.get("reviewer") and rec.get("reviewed_at")):
            errors.append(f"{status} label needs reviewer and reviewed_at")
        if rec.get("reviewed_at"):
            try:
                reviewed = datetime.fromisoformat(str(rec["reviewed_at"]).replace("Z", "+00:00")).date()
                if reviewed > date.today():
                    errors.append("reviewed_at is in the future")
            except ValueError:
                errors.append("reviewed_at must be ISO date (YYYY-MM-DD)")
        if sources and not sources - NOT_INDEPENDENT:
            errors.append("evidence_source needs an independent source; the provider answer alone is not ground truth")
        if not rec.get("evidence_ref"):
            errors.append("missing evidence_ref: say where the evidence was checked (map link, photo file, call note id)")

    action = rec.get("expected_action")
    utterance = rec.get("customer_utterance") or ""
    entrance = rec.get("expected_entrance")
    if action == "CONFIRM" and labelled:
        locatable = any(p.get("place_id") or p.get("coordinates") for p in places)
        named = any(p.get("name") for p in places)
        if not named and not locatable:
            errors.append("place not identified: CONFIRM needs expected_place_name and coordinates/place_id")
        elif not named:
            errors.append("CONFIRM needs expected_place_name (what the bot should read back)")
        elif not locatable and "field_visit" not in sources:
            errors.append("CONFIRM needs a place_id or coordinates, or a field_visit with a place name")
        elif not locatable:
            warnings.append("CONFIRM without place_id/coordinates cannot be scored automatically")
        spoken = spoken_house_number(utterance)
        if spoken and not rec.get("expected_house_number"):
            errors.append(f"CONFIRM is missing expected_house_number (customer said {spoken!r})")
        if mentions_entrance(utterance) and not entrance:
            errors.append(f"customer named an entrance: fill expected_entrance or write {ENTRANCE_UNVERIFIED}")
    if entrance and entrance != ENTRANCE_UNVERIFIED and status in TRUSTED and not sources & ENTRANCE_EVIDENCE:
        errors.append(f"expected_entrance needs entrance evidence ({', '.join(sorted(ENTRANCE_EVIDENCE))}) or {ENTRANCE_UNVERIFIED}")
    if action in {"CLARIFY", "NOT_FOUND", "HANDOFF"} and status in TRUSTED and not rec.get("notes"):
        errors.append(f"{action} needs reviewer_notes explaining why")
    if action in {"NOT_FOUND", "HANDOFF"} and places:
        errors.append(f"contradictory label: {action} lists expected places")
    if action in {"NOT_FOUND", "HANDOFF"} and (rec.get("expected_house_number") or entrance):
        errors.append(f"contradictory label: {action} with expected house number/entrance")
    if action == "CLARIFY" and len(places) == 1 and status in TRUSTED:
        warnings.append("CLARIFY with a single valid place: check whether CONFIRM was meant")
    hn = rec.get("expected_house_number")
    if hn and not re.search(rf"(?<![\w/]){re.escape(hn)}(?![\w/])", utterance):
        warnings.append("expected_house_number not present in utterance (fine only if evidence supplies it)")
    if entrance and rec.get("address_group") not in {None, "entrance"}:
        warnings.append("expected_entrance set but address_group is not 'entrance'")
    warnings += pii_warnings(" ".join(str(rec.get(k) or "") for k in ("customer_utterance", "notes", "expected_entrance", "evidence_ref")))
    return errors, warnings


def _distance_m(a: dict, b: dict) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (a["lat"], a["lng"], b["lat"], b["lng"]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def labels_agree(a: dict[str, Any], b: dict[str, Any]) -> tuple[bool, str]:
    """Do two reviewers' labels for one case say the same thing?"""
    if a.get("expected_action") != b.get("expected_action"):
        return False, "different expected_action"
    for key in ("expected_house_number", "expected_entrance", "dataset_split"):
        if a.get(key) and b.get(key) and _norm(a[key]) != _norm(b[key]):
            return False, f"different {key}"
    pa, pb = a.get("expected_places") or [], b.get("expected_places") or []
    if a.get("expected_action") == "CONFIRM" and pa and pb:
        tol = max(a.get("tolerance_m") or 150, b.get("tolerance_m") or 150)
        for x in pa:
            for y in pb:
                if x.get("place_id") and x.get("place_id") == y.get("place_id"):
                    return True, ""
                if x.get("coordinates") and y.get("coordinates") and _distance_m(x["coordinates"], y["coordinates"]) <= tol:
                    return True, ""
                if not (x.get("coordinates") or y.get("coordinates")) and _norm(x.get("name")) == _norm(y.get("name")):
                    return True, ""
        return False, "no common valid place"
    return True, ""


def check_dataset(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Per-row validation plus cross-row checks.

    The same case_id from different reviewers is a second review, not a duplicate; the same case_id
    from the same reviewer is a duplicate.
    """
    rows, seen, by_case, by_text = [], {}, {}, {}
    for index, rec in enumerate(records):
        errors, warnings = validate_label(rec)
        cid = rec.get("case_id")
        key = (cid, _norm(rec.get("reviewer")))
        if key in seen:
            errors.append(f"duplicate case_id {cid!r} from the same reviewer (first at row {seen[key] + 1})")
        else:
            seen[key] = index
        rows.append({"index": index, "case_id": cid, "errors": errors, "warnings": warnings})
        by_case.setdefault(cid, []).append(index)
        text = (_norm(rec.get("customer_utterance")), rec.get("role"))
        if text[0]:
            by_text.setdefault(text, []).append(index)

    reviewer_conflicts = []
    for cid, indexes in by_case.items():
        trusted = [i for i in indexes if records[i].get("label_status") in TRUSTED]
        for i in trusted:
            for j in trusted:
                if i < j and _norm(records[i].get("reviewer")) != _norm(records[j].get("reviewer")):
                    ok, reason = labels_agree(records[i], records[j])
                    if not ok:
                        reviewer_conflicts.append({"case_id": cid, "reviewers": [records[i].get("reviewer"), records[j].get("reviewer")],
                                                   "reason": reason})
        reviewers = {_norm(records[i].get("reviewer")) for i in trusted if records[i].get("reviewer")}
        for i in indexes:
            if records[i].get("label_status") == "verified" and len(reviewers) < 2:
                rows[i]["errors"].append("verified needs a second independent reviewer row for this case_id")
    conflicted = {c["case_id"] for c in reviewer_conflicts}

    conflicts, leakage = [], []
    for indexes in by_text.values():
        group = [records[i] for i in indexes]
        ids = sorted({r.get("case_id") for r in group})
        splits = {r.get("dataset_split") for r in group if r.get("dataset_split")}
        if len(splits) > 1:
            leakage.append({"case_ids": ids, "reason": "same utterance in development and holdout"})
        if len(ids) < 2:
            continue
        labelled = [r for r in group if r.get("label_status") in TRUSTED | {"draft"} and r.get("expected_action")]
        actions = {r["expected_action"] for r in labelled}
        place_sets = [{_norm(p.get("place_id") or p.get("name")) for p in r.get("expected_places") or []} for r in labelled]
        disjoint = len(place_sets) > 1 and all(place_sets) and not set.intersection(*place_sets)
        if len(actions) > 1 or disjoint:
            conflicts.append({"case_ids": ids, "actions": sorted(actions),
                              "reason": "different expected_action" if len(actions) > 1 else "no common valid place"})
    for row in rows:
        if row["case_id"] in conflicted:
            row["errors"].append("reviewers disagree on this case: resolve it or mark disputed")
        if any(row["case_id"] in item["case_ids"] for item in leakage):
            row["errors"].append("split leakage: same utterance appears in both splits")
        if any(row["case_id"] in item["case_ids"] for item in conflicts):
            row["errors"].append("conflicting label with another case for the same utterance")
    return {"rows": rows, "conflicts": conflicts, "reviewer_conflicts": reviewer_conflicts, "leakage": leakage}


def is_ground_truth(rec: dict[str, Any], errors: list[str], *, allow_synthetic: bool = False) -> bool:
    """Human-reviewed labels only. allow_synthetic admits marked synthetic fixtures for tool tests; never real quality."""
    allowed = TRUSTED | ({"synthetic_fixture"} if allow_synthetic else set())
    return not errors and rec.get("label_status") in allowed


def consolidate(records: list[dict[str, Any]], check: dict[str, Any] | None = None, *,
                allow_synthetic: bool = False) -> list[dict[str, Any]]:
    """One ground-truth record per case_id. A case counts only if every review row of it is valid."""
    check = check or check_dataset(records)
    by_case: dict[str, list[int]] = {}
    for index, rec in enumerate(records):
        by_case.setdefault(rec.get("case_id"), []).append(index)
    cases = []
    for cid, indexes in by_case.items():
        reviewed = [i for i in indexes if records[i].get("label_status") not in {"unlabeled", "draft"}]
        if not reviewed or not all(is_ground_truth(records[i], check["rows"][i]["errors"], allow_synthetic=allow_synthetic)
                                   for i in reviewed):
            continue
        reviewers = sorted({records[i]["reviewer"] for i in reviewed if records[i].get("reviewer")})
        merged = dict(records[reviewed[0]])
        if merged["label_status"] != "synthetic_fixture":
            merged["label_status"] = "verified" if len(reviewers) >= 2 else "labeled"
        merged["reviewers"] = reviewers
        cases.append(merged)
    return cases


def readiness(records: list[dict[str, Any]], check: dict[str, Any] | None = None, *, min_per_group: int = 20,
              min_cases: int = 30, min_verified: int = 10, min_holdout: int = 6) -> dict[str, Any]:
    check = check or check_dataset(records)
    status_counts, missing = {}, {}
    required = ["expected_action", "address_group", "dataset_split", "evidence_source", "evidence_ref", "reviewer", "reviewed_at"]
    for rec, row in zip(records, check["rows"]):
        status_counts[rec.get("label_status")] = status_counts.get(rec.get("label_status"), 0) + 1
        if not is_ground_truth(rec, row["errors"]):
            for key in required:
                if not rec.get(key):
                    missing[key] = missing.get(key, 0) + 1
    valid = consolidate(records, check)
    coverage = {g: {s: 0 for s in sorted(SPLITS)} for g in sorted(ADDRESS_GROUPS)}
    actions = {a: 0 for a in sorted(ACTIONS)}
    for rec in valid:
        coverage[rec["address_group"]][rec["dataset_split"]] += 1
        actions[rec["expected_action"]] += 1
    case_ids = {r.get("case_id") for r in records}
    gaps = [g for g, splits in coverage.items() if g != "other" and splits["development"] + splits["holdout"] < min_per_group]
    synthetic = len([r for r in consolidate(records, check, allow_synthetic=True) if r["label_status"] == "synthetic_fixture"])
    verified = sum(1 for r in valid if r["label_status"] == "verified")
    holdout = sum(1 for r in valid if r["dataset_split"] == "holdout")
    errors = sum(1 for r in check["rows"] if r["errors"])
    pii = sum(1 for r in check["rows"] if any("personal data" in w for w in r["warnings"]))
    blocking = []
    if len(valid) < min_cases:
        blocking.append(f"valid cases {len(valid)} < {min_cases}")
    if verified < min_verified:
        blocking.append(f"verified (2 reviewers) {verified} < {min_verified}")
    if holdout < min_holdout:
        blocking.append(f"holdout cases {holdout} < {min_holdout}")
    for group, need in LIVE_GROUPS.items():
        have = sum(coverage[group].values())
        if have < need:
            blocking.append(f"group {group}: {have} < {need}")
    if errors:
        blocking.append(f"{errors} rows with validation errors")
    if pii:
        blocking.append(f"{pii} rows with personal-data warnings")
    if check["conflicts"] or check["reviewer_conflicts"] or check["leakage"]:
        blocking.append("unresolved conflicts or split leakage")
    return {"rows": len(records), "cases": len(case_ids), "label_status": status_counts,
            "valid_ground_truth": len(valid), "verified_cases": verified, "holdout_cases": holdout,
            "valid_synthetic_fixtures_not_ground_truth": synthetic,
            "missing_ground_truth": len(case_ids) - len(valid),
            "rows_with_errors": errors, "rows_with_pii_warning": pii,
            "missing_fields_on_unready_rows": missing,
            "duplicates": sum(1 for r in check["rows"] if any("duplicate" in e for e in r["errors"])),
            "conflicts": check["conflicts"], "reviewer_conflicts": check["reviewer_conflicts"],
            "split_leakage": check["leakage"], "coverage": coverage, "actions": actions,
            "min_per_group": min_per_group, "uncovered_groups": gaps,
            "live_ready": not blocking, "live_blocking": blocking,
            "row_problems": [{"case_id": r["case_id"], "errors": r["errors"], "warnings": r["warnings"]}
                             for r in check["rows"] if r["errors"] or r["warnings"]]}


def to_eval_case(rec: dict[str, Any]) -> dict[str, Any]:
    """Consolidated label -> evaluator case (eval/address/schema.py). Only call for ground-truth cases."""
    places = rec.get("expected_places") or []
    coords = [p["coordinates"] for p in places if p.get("coordinates")]
    entrance = rec.get("expected_entrance")
    expected = {"place_ids": [p["place_id"] for p in places if p.get("place_id")], "coords": coords[0] if coords else None,
                "alt_coords": coords[1:], "tolerance_m": rec.get("tolerance_m") or 150,
                "category": rec.get("expected_poi_category"), "house_number": rec.get("expected_house_number"),
                "entrance": {"label": entrance} if entrance and entrance != ENTRANCE_UNVERIFIED else None,
                "name_tokens": [places[0]["name"]] if len(places) == 1 and places[0].get("name") else None}
    reviewers = rec.get("reviewers") or [rec.get("reviewer")]
    return {"case_id": rec["case_id"], "utterance": rec["customer_utterance"], "role": rec.get("role") or "pickup",
            "address_type": GROUP_TO_ADDRESS_TYPE[rec["address_group"]], "difficulty": "medium",
            "source_type": rec.get("source_type") or "operator_labeled", "label_status": rec["label_status"],
            "consent_scope": rec.get("consent_scope") or "internal_eval", "split": rec["dataset_split"],
            "expected_outcome": ACTION_TO_OUTCOME[rec["expected_action"]],
            "expected": {k: v for k, v in expected.items() if v not in (None, [], "")},
            "reviewer": ", ".join(r for r in reviewers if r) or None, "reviewed_at": rec.get("reviewed_at"),
            "notes": rec.get("notes")}


# ---------------------------------------------------------------- files


def read_csv(path: str | Path) -> tuple[list[dict[str, Any]], list[str]]:
    records, errors = [], []
    with open(path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = {COLUMN_ALIASES.get(f, f) for f in reader.fieldnames or []}
        missing = [c for c in ("case_id", "utterance") if c not in fields]
        if missing:
            return [], [f"CSV missing columns {missing}"]
        for number, row in enumerate(reader, 2):
            rec, problems = from_csv_row(row)
            errors.extend(f"line {number} ({rec['case_id']}): {p}" for p in problems)
            records.append(rec)
    return records, errors


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def guard_output(path: str | Path, records: list[dict[str, Any]]) -> None:
    """Customer-derived labels never land in the repository outside the git-ignored .tmp/."""
    out = Path(path).resolve()
    real = any(r.get("source_type") in {"real_call", "operator_labeled"} for r in records)
    if real and out.is_relative_to(ROOT.resolve()) and not out.is_relative_to((ROOT / ".tmp").resolve()):
        raise ValueError("labels from real calls/operators must be written outside the repository (or under .tmp/)")


def template_rows(cases_path: str | Path, selection: list[dict[str, str]] | None = None) -> list[dict[str, str]]:
    """Blank labeling rows from unlabeled audit cases. Answer columns are left empty on purpose.

    ``selection`` (batch file) picks case_ids in order and pre-fills only the proposed
    address_group/dataset_split, which are sampling metadata, not answers.
    """
    cases = {c["case_id"]: c for c in read_jsonl(cases_path)}
    chosen = selection if selection is not None else [{"case_id": cid} for cid in cases]
    rows = []
    for item in chosen:
        case = cases[item["case_id"]]
        row = {c: "" for c in CSV_COLUMNS}
        row.update({"case_id": case["case_id"], "utterance": case["utterance"], "role": case.get("role") or "pickup",
                    "address_group": item.get("address_group", ""), "dataset_split": item.get("dataset_split", ""),
                    "label_status": "unlabeled", "source_type": case.get("source_type") or "",
                    "consent_scope": case.get("consent_scope") or ""})
        rows.append(row)
    return rows


def load_selection(path: str | Path) -> list[dict[str, str]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    items = data["cases"]
    ids = [i["case_id"] for i in items]
    if len(ids) != len(set(ids)):
        raise ValueError("batch selection repeats a case_id")
    return items


def write_csv(path: str | Path, rows: list[dict[str, str]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def markdown(report: dict[str, Any]) -> str:
    lines = ["# Address ground-truth readiness", "",
             f"Rows: {report['rows']} · cases: {report['cases']} · valid ground truth: **{report['valid_ground_truth']}**"
             f" (verified {report['verified_cases']}, holdout {report['holdout_cases']}) · missing: {report['missing_ground_truth']}"
             f" · rows with errors: {report['rows_with_errors']} · PII warnings: {report['rows_with_pii_warning']}", "",
             f"Live evaluation ready: **{'YES' if report['live_ready'] else 'NO'}**", ""]
    lines += [f"- {b}" for b in report["live_blocking"]]
    lines += ["", f"Label status: {json.dumps(report['label_status'], ensure_ascii=False)}", "",
              f"Missing fields on rows not ready: {json.dumps(report['missing_fields_on_unready_rows'])}", "",
              f"Duplicates: {report['duplicates']} · conflicts: {len(report['conflicts'])} · reviewer conflicts: "
              f"{len(report['reviewer_conflicts'])} · split leakage: {len(report['split_leakage'])}", "",
              "| Group | development | holdout |", "|---|---:|---:|"]
    lines += [f"| {g} | {s['development']} | {s['holdout']} |" for g, s in report["coverage"].items()]
    lines += ["", f"Expected actions (valid cases): {json.dumps(report['actions'])}", ""]
    if report["row_problems"]:
        lines += ["## Row problems", ""]
        lines += [f"- `{p['case_id']}`: " + "; ".join(p["errors"] + [f"(warning) {w}" for w in p["warnings"]])
                  for p in report["row_problems"]]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    t = sub.add_parser("template", help="blank CSV for reviewers from unlabeled cases")
    t.add_argument("--from", dest="source", required=True)
    t.add_argument("--select", help="batch JSON with the case_ids to include")
    t.add_argument("--out", required=True)
    i = sub.add_parser("import", help="CSV -> label JSONL (+ evaluator cases for valid cases)")
    i.add_argument("--csv", required=True)
    i.add_argument("--out", required=True)
    i.add_argument("--eval-cases")
    i.add_argument("--allow-synthetic", action="store_true", help="also export marked synthetic fixtures (tool tests only)")
    r = sub.add_parser("report", help="validate and summarise a label file")
    group = r.add_mutually_exclusive_group(required=True)
    group.add_argument("--jsonl")
    group.add_argument("--csv")
    r.add_argument("--markdown")
    r.add_argument("--min-per-group", type=int, default=20)
    r.add_argument("--min-cases", type=int, default=30)
    args = parser.parse_args(argv)

    if args.command == "template":
        rows = template_rows(args.source, load_selection(args.select) if args.select else None)
        write_csv(args.out, rows)
        print(json.dumps({"rows": len(rows), "out": args.out}))
        return 0
    if args.command == "import":
        records, parse_errors = read_csv(args.csv)
        guard_output(args.out, records)
        check = check_dataset(records)
        Path(args.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
        valid = consolidate(records, check, allow_synthetic=args.allow_synthetic)
        if args.eval_cases:
            guard_output(args.eval_cases, records)
            Path(args.eval_cases).write_text("".join(json.dumps(to_eval_case(r), ensure_ascii=False) + "\n" for r in valid),
                                             encoding="utf-8")
        problems = parse_errors + [f"{row['case_id']}: {e}" for row in check["rows"] for e in row["errors"]]
        print(json.dumps({"rows": len(records), "exported": len(valid),
                          "synthetic_exported": sum(r["label_status"] == "synthetic_fixture" for r in valid), "errors": problems},
                         ensure_ascii=False, indent=2))
        return 1 if parse_errors else 0
    records, parse_errors = read_csv(args.csv) if args.csv else (read_jsonl(args.jsonl), [])
    report = readiness(records, min_per_group=args.min_per_group, min_cases=args.min_cases)
    report["parse_errors"] = parse_errors
    if args.markdown:
        Path(args.markdown).write_text(markdown(report), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("rows", "cases", "valid_ground_truth", "verified_cases", "holdout_cases",
                                              "rows_with_errors", "live_ready", "live_blocking", "parse_errors")},
                     ensure_ascii=False, indent=2))
    return 0 if not parse_errors else 1


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    raise SystemExit(main())
