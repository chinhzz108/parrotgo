"""PR-06F: AI-assisted labels are evaluated only in a separate exploratory mode.

Rows built here are synthetic test fixtures; the batch-01 assertions read the user's AI-assisted
file read-only and check it is never upgraded to ground truth.
"""

import hashlib
import json
import uuid
from pathlib import Path

import pytest

from eval.address import evaluate as ev
from eval.address import exploratory_review as ex
from eval.address import ground_truth as gt
from eval.address import report
from eval.address.schema import AddressCase, load_cases

ROOT = Path(__file__).resolve().parents[1]
FILLED = ROOT / "eval/address/labeling-batch-01.filled.csv"
REVIEW = ROOT / "eval/address/batches/batch-01.exploratory-review.json"


def tmp(name="exploratory") -> Path:
    path = ROOT / ".tmp" / "exploratory-tests" / f"{name}-{uuid.uuid4().hex}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def row(**over):
    base = {"case_id": "synthetic-x", "utterance": "Vincom", "role": "pickup", "address_group": "duplicate_name",
            "dataset_split": "development", "expected_action": "ask_disambiguation", "expected_place_name": "",
            "expected_place_id": "", "expected_coordinates": "", "tolerance_m": "", "expected_house_number": "",
            "expected_entrance": "", "evidence_source": "repo_audit", "evidence_ref": "fixture", "reviewer": "Claude (AI)",
            "reviewed_at": "2026-10-16", "label_status": "ai_draft", "reviewer_notes": "chain, must ask",
            "source_type": "cli_audit_input", "consent_scope": "none_synthetic"}
    base.update(over)
    return base


def test_auto_review_statuses():
    assert ex.auto_review(row())[0] == "READY_EXPLORATORY"
    assert ex.auto_review(row(expected_action="teleport"))[0] == "INVALID"
    status, reasons = ex.auto_review(row(utterance="12 Cầu Giấy", expected_action="confirm_place", expected_house_number="12"))
    assert status == "NEEDS_EVIDENCE" and any("cannot be scored" in r for r in reasons)
    assert ex.auto_review(row(utterance="12 Cầu Giấy", expected_action="confirm_place"))[0] == "INVALID"
    assert ex.auto_review(row(utterance="số 8 ngách 12", expected_action="confirm_place",
                              expected_house_number="8 ngách 12"))[0] == "INVALID"
    ready = row(utterance="Lotte Center", expected_action="confirm_place", expected_place_name="Lotte Center",
                expected_coordinates="21.03,105.81", evidence_source="web")
    assert ex.auto_review(ready)[0] == "READY_EXPLORATORY"
    gate = dict(ready, utterance="cổng 1 Lotte Center")
    assert ex.auto_review(gate)[0] == "NEEDS_EVIDENCE"
    assert ex.auto_review(row(reviewer_notes=""))[0] == "NEEDS_EVIDENCE"


def test_manual_review_can_only_make_status_worse():
    rows = [row(case_id="a"), row(case_id="b", utterance="12 Cầu Giấy", expected_action="confirm_place", expected_house_number="12")]
    out = ex.review(rows, {"a": {"status": "AMBIGUOUS"}, "b": {"status": "READY_EXPLORATORY"}})
    assert [r["status"] for r in out] == ["AMBIGUOUS", "NEEDS_EVIDENCE"]


def test_exported_cases_stay_ai_assisted_and_are_not_ground_truth():
    case = ex.to_exploratory_case(row(), "CLARIFY")
    assert case["label_status"] == "ai_assisted" and "not human-verified" in case["reviewer"]
    c = AddressCase(**{k: v for k, v in case.items() if k in AddressCase.__dataclass_fields__})
    assert not c.has_ground_truth and c.has_exploratory_label
    errors, _ = gt.validate_label(gt.from_csv_row(row())[0])
    assert any("invalid label_status" in e for e in errors)  # official validator rejects AI drafts


def test_batch_01_review_is_stable_and_file_is_never_modified():
    before = hashlib.sha256(FILLED.read_bytes()).hexdigest()
    out = tmp()
    ex.main(["review", "--csv", str(FILLED), "--review", str(REVIEW), "--json", str(out / "r.json"),
             "--cases-out", str(out / "cases.jsonl")])
    results = json.loads((out / "r.json").read_text(encoding="utf-8"))
    counts = {s: sum(r["status"] == s for r in results) for s in ex.STATUSES}
    assert counts == {"READY_EXPLORATORY": 8, "NEEDS_EVIDENCE": 15, "AMBIGUOUS": 6, "INVALID": 1}
    cases, errors = load_cases(out / "cases.jsonl")
    assert not errors and len(cases) == 8 and {c.label_status for c in cases} == {"ai_assisted"}
    assert sorted(c.case_id for c in cases if c.split == "holdout") == ["cli-coffee_chain", "cli-old_province"]
    assert hashlib.sha256(FILLED.read_bytes()).hexdigest() == before
    official = gt.readiness(gt.read_csv(FILLED)[0])
    assert official["valid_ground_truth"] == 0 and official["live_ready"] is False


