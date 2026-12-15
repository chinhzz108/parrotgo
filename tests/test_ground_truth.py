"""PR-06D: ground-truth labeling tools and evaluation readiness.

Every row here is a SYNTHETIC TEST FIXTURE (case_id prefix "synthetic-"); none is a real
customer utterance or a reviewed label. Labeled/verified rows use an obviously fake reviewer
and exist only to exercise the validator; they are never written outside .tmp/.
"""

import csv
import json
import uuid
from pathlib import Path

import pytest

from eval.address import evaluate as ev
from eval.address import ground_truth as gt
from eval.address.schema import load_cases

ROOT = Path(__file__).resolve().parents[1]
HN = "21.0285,105.8542"


def tmp_dir() -> Path:
    path = ROOT / ".tmp" / "ground-truth-tests" / uuid.uuid4().hex
    path.mkdir(parents=True, exist_ok=True)
    return path


def row(**over) -> dict[str, str]:
    base = {c: "" for c in gt.CSV_COLUMNS}
    base.update(case_id="synthetic-1", utterance="Đón tôi ở Hồ Gươm", role="pickup", expected_action="CONFIRM",
                expected_place_name="Hồ Gươm", expected_coordinates=HN, tolerance_m="150", address_group="landmark",
                evidence_source="official_map", evidence_ref="fixture-map-link", reviewer="fixture-reviewer", reviewed_at="2026-10-01",
                label_status="labeled", dataset_split="development", source_type="cli_audit_input",
                consent_scope="none_synthetic", reviewer_notes="SYNTHETIC TEST FIXTURE")
    base.update({gt.COLUMN_ALIASES.get(k, k): v for k, v in over.items()})  # tests may use record field names
    return base


def record(**over):
    rec, errors = gt.from_csv_row(row(**over))
    assert not errors
    return rec


def errors_of(**over):
    return gt.validate_label(record(**over))[0]


def write_csv(rows) -> Path:
    path = tmp_dir() / "labels.csv"
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=gt.CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return path


# ---------------------------------------------------------------- schema / validator


def test_valid_label_with_coordinates_and_no_provider_id_is_ground_truth():
    rec = record()
    errors, _ = gt.validate_label(rec)
    assert not errors and gt.is_ground_truth(rec, errors)
    assert rec["expected_places"] == [{"name": "Hồ Gươm", "coordinates": {"lat": 21.0285, "lng": 105.8542}}]


def test_field_visit_without_id_or_coordinates_is_valid_but_flagged_unscorable():
    rec = record(expected_coordinates="", evidence_source="field_visit")
    errors, warnings = gt.validate_label(rec)
    assert not errors and any("cannot be scored" in w for w in warnings)


def test_provider_answer_alone_is_not_ground_truth():
    assert any("independent" in e for e in errors_of(evidence_source="provider_response"))
    assert not errors_of(evidence_source="provider_response|operator_confirmed")


def test_labeled_needs_reviewer_date_and_split():
    errs = errors_of(reviewer="", reviewed_at="", dataset_split="")
    assert "labeled label needs dataset_split" in errs and any("reviewer" in e for e in errs)
    assert any("ISO" in e for e in errors_of(reviewed_at="01/10/2026"))
    assert any("future" in e for e in errors_of(reviewed_at="2999-01-01"))


def test_synthetic_rows_can_never_be_labeled_or_verified():
    assert any("synthetic rows" in e for e in errors_of(source_type="synthetic", label_status="verified"))
    rec = record(source_type="synthetic", label_status="synthetic_fixture", evidence_source="synthetic_fixture",
                 reviewer="", reviewed_at="")
    errors, _ = gt.validate_label(rec)
    assert not errors and not gt.is_ground_truth(rec, errors) and gt.is_ground_truth(rec, errors, allow_synthetic=True)


def test_contradictory_labels_within_a_row():
    assert any("contradictory" in e for e in errors_of(expected_action="NOT_FOUND"))
    assert any("contradictory" in e for e in errors_of(expected_action="HANDOFF", expected_place_name="", expected_coordinates="",
                                                       expected_house_number="12"))
    assert any("CONFIRM needs" in e for e in errors_of(expected_place_name="", expected_coordinates=""))
    assert any("outside Vietnam" in e for e in errors_of(expected_coordinates="48.85,2.35"))


