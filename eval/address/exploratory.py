"""AI-assisted label review and exploratory-only case preparation.

This module deliberately never upgrades reviewer or label_status and never
produces official ground truth. Its output is suitable for exploratory QA only.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

STATUSES = {"READY_EXPLORATORY", "NEEDS_EVIDENCE", "AMBIGUOUS", "INVALID"}
ACTION_WORDS = {"confirm", "clarify", "not_found", "handoff", "confirm_place", "confirm_with_entrance",
                "ask_more_detail", "ask_disambiguation", "not_found_ask_again", "clarify_conflict"}


def review_row(row: dict[str, str]) -> dict[str, str]:
    action = (row.get("expected_action") or "").strip().lower()
    evidence = (row.get("evidence_source") or "").strip().lower()
    ref = (row.get("evidence_ref") or "").strip()
    place = (row.get("expected_place_name") or "").strip()
    utterance = (row.get("utterance") or "").strip()
    entrance = (row.get("expected_entrance") or "").strip()
    reasons = []
    status = "READY_EXPLORATORY"
    if not row.get("case_id") or not utterance or action not in ACTION_WORDS:
        status, reasons = "INVALID", ["missing case_id/utterance or unsupported expected_action"]
    elif "conflict" in action or "disambiguation" in action or "ambiguous" in (place + " " + action).lower():
        status, reasons = "AMBIGUOUS", ["label intentionally requires clarification/disambiguation"]
    else:
        if not ref or evidence in {"", "general_knowledge"}:
            reasons.append("independent evidence_ref is missing or non-specific")
        if action in {"confirm_place", "confirm_with_entrance"} and not place:
            reasons.append("confirm action lacks a read-back place")
        if entrance and entrance.upper() != "UNVERIFIED" and action == "confirm_with_entrance":
            if not any(x in evidence for x in ("field_visit", "street_imagery", "official_map", "operator_confirmed")):
                reasons.append("entrance evidence is not independently identified")
        if reasons:
            status = "NEEDS_EVIDENCE"
    return {"case_id": row.get("case_id", ""), "exploratory_status": status,
            "original_label_status": row.get("label_status", ""), "reviewer": row.get("reviewer", ""),
            "reason": "; ".join(reasons) or "evidence present for exploratory use; not verified ground truth"}


def review_csv(path: str | Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return [review_row(row) for row in csv.DictReader(handle)]


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    rows = review_csv(args.csv)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")
    from collections import Counter
    print(json.dumps({"rows": len(rows), "statuses": Counter(r["exploratory_status"] for r in rows),
                      "official_ground_truth": False}, ensure_ascii=False))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    main()
