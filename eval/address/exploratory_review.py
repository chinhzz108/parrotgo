"""Exploratory review of AI-assisted address labels. Separate from verified ground truth.

    python -m eval.address.exploratory_review review --csv eval/address/labeling-batch-01.filled.csv \
        --review eval/address/batches/batch-01.exploratory-review.json \
        --table reports/pilot-v4/pr-06f/case-review.md --cases-out .tmp/exploratory/batch-01.cases.jsonl

AI-assisted labels (an AI drafted them, a person skimmed them) are not ground truth: they never become
labeled/verified, never count toward ground_truth.readiness()/live_ready, and the evaluator only scores
them in --exploratory mode, where every output says the numbers are not real-world accuracy.

Each case gets one status:
  READY_EXPLORATORY  action follows from the utterance and is scoreable with what the row contains
  NEEDS_EVIDENCE     plausible answer, but the place/house number/entrance is not independently evidenced
  AMBIGUOUS          the expected action itself is debatable (policy or facts unresolved)
  INVALID            the row cannot be mapped to the schema as written
The final status is the worse of the automatic checks and the documented manual review.
"""

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any

from eval.address import ground_truth as gt

ROOT = Path(__file__).resolve().parents[2]
STATUSES = ["READY_EXPLORATORY", "NEEDS_EVIDENCE", "AMBIGUOUS", "INVALID"]   # increasing severity
EXPLORATORY_LABEL = "ai_assisted"
DISCLAIMER = ("EXPLORATORY ONLY: AI-assisted labels, not human-verified ground truth. "
              "These numbers are NOT real-world address accuracy and must not be reported as such.")

# Vocabulary used by the AI-assisted file -> schema actions.
ACTION_MAP = {"confirm_place": "CONFIRM", "confirm_with_entrance": "CONFIRM", "ask_more_detail": "CLARIFY",
              "ask_disambiguation": "CLARIFY", "clarify_conflict": "CLARIFY", "not_found_ask_again": "NOT_FOUND",
              **{a: a for a in gt.ACTIONS}, **{a.lower(): a for a in gt.ACTIONS}}
# Evidence sources: what each one can prove about the answer.
#   repo_audit: transcripts of the system's own provider answers -> shows what the bot did, not the truth.
#   general_knowledge: the labeler's (AI's) recall, no citation.
#   web: a cited public page; acceptable for exploratory use only.
INDEPENDENT_EXPLORATORY = {"web", "official_map", "field_visit", "street_imagery", "business_listing", "operator_confirmed",
                           "customer_confirmed"}
SYSTEM_OUTPUT = {"repo_audit", "provider_response"}
_HOUSE_TOKEN = re.compile(r"^\d+[a-zA-Z]?(?:/\d+[a-zA-Z]?)*(?:-\d+)?$")


def _worse(a: str, b: str) -> str:
    return max(a, b, key=STATUSES.index)


def auto_review(row: dict[str, str]) -> tuple[str, list[str]]:
    """Mechanical checks only; no judgement about the real world."""
    reasons: list[str] = []
    status = "READY_EXPLORATORY"
    action = ACTION_MAP.get((row.get("expected_action") or "").strip())
    if not action:
        return "INVALID", [f"unknown expected_action {row.get('expected_action')!r}"]
    sources = set(gt._split((row.get("evidence_source") or "").replace(",", gt.LIST_SEP)))
    coords = [c for c in gt._split(row.get("expected_coordinates")) if c]
    place_ids = gt._split(row.get("expected_place_id"))
    utterance = row.get("utterance") or row.get("customer_utterance") or ""
    hn = (row.get("expected_house_number") or "").strip()
    reviewer = (row.get("reviewer") or "")
    if row.get("label_status") in gt.TRUSTED:
        reasons.append("label_status claims labeled/verified; AI-assisted rows stay exploratory")
    if re.search(r"\b(ai|claude|gpt)\b", reviewer, re.I):
        reasons.append("reviewer is an AI: exploratory only, never verified")
    if gt.pii_warnings(" ".join(row.get(k) or "" for k in ("utterance", "reviewer_notes", "evidence_ref"))):
        status = _worse(status, "INVALID")
        reasons.append("possible personal data")
    if hn and not _HOUSE_TOKEN.match(hn):
        if action == "CONFIRM":
            status = _worse(status, "INVALID")
        reasons.append(f"expected_house_number is not a house-number token ({hn!r})")
    if action == "CONFIRM":
        if not (coords or place_ids):
            status = _worse(status, "NEEDS_EVIDENCE")
            reasons.append("CONFIRM without coordinates/place_id: place identity cannot be scored")
        if not sources & INDEPENDENT_EXPLORATORY:
            status = _worse(status, "NEEDS_EVIDENCE")
            reasons.append(f"evidence {sorted(sources)} does not independently show the answer")
        spoken = gt.spoken_house_number(utterance)
        if spoken and not hn:
            status = _worse(status, "INVALID")
            reasons.append(f"customer said house number {spoken!r} but expected_house_number is empty")
        if gt.mentions_entrance(utterance) and not sources & gt.ENTRANCE_EVIDENCE:
            status = _worse(status, "NEEDS_EVIDENCE")
            reasons.append("entrance named but no entrance evidence (field_visit/street_imagery/official_map/operator_confirmed)")
    else:
        if not (row.get("reviewer_notes") or "").strip():
            status = _worse(status, "NEEDS_EVIDENCE")
            reasons.append(f"{action} without reviewer_notes")
        if action in {"NOT_FOUND", "HANDOFF"} and (coords or place_ids):
            status = _worse(status, "INVALID")
            reasons.append(f"{action} lists a place")
    if sources & SYSTEM_OUTPUT and not sources & INDEPENDENT_EXPLORATORY:
        reasons.append("only system-output evidence (audit transcript): shows bot behaviour, not the true place")
    return status, reasons