def test_clarify_and_multiple_valid_places_are_allowed():
    rec = record(expected_action="CLARIFY", customer_utterance="Đón tôi ở Vincom", address_group="duplicate_name",
                 expected_place_name="Vincom Bà Triệu|Vincom Royal City", expected_coordinates="21.0110,105.8494|21.0030,105.8150")
    errors, _ = gt.validate_label(rec)
    assert not errors and len(rec["expected_places"]) == 2
    assert not errors_of(expected_action="CLARIFY", expected_place_name="", expected_coordinates="")  # not enough info


def test_personal_data_warnings():
    _, warnings = gt.validate_label(record(customer_utterance="Đón anh Nguyễn Văn An, số 0912345678",
                                           notes="CCCD 012345678901, xe 30A-12345"))
    kinds = " ".join(warnings)
    for kind in ("phone", "person_name", "id_number", "license_plate"):
        assert kind in kinds


def test_duplicate_ids_conflicts_and_split_leakage_are_reported():
    recs = [record(case_id="synthetic-1"), record(case_id="synthetic-1"),
            record(case_id="synthetic-2", customer_utterance="Đón tôi ở bờ hồ", expected_action="CLARIFY",
                   expected_place_name="", expected_coordinates=""),
            record(case_id="synthetic-3", customer_utterance="Đón tôi ở bờ hồ"),
            record(case_id="synthetic-4", customer_utterance="Ga Hà Nội", expected_place_name="Ga Hà Nội",
                   expected_coordinates="21.0245,105.8412", dataset_split="holdout"),
            record(case_id="synthetic-5", customer_utterance="ga  hà nội", expected_place_name="Ga Hà Nội",
                   expected_coordinates="21.0245,105.8412")]
    check = gt.check_dataset(recs)
    errs = {r["index"]: r["errors"] for r in check["rows"]}
    assert any("duplicate" in e for e in errs[1])
    assert check["conflicts"] and any("conflicting" in e for e in errs[2] + errs[3])
    assert check["leakage"] and any("leakage" in e for e in errs[4] + errs[5])


# ---------------------------------------------------------------- template / importer / readiness


def test_template_from_audit_cases_leaves_every_label_blank():
    rows = gt.template_rows(ROOT / "eval/address/cases.cli-audit-unlabeled.jsonl")
    assert len(rows) == 75 and len({r["case_id"] for r in rows}) == 75
    for r in rows:
        assert r["label_status"] == "unlabeled"
        assert not any(r[k] for k in ("expected_action", "expected_place_name", "expected_coordinates", "reviewer",
                                      "reviewed_at", "evidence_source", "dataset_split"))


def test_committed_template_matches_generator():
    with open(ROOT / "eval/address/labeling-template.csv", encoding="utf-8", newline="") as handle:
        committed = list(csv.DictReader(handle))
    assert committed == gt.template_rows(ROOT / "eval/address/cases.cli-audit-unlabeled.jsonl")


def test_unfilled_template_has_zero_ground_truth():
    records, _ = gt.read_csv(ROOT / "eval/address/labeling-template.csv")
    report = gt.readiness(records)
    assert report["valid_ground_truth"] == 0 and report["missing_ground_truth"] == 75
    assert report["missing_fields_on_unready_rows"]["expected_action"] == 75 and report["duplicates"] == 0


def test_import_writes_jsonl_and_only_valid_rows_become_eval_cases():
    path = write_csv([row(case_id="synthetic-ok"), row(case_id="synthetic-bad", evidence_source="provider_response"),
                      row(case_id="synthetic-blank", label_status="unlabeled", expected_action="", reviewer="")])
    out = path.parent
    assert gt.main(["import", "--csv", str(path), "--out", str(out / "labels.jsonl"), "--eval-cases", str(out / "cases.jsonl")]) == 0
    assert len(gt.read_jsonl(out / "labels.jsonl")) == 3
    cases, errors = load_cases(out / "cases.jsonl")
    assert not errors and [c.case_id for c in cases] == ["synthetic-ok"] and cases[0].has_ground_truth