def test_cases_out_must_stay_under_tmp():
    with pytest.raises(ValueError, match=".tmp"):
        ex.main(["review", "--csv", str(FILLED), "--cases-out", str(ROOT / "eval/address/leak.jsonl")])
    assert not (ROOT / "eval/address/leak.jsonl").exists()


def _write_cases(cases) -> Path:
    path = tmp("cases") / "cases.jsonl"
    path.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases), encoding="utf-8")
    return path


def _stub(monkeypatch):
    monkeypatch.setattr(ev, "observe_resolver", lambda case: {"stage": "resolver", "extracted_query": case.utterance,
                        "slot": {"status": "needs_clarification"}, "tool_status": "AMBIGUOUS", "retrieved": [], "provider_queries": []})


def test_verified_mode_ignores_ai_labels_and_exploratory_mode_scores_them(monkeypatch):
    _stub(monkeypatch)
    path = _write_cases([ex.to_exploratory_case(row(), "CLARIFY")])
    verified = ev.evaluate(path, tmp("verified"), configure=False)
    assert verified["overall"]["with_ground_truth"] == 0 and verified["evaluation_mode"] == "verified"
    out = tmp()
    metrics = ev.evaluate(path, out, configure=False, exploratory=True)
    assert metrics["overall"]["with_ground_truth"] == 1 and metrics["overall"]["outcomes"] == {"correct_clarification": 1}
    assert metrics["evaluation_mode"] == "exploratory" and "NOT real-world" in metrics["disclaimer"]
    record = json.loads((out / "results.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert record["evaluation_mode"] == "exploratory"
    assert "KHÔNG phải độ chính xác thực tế" in report.markdown(metrics)


def test_exploratory_refuses_mixed_datasets_and_unmarked_output(monkeypatch):
    _stub(monkeypatch)
    verified_case = {**ex.to_exploratory_case(row(case_id="v"), "CLARIFY"), "label_status": "labeled", "reviewer": "rv-a"}
    mixed = _write_cases([ex.to_exploratory_case(row(), "CLARIFY"), verified_case])
    with pytest.raises(ValueError, match="ai_assisted cases only"):
        ev.evaluate(mixed, tmp(), configure=False, exploratory=True)
    with pytest.raises(ValueError, match="must contain 'exploratory'"):
        ev.evaluate(_write_cases([ex.to_exploratory_case(row(), "CLARIFY")]), tmp("plain"), configure=False, exploratory=True)


def test_approval_binds_evaluation_mode():
    actual = {"provider": "vietmap_v4", "dataset_sha256": "a" * 64, "address_verification_enabled": True,
              "environment": "local", "max_requests": 10, "run_id": "exploratory-x", "stage": "resolver",
              "split": "development", "evaluation_mode": "exploratory"}
    approval = {**actual, "approval_ref": "fixture", "approved_by": "fixture", "evaluation_mode": "verified"}
    assert any("evaluation_mode" in p for p in ev.verify_approval(approval, actual))
    assert not ev.verify_approval({**approval, "evaluation_mode": "exploratory"}, actual)


def test_exploratory_holdout_cannot_feed_tuning():
    from eval.address.schema import select_tuning_cases
    case = AddressCase(**{k: v for k, v in ex.to_exploratory_case(row(dataset_split="holdout"), "CLARIFY").items()
                          if k in AddressCase.__dataclass_fields__})
    with pytest.raises(ValueError, match="Holdout"):
        select_tuning_cases([case])


# ---------------------------------------------------------------- PR-06G policy & preflight

READY_DEV = ["cli-regional_word", "cli-generic_chain", "cli-ambiguous_city", "cli-building_floor", "cli-fake", "cli-conflict"]
READY_HOLDOUT = ["cli-old_province", "cli-coffee_chain"]
LOCKED = ROOT / "reports/pilot-v4/pr-06g/batch-01.ready.locked.jsonl"
LOCKED_SHA = "fc991bf46074a52e928de8ec1d68b54f5dfda7c97f582c9e34c263f82fbfe33b"


def _decisions():
    return {r["case_id"]: r for r in ex.review(_rows(), json.loads(REVIEW.read_text(encoding="utf-8"))["cases"])}


def _rows():
    import csv
    with open(FILLED, encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def test_original_module_still_classifies_as_before():
    from eval.address.exploratory import review_csv
    rows = review_csv(FILLED)
    counts = {s: sum(r["exploratory_status"] == s for r in rows) for s in ex.STATUSES}
    assert counts == {"READY_EXPLORATORY": 16, "NEEDS_EVIDENCE": 10, "AMBIGUOUS": 4, "INVALID": 0}


def test_review_module_decides_ready_set_exactly():
    d = _decisions()
    ready = [cid for cid, r in d.items() if r["status"] == "READY_EXPLORATORY"]
    assert sorted(ready) == sorted(READY_DEV + READY_HOLDOUT)
    assert sorted(c for c in ready if d[c]["split"] == "holdout") == sorted(READY_HOLDOUT)


def test_modules_disagree_where_policy_says_they_should():
    from eval.address.exploratory import review_csv
    original = {r["case_id"]: r["exploratory_status"] for r in review_csv(FILLED)}
    d = _decisions()
    # audit transcript accepted by the original, not as location evidence by the review module
    for cid in ("cli-house", "cli-mall", "cli-bus_station"):
        assert original[cid] == "READY_EXPLORATORY" and d[cid]["status"] == "NEEDS_EVIDENCE"
    # clarification is the proven expected action, not doubt about the label
    for cid in ("cli-generic_chain", "cli-coffee_chain", "cli-conflict"):
        assert original[cid] == "AMBIGUOUS" and d[cid]["status"] == "READY_EXPLORATORY"


def test_needs_evidence_and_ambiguous_are_never_promoted_by_manual_review():
    d = _decisions()
    for cid, r in d.items():
        if r["auto_status"] != "READY_EXPLORATORY":
            assert r["status"] != "READY_EXPLORATORY", cid


def test_locked_ready_dataset_is_reproducible():
    out = tmp()
    ex.main(["review", "--csv", str(FILLED), "--review", str(REVIEW), "--cases-out", str(out / "ready.jsonl")])
    assert hashlib.sha256((out / "ready.jsonl").read_bytes()).hexdigest() == LOCKED_SHA
    assert hashlib.sha256(LOCKED.read_bytes()).hexdigest() == LOCKED_SHA


def test_eval_environment_label_and_production_refusal(monkeypatch):
    monkeypatch.setenv("PARROTGO_EVAL_ENVIRONMENT", "staging")
    assert ev.eval_environment() == "staging"
    monkeypatch.setenv("PARROTGO_EVAL_ENVIRONMENT", "production")
    with pytest.raises(ValueError, match="local"):
        ev.eval_environment()
    actual = {"provider": "vietmap_v4", "dataset_sha256": LOCKED_SHA, "address_verification_enabled": True,
              "environment": "staging", "max_requests": 14, "run_id": "exploratory-live-01-development",
              "stage": "resolver", "split": "development", "evaluation_mode": "exploratory"}
    approval = {**actual, "approval_ref": "fixture", "approved_by": "fixture", "environment": "local"}
    assert any("environment" in p for p in ev.verify_approval(approval, actual))


def test_staging_preflight_budget_counts_fallback(monkeypatch):
    from src.config import settings
    monkeypatch.setenv("PARROTGO_EVAL_ENVIRONMENT", "staging")
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    out = tmp("exploratory-preflight")
    ev.evaluate(LOCKED, out, split="development", exploratory=True, dry_run=True, plan_live=True, configure=False)
    request = json.loads((out / "approval_request.json").read_text(encoding="utf-8"))
    pre = json.loads((out / "preflight.json").read_text(encoding="utf-8"))
    assert request["environment"] == "staging" and request["dataset_sha256"] == LOCKED_SHA
    assert request["evaluation_mode"] == "exploratory" and request["approval_ref"] == "" and request["max_requests"] == 14
    assert pre["estimate"]["expected"] == 12 and pre["estimate"]["conservative"] == 14
    fallback = {r["case_id"] for r in pre["estimate"]["per_case"] if r["fallback_queries"]}
    assert fallback == {"cli-regional_word", "cli-fake"}


def test_exploratory_scope_limits_location_metrics_to_cases_with_coordinates(monkeypatch):
    monkeypatch.setattr(ev, "observe_resolver", lambda case: {"stage": "resolver", "extracted_query": case.utterance,
                        "slot": {"status": "needs_clarification"}, "tool_status": "AMBIGUOUS", "retrieved": [], "provider_queries": []})
    metrics = ev.evaluate(LOCKED, tmp(), split="development", configure=False, exploratory=True)
    scope = metrics["exploratory_scope"]
    assert scope["location_cases"] == ["cli-building_floor"] and scope["expected_action_cases"] == 6
    assert "not accuracy" in scope["connectivity"]