def review(rows: list[dict[str, str]], manual: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for row in rows:
        auto, reasons = auto_review(row)
        m = manual.get(row["case_id"], {})
        final = _worse(auto, m["status"]) if m.get("status") else auto
        out.append({"case_id": row["case_id"], "utterance": row.get("utterance", ""), "split": row.get("dataset_split"),
                    "group": row.get("address_group"), "raw_action": row.get("expected_action"),
                    "action": ACTION_MAP.get((row.get("expected_action") or "").strip()), "auto_status": auto,
                    "manual_status": m.get("status"), "status": final, "auto_reasons": reasons,
                    "manual_notes": m.get("notes", []), "suspicious": bool(m.get("suspicious"))})
    return out


def to_exploratory_case(row: dict[str, str], action: str) -> dict[str, Any]:
    """READY row -> evaluator case with label_status ai_assisted. Free-text entrance/notes are not scored."""
    coords = [gt._parse_coords(c) for c in gt._split(row.get("expected_coordinates"))]
    names = gt._split(row.get("expected_place_name"))
    hn = (row.get("expected_house_number") or "").strip()
    expected = {"place_ids": gt._split(row.get("expected_place_id")), "coords": coords[0] if coords else None,
                "alt_coords": coords[1:], "tolerance_m": float(row["tolerance_m"]) if row.get("tolerance_m") else 150,
                "house_number": hn if action == "CONFIRM" and _HOUSE_TOKEN.match(hn or "x") else None,
                "name_tokens": [names[0].split(",")[0].strip()] if action == "CONFIRM" and len(names) == 1 else None}
    group = row.get("address_group") if row.get("address_group") in gt.ADDRESS_GROUPS else "other"
    return {"case_id": row["case_id"], "utterance": row["utterance"], "role": row.get("role") or "pickup",
            "address_type": gt.GROUP_TO_ADDRESS_TYPE[group], "difficulty": "medium", "source_type": "cli_audit_input",
            "label_status": EXPLORATORY_LABEL, "consent_scope": row.get("consent_scope") or "none_synthetic",
            "split": row["dataset_split"], "expected_outcome": gt.ACTION_TO_OUTCOME[action],
            "expected": {k: v for k, v in expected.items() if v not in (None, [], "")},
            "reviewer": "ai-assisted (not human-verified)", "reviewed_at": row.get("reviewed_at"),
            "notes": "AI-assisted exploratory label; not ground truth"}


def table(results: list[dict[str, Any]]) -> str:
    counts = {s: sum(r["status"] == s for r in results) for s in STATUSES}
    lines = ["# Batch-01 exploratory review", "", DISCLAIMER, "",
             " · ".join(f"{s}: **{n}**" for s, n in counts.items()), "",
             "| # | case_id | split | action (file → schema) | auto | manual | **status** | lý do |", "|---:|---|---|---|---|---|---|---|"]
    for i, r in enumerate(results, 1):
        why = "; ".join(r["manual_notes"] + r["auto_reasons"]).replace("|", "/")
        flag = " ⚠" if r["suspicious"] else ""
        lines.append(f"| {i} | `{r['case_id']}`{flag} | {r['split']} | {r['raw_action']} → {r['action']} | {r['auto_status']} | "
                     f"{r['manual_status'] or '-'} | **{r['status']}** | {why} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("review")
    r.add_argument("--csv", required=True)
    r.add_argument("--review", help="manual review JSON {case_id: {status, notes, suspicious}}")
    r.add_argument("--table")
    r.add_argument("--json")
    r.add_argument("--cases-out", help="evaluator JSONL of READY_EXPLORATORY cases (must be under .tmp/)")
    args = parser.parse_args(argv)
    with open(args.csv, encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    manual = json.loads(Path(args.review).read_text(encoding="utf-8"))["cases"] if args.review else {}
    unknown = set(manual) - {r["case_id"] for r in rows}
    if unknown:
        raise ValueError(f"manual review names unknown case_ids {sorted(unknown)}")
    results = review(rows, manual)
    if args.table:
        Path(args.table).write_text(table(results), encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.cases_out:
        out = Path(args.cases_out).resolve()
        if not out.is_relative_to((ROOT / ".tmp").resolve()):
            raise ValueError("exploratory evaluator cases are written under .tmp/ only")
        out.parent.mkdir(parents=True, exist_ok=True)
        by_id = {r["case_id"]: r for r in rows}
        ready = [to_exploratory_case(by_id[r["case_id"]], r["action"]) for r in results if r["status"] == "READY_EXPLORATORY"]
        # The reviewed dataset has a byte-level checksum shared by every platform.
        out.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in ready), encoding="utf-8", newline="\n")
    counts = {s: sum(r["status"] == s for r in results) for s in STATUSES}
    print(json.dumps({"cases": len(results), **counts,
                      "ready_by_split": {s: sum(r["status"] == "READY_EXPLORATORY" and r["split"] == s for r in results)
                                         for s in ("development", "holdout")}, "disclaimer": DISCLAIMER}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    raise SystemExit(main())