def test_import_refuses_real_labels_inside_repository():
    path = write_csv([row(source_type="real_call", consent_scope="internal_eval")])
    with pytest.raises(ValueError, match="outside the repository"):
        gt.main(["import", "--csv", str(path), "--out", str(ROOT / "eval/address/real-labels.jsonl")])
    assert not (ROOT / "eval/address/real-labels.jsonl").exists()


def test_readiness_reports_coverage_gaps_by_group():
    recs = [record(case_id=f"synthetic-{i}", customer_utterance=f"Đón tôi ở điểm {i}") for i in range(3)]
    report = gt.readiness(recs, min_per_group=2)
    assert report["coverage"]["landmark"] == {"development": 3, "holdout": 0}
    assert "landmark" not in report["uncovered_groups"] and "entrance" in report["uncovered_groups"]


# ---------------------------------------------------------------- evaluation readiness (metrics)


def scored(case_id, outcome, address_type="poi", expected="resolve", bot="extracted", **extra):
    return {"case_id": case_id, "split": "development", "address_type": address_type, "expected_outcome": expected,
            "bot_status": bot, "outcome": outcome, "flags": [], **extra}


def test_metrics_exclude_partial_unlabeled_and_report_clarify_and_groups():
    records = [scored("a", "correct_resolution", expected_rank=1),
               scored("b", "false_confident_match", address_type="house_number", expected_rank=2),
               scored("c", "correct_clarification", address_type="chain_branch", expected="clarify", bot="needs_clarification"),
               scored("d", "missing_ground_truth"),
               {**ev.not_evaluated_record(load_cases(ROOT / "eval/address/cases.example.jsonl")[0][0], "budget"), "outcome": "NOT_EVALUATED"}]
    m = ev.compute_metrics(records)
    assert m["with_ground_truth"] == 3 and m["source_recall_at_1"]["denominator"] == 2
    clarify = ev.clarify_report(records)
    assert clarify["expected_clarify"] == 1 and clarify["correct_clarification"]["value"] == 1.0
    groups = ev.group_metrics(records)
    assert groups["house_number"]["false_confident_match_rate"]["numerator"] == 1
    assert groups["duplicate_name"]["with_ground_truth"] == 1 and groups["entrance"]["cases"] == 0


def test_any_of_several_valid_places_matches():
    exp = {"coords": {"lat": 21.0110, "lng": 105.8494}, "alt_coords": [{"lat": 21.0030, "lng": 105.8150}], "tolerance_m": 100}
    assert ev.matches({"coords": {"lat": 21.0030, "lng": 105.8150}}, exp)
    assert not ev.matches({"coords": {"lat": 21.05, "lng": 105.75}}, exp)


def test_imported_synthetic_fixture_runs_end_to_end_on_mock(monkeypatch):
    from src.config import settings
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    path = write_csv([row(case_id="synthetic-e2e", customer_utterance="Hồ Gươm", source_type="synthetic",
                          label_status="synthetic_fixture", evidence_source="synthetic_fixture", reviewer="", reviewed_at="")])
    cases_path = path.parent / "cases.jsonl"
    gt.main(["import", "--csv", str(path), "--out", str(path.parent / "labels.jsonl"),
             "--eval-cases", str(cases_path), "--allow-synthetic"])
    metrics = ev.evaluate(cases_path, path.parent / "run", configure=False)
    assert metrics["meta"]["dataset"]["synthetic_cases"] == 1 and metrics["overall"]["with_ground_truth"] == 1
    assert "by_group" in metrics and "clarify" in metrics


# ---------------------------------------------------------------- resume & cost preflight


def test_estimator_separates_expected_and_conservative_by_fallback_queries():
    cases, _ = load_cases(ROOT / "eval/address/cases.example.jsonl")
    dev = [c for c in cases if c.split == "development"]
    off = ev.estimate_request_budget(dev, verification=False)
    on = ev.estimate_request_budget(dev, verification=True)
    assert off["expected"] == on["expected"] == 30 and off["conservative"] == 30
    assert 30 < on["conservative"] <= 60 and all(r["retry_budget"] == 0 for r in on["per_case"])
    assert ev.estimate_request_budget(dev, stage="graph", verification=False)["conservative"] == 60


def test_dry_run_never_overwrites_an_existing_checkpoint():
    out = tmp_dir()
    original = {"status": "partial", "records": [{"case_id": "x", "evaluation_status": "complete"}]}
    (out / "checkpoint.json").write_text(json.dumps(original), encoding="utf-8")
    ev.evaluate(ROOT / "eval/address/cases.example.jsonl", out, split="development", dry_run=True, configure=False)
    assert json.loads((out / "checkpoint.json").read_text(encoding="utf-8")) == original
    assert (out / "preflight.json").exists()


def test_resume_refuses_checkpoint_from_other_dataset_or_config(monkeypatch):
    from src.config import settings
    out = tmp_dir()
    monkeypatch.setattr(ev, "observe_resolver", lambda case: {"stage": "resolver", "extracted_query": "x", "slot": {},
                        "tool_status": "NOT_FOUND", "retrieved": [], "provider_queries": []})
    cases = ROOT / "eval/address/cases.example.jsonl"
    ev.evaluate(cases, out, split="holdout", configure=False)
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", not settings.ADDRESS_VERIFICATION_ENABLED)
    with pytest.raises(ValueError, match="does not match"):
        ev.evaluate(cases, out, split="holdout", configure=False, resume=True)


def test_partial_case_keeps_its_spent_requests_and_is_not_scored():
    c = load_cases(ROOT / "eval/address/cases.example.jsonl")[0][0]
    events = [{"endpoint": "autocomplete", "status_code": 200}, {"endpoint": "place", "status": "RequestBudgetExceeded"}]
    partial, untouched = ev.not_evaluated_record(c, "budget", events), ev.not_evaluated_record(c, "budget")
    assert partial["evaluation_status"] == "partial" and partial["provider_requests"] == 1
    assert untouched["evaluation_status"] == "not_started" and untouched["provider_requests"] == 0
    assert ev.compute_metrics([partial, untouched])["with_ground_truth"] == 0


def _actual(**over):
    base = {"provider": "vietmap_v4", "dataset_sha256": "a" * 64, "address_verification_enabled": True,
            "environment": "local", "max_requests": 40, "run_id": "address-live-x", "stage": "resolver", "split": "development"}
    base.update(over)
    return base


def _approval(**over):
    base = {**_actual(), "approval_ref": "owner-fixture-1", "approved_by": "fixture-owner", "max_requests": 40}
    base.update(over)
    return base


def test_every_live_run_needs_a_new_single_use_approval(monkeypatch):
    monkeypatch.setattr(ev, "APPROVAL_LEDGER", tmp_dir() / "approvals.jsonl")
    with pytest.raises(ValueError, match="approval-file"):
        ev.claim_approval(None, _actual())
    ev.claim_approval(_approval(), _actual())
    with pytest.raises(ValueError, match="already used"):
        ev.claim_approval(_approval(run_id="address-live-y"), _actual(run_id="address-live-y"))
    with pytest.raises(ValueError, match="run_id"):
        ev.claim_approval(_approval(approval_ref="owner-fixture-2"), _actual())


@pytest.mark.parametrize("field,value", [("provider", "google_places"), ("dataset_sha256", "b" * 64),
                                         ("address_verification_enabled", False), ("environment", "staging-eu"),
                                         ("run_id", "other-run"), ("split", "holdout")])
def test_approval_is_bound_to_provider_dataset_flag_environment_and_run(field, value):
    problems = ev.verify_approval(_approval(), _actual(**{field: value}))
    assert any(field in p for p in problems)


def test_approval_ceiling_cannot_be_raised_and_production_is_refused():
    assert any("exceeds" in p for p in ev.verify_approval(_approval(max_requests=20), _actual(max_requests=21)))
    assert not ev.verify_approval(_approval(max_requests=40), _actual(max_requests=30))  # lowering is fine
    assert any("production" in p for p in ev.verify_approval(_approval(environment="production"), _actual(environment="production")))
    missing = ev.verify_approval({"approval_ref": "x"}, _actual())
    assert {"approval is missing dataset_sha256", "approval is missing run_id", "approval is missing approved_by"} <= set(missing)


def test_live_evaluate_refuses_before_any_provider_call_without_matching_approval(monkeypatch):
    monkeypatch.setenv("PARROTGO_EVAL_ALLOW_LIVE", "1")
    monkeypatch.setenv("VIETMAP_API_KEY", "fixture-not-a-key")
    monkeypatch.setattr(ev, "APPROVAL_LEDGER", tmp_dir() / "approvals.jsonl")
    calls = []
    monkeypatch.setattr(ev, "observe_resolver", lambda case: calls.append(case))
    out = tmp_dir()
    with pytest.raises(ValueError, match="dataset_sha256"):
        ev.evaluate(ROOT / "eval/address/cases.example.jsonl", out, split="holdout", live=True, max_requests=5,
                    configure=False, approval=_approval(run_id=out.name, environment="local", max_requests=5,
                                                        address_verification_enabled=ev.run_fingerprint(
                                                            ROOT / "eval/address/cases.example.jsonl", stage="resolver",
                                                            split="holdout", map_mode="live")["address_verification_enabled"],
                                                        split="holdout"))
    assert calls == [] and not (out / "results.jsonl").exists()


def test_plan_live_dry_run_writes_unsigned_approval_request():
    out = tmp_dir()
    ev.evaluate(ROOT / "eval/address/cases.example.jsonl", out, split="development", dry_run=True, plan_live=True, configure=False)
    request = json.loads((out / "approval_request.json").read_text(encoding="utf-8"))
    assert request["approval_ref"] == "" and request["approved_by"] == "" and request["run_id"] == out.name
    assert request["provider"] == "vietmap_v4" and len(request["dataset_sha256"]) == 64 and request["max_requests"] > 0


# ---------------------------------------------------------------- PR-06E labeling policy


def _review(reviewer, **over):
    return record(reviewer=reviewer, **over)


def test_verified_needs_two_agreeing_reviewers():
    single = gt.check_dataset([record(label_status="verified")])
    assert any("second independent reviewer" in e for e in single["rows"][0]["errors"])
    pair = [_review("reviewer-a", label_status="verified"), _review("reviewer-b", label_status="verified",
                                                                     expected_coordinates="21.0287,105.8545")]
    check = gt.check_dataset(pair)
    assert not any(r["errors"] for r in check["rows"])
    cases = gt.consolidate(pair, check)
    assert len(cases) == 1 and cases[0]["label_status"] == "verified" and cases[0]["reviewers"] == ["reviewer-a", "reviewer-b"]


def test_one_reviewer_is_labeled_not_verified():
    cases = gt.consolidate([record()])
    assert [c["label_status"] for c in cases] == ["labeled"]


@pytest.mark.parametrize("over,reason", [({"expected_action": "CLARIFY", "expected_place_name": "", "expected_coordinates": "",
                                           "notes": "not enough info"}, "expected_action"),
                                         ({"expected_coordinates": "21.0500,105.7800"}, "no common valid place"),
                                         ({"dataset_split": "holdout"}, "dataset_split")])
def test_two_reviewers_disagreeing_is_a_conflict(over, reason):
    check = gt.check_dataset([_review("reviewer-a"), _review("reviewer-b", **over)])
    assert check["reviewer_conflicts"] and reason in check["reviewer_conflicts"][0]["reason"]
    assert all(any("disagree" in e for e in r["errors"]) for r in check["rows"])
    assert gt.consolidate([_review("reviewer-a"), _review("reviewer-b", **over)]) == []


def test_missing_evidence_and_unidentified_place_are_errors():
    assert any("evidence_ref" in e for e in errors_of(evidence_ref=""))
    assert any("evidence_source" in e for e in errors_of(evidence_source=""))
    assert any("place not identified" in e for e in errors_of(expected_place_name="", expected_coordinates=""))
    assert any("expected_place_name" in e for e in errors_of(expected_place_name=""))


def test_confirm_must_keep_the_spoken_house_number():
    errs = errors_of(customer_utterance="12/3A Nguyễn Trãi, Hà Nội", address_group="house_number")
    assert any("expected_house_number" in e and "12/3A" in e for e in errs)
    assert not errors_of(customer_utterance="12/3A Nguyễn Trãi, Hà Nội", address_group="house_number", expected_house_number="12/3A")
    assert gt.spoken_house_number("km 23 quốc lộ 5") is None and gt.spoken_house_number("21.0285, 105.8542") is None


def test_named_entrance_needs_evidence_or_explicit_unverified():
    utter = "cổng cấp cứu Bệnh viện Bạch Mai, Hà Nội"
    assert any("named an entrance" in e for e in errors_of(customer_utterance=utter, address_group="entrance"))
    assert any("entrance evidence" in e for e in errors_of(customer_utterance=utter, address_group="entrance",
                                                           expected_entrance="cổng cấp cứu", evidence_source="business_listing"))
    assert not errors_of(customer_utterance=utter, address_group="entrance", expected_entrance="cổng cấp cứu",
                         evidence_source="street_imagery")
    rec = record(customer_utterance=utter, address_group="entrance", expected_entrance="UNVERIFIED", evidence_source="business_listing")
    assert not gt.validate_label(rec)[0] and "entrance" not in gt.to_eval_case(rec)["expected"]


def test_clarify_not_found_handoff_need_reviewer_notes():
    for action in ("CLARIFY", "NOT_FOUND", "HANDOFF"):
        errs = errors_of(expected_action=action, expected_place_name="", expected_coordinates="", notes="")
        assert any("reviewer_notes" in e for e in errs)


def test_batch_01_selection_is_30_distinct_audit_cases_with_holdout_and_no_answers():
    selection = gt.load_selection(ROOT / "eval/address/batches/batch-01.json")
    audit = {json.loads(l)["case_id"] for l in (ROOT / "eval/address/cases.cli-audit-unlabeled.jsonl").read_text(encoding="utf-8").splitlines()}
    assert len(selection) == 30 and {s["case_id"] for s in selection} <= audit
    assert sum(s["dataset_split"] == "holdout" for s in selection) >= 6
    for group, need in gt.LIVE_GROUPS.items():
        assert sum(s["address_group"] == group for s in selection) >= need
    with open(ROOT / "eval/address/labeling-batch-01.csv", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows == gt.template_rows(ROOT / "eval/address/cases.cli-audit-unlabeled.jsonl", selection)
    report = gt.readiness(gt.read_csv(ROOT / "eval/address/labeling-batch-01.csv")[0])
    assert report["valid_ground_truth"] == 0 and report["live_ready"] is False and report["rows_with_errors"] == 0


def test_live_readiness_turns_green_only_when_every_gate_passes():
    groups = ["poi"] * 6 + ["house_number"] * 6 + ["entrance"] * 6 + ["admin_old"] * 4 + ["duplicate_name"] * 4 + ["landmark"] * 4
    recs = []
    for i, group in enumerate(groups):
        extra = {"expected_entrance": "UNVERIFIED"} if group == "entrance" else {}
        for reviewer in (("reviewer-a", "reviewer-b") if i < 10 else ("reviewer-a",)):
            recs.append(record(case_id=f"synthetic-{i}", customer_utterance=f"Điểm thử {i}", address_group=group,
                               dataset_split="holdout" if i % 5 == 0 else "development", reviewer=reviewer, **extra))
    report = gt.readiness(recs)
    assert report["valid_ground_truth"] == 30 and report["verified_cases"] == 10 and report["live_ready"], report["live_blocking"]
    recs.append(record(case_id="synthetic-pii", customer_utterance="Đón chị Trần Thị Bình, 0912345678"))
    assert not gt.readiness(recs)["live_ready"]
