"""PR-05: tests for the address evaluation framework itself (not for address quality)."""

import json
import uuid
from pathlib import Path

import pytest
from concurrent.futures import ThreadPoolExecutor

from eval.address import evaluate as ev
from eval.address.schema import AddressCase, load_cases, select_tuning_cases, validate_case

ROOT = Path(__file__).resolve().parents[1]
P = {"lat": 21.0285, "lng": 105.8542}
FAR = {"lat": 21.0504, "lng": 105.7876}


def case(**over):
    base = dict(case_id="c1", utterance="Đón tôi ở Hồ Gươm", role="pickup", address_type="poi", difficulty="easy",
                source_type="synthetic", label_status="synthetic_fixture", consent_scope="none_synthetic", split="development",
                expected_outcome="resolve", expected={"coords": P, "tolerance_m": 100, "name_tokens": ["Hồ Gươm"]})
    base.update(over)
    return AddressCase(**base)


def obs(slot=None, retrieved=(), queries=("Hồ Gươm",), stage="resolver", extracted="Hồ Gươm", tool="SUCCESS"):
    return {"stage": stage, "extracted_query": extracted, "slot": slot or {"status": "needs_clarification"},
            "tool_status": tool, "retrieved": list(retrieved), "provider_queries": list(queries)}


def cand(coords=P, place_id=None, **extra):
    return {"place_id": place_id, "name": extra.pop("name", "Hồ Gươm"), "formatted": extra.pop("formatted", "Hồ Gươm, Hà Nội"),
            "coords": coords, "category": extra.pop("category", None), "house_number": None, "ward": extra.pop("ward", None),
            "gate_id": extra.pop("gate_id", None), "source": "provider"}


def resolved(coords=P, **extra):
    return {"status": "extracted", "coords": coords, "formatted": extra.pop("formatted", "Hồ Gươm, Hà Nội"),
            "address_name": extra.pop("address_name", "Hồ Gươm"), "components": extra.pop("components", {}), **extra}


def write_jsonl(rows):
    path = ROOT / ".tmp" / "address-eval-tests" / f"{uuid.uuid4().hex}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return path


def raw(**over):
    c = case(**over)
    return {k: getattr(c, k) for k in c.__dataclass_fields__ if getattr(c, k) is not None}


def test_missing_ground_truth_is_counted_not_scored():
    # 1
    rec = ev.score_case(case(label_status="unlabeled", source_type="cli_audit_input"), obs(slot=resolved()))
    assert rec["outcome"] == "missing_ground_truth"
    metrics = ev.compute_metrics([rec])
    assert metrics["missing_ground_truth"] == 1 and metrics["with_ground_truth"] == 0
    assert metrics["source_recall_at_1"]["value"] is None  # no fabricated number


def test_duplicate_case_id_and_invalid_rows_are_rejected():
    # 2
    path = write_jsonl([raw(), raw(), {"case_id": "bad"}])
    cases, errors = load_cases(path)
    assert [c.case_id for c in cases] == ["c1"]
    assert any("duplicate case_id" in e for e in errors) and any("missing utterance" in e for e in errors)


def test_empty_candidate_list_is_retrieval_miss():
    # 3
    rec = ev.score_case(case(), obs(retrieved=[]))
    assert rec["outcome"] == "retrieval_miss" and rec["expected_rank"] is None
    assert ev.compute_metrics([rec])["source_recall_at_5"] == {"value": 0.0, "numerator": 0, "denominator": 1}


def test_wrong_poi_category_is_measured_separately():
    # 4
    c = case(expected={"coords": P, "tolerance_m": 100, "category": "hospital", "name_tokens": ["Hồ Gươm"]})   # PR-06N: identity needs a name/id
    rec = ev.score_case(c, obs(slot=resolved(category="restaurant"), retrieved=[cand()]))
    assert rec["outcome"] == "correct_resolution" and rec["category_match"] is False
    assert ev.compute_metrics([rec])["poi_category_mismatch_rate"]["value"] == 1.0


def test_same_place_different_provider_id_matches_by_location():
    # 5
    c = case(expected={"place_ids": ["catalog:ho_guom"], "coords": P, "tolerance_m": 100, "name_tokens": ["Hồ Gươm"]})   # PR-06N: identity by name
    rec = ev.score_case(c, obs(slot=resolved(place_id="vmg:XYZ", coords={"lat": 21.0287, "lng": 105.8540}),
                               retrieved=[cand(place_id="vmg:XYZ", coords={"lat": 21.0287, "lng": 105.8540})]))
    assert rec["outcome"] == "correct_resolution" and rec["expected_rank"] == 1


def test_multiple_gates_of_one_poi_score_identity_and_entrance_separately():
    # 6
    c = case(expected={"coords": P, "tolerance_m": 1500, "entrance": {"gate_id": "gate_emergency"}, "name_tokens": ["Hồ Gươm"]})
    wrong_gate = ev.score_case(c, obs(slot=resolved(gate_id="gate_main"), retrieved=[cand()]))
    # PR-06N (stricter): identity and entrance are still scored separately, but a required gate that the
    # resolver claims wrongly makes the resolution wrong; it was "correct_resolution" before PR-06N.
    assert wrong_gate["resolution"]["entity_match"] is True and wrong_gate["entrance_match"] is False
    assert wrong_gate["outcome"] == "false_confident_match" and "entrance_mismatch" in wrong_gate["flags"]
    no_gate = ev.score_case(c, obs(slot=resolved(), retrieved=[cand()]))
    assert no_gate["entrance_match"] is None
    m = ev.compute_metrics([wrong_gate, no_gate])["entrance_mismatch_rate"]
    assert (m["numerator"], m["denominator"], m["not_evaluable"]) == (1, 1, 1)


def test_same_name_places_do_not_match_by_name():
    # 7: a confident pick of a namesake elsewhere is a false confident match, not a hit.
    rec = ev.score_case(case(), obs(slot=resolved(coords=FAR), retrieved=[cand(coords=FAR), cand()]))
    assert rec["outcome"] == "false_confident_match" and "ranking_error" in rec["flags"] and rec["expected_rank"] == 2


def test_old_and_new_administrative_addresses():
    # 8: administrative units are not POIs; the ward must be among the legal successors.
    c = case(address_type="admin_old", expected_outcome="resolve", expected={"admin_units": ["Phường Hoàn Kiếm"]})
    ok = ev.score_case(c, obs(slot=resolved(components={"ward": "Phường Hoàn Kiếm"})))
    bad = ev.score_case(c, obs(slot=resolved(components={"ward": "Phường Cửa Nam"})))
    asked = ev.score_case(case(address_type="admin_old", expected_outcome="clarify", expected={"admin_units": ["Phường Hoàn Kiếm"]}), obs())
    assert (ok["outcome"], bad["outcome"], asked["outcome"]) == ("admin_unit_correct", "false_confident_match", "correct_clarification")
    assert ev.compute_metrics([ok, bad])["source_recall_at_1"]["denominator"] == 0  # excluded from POI recall


def test_necessary_clarification_is_not_penalised():
    # 9
    rec = ev.score_case(case(expected_outcome="clarify", expected={}), obs(retrieved=[cand(), cand(coords=FAR)]))
    assert rec["outcome"] == "correct_clarification"
    assert ev.compute_metrics([rec])["unnecessary_clarification_rate"]["numerator"] == 0
    needless = ev.score_case(case(), obs(slot={"status": "needs_clarification", "clarification_kind": "need_place"}, retrieved=[cand()]))
    assert needless["outcome"] == "unnecessary_clarification"


def test_provider_not_found_is_not_correct_clarification():
    rec = ev.score_case(case(expected_outcome="clarify", expected={}),
                        obs(slot={"status": "needs_clarification", "clarification_kind": "not_found"},
                            tool="NOT_FOUND"))
    assert rec["decision"] == "NOT_FOUND"
    assert rec["outcome"] == "wrong_rejection"


def test_returned_wrong_entity_is_not_retrieval_miss():
    wrong = cand(coords=FAR, name="Lotte Mart Hà Nội")
    rec = ev.score_case(case(), obs(slot=resolved(coords=FAR, address_name="Lotte Mart Hà Nội"),
                                    retrieved=[wrong]))
    assert rec["outcome"] == "false_confident_match"
    assert "wrong_candidate_proposed" in rec["flags"]
    assert "retrieval_miss" not in rec["flags"]


def test_wrong_confirmation_with_high_rank_score_is_false_confident():
    # 10: a provider score is not a probability; correctness is judged against ground truth only.
    wrong = cand(coords=FAR)
    wrong["score"] = 0.99
    rec = ev.score_case(case(), obs(slot=resolved(coords=FAR, rank_score=0.99), retrieved=[wrong]))
    assert rec["outcome"] == "false_confident_match"
    assert ev.compute_metrics([rec])["false_confident_match_rate"] == {"value": 1.0, "numerator": 1, "denominator": 1}


def test_holdout_cannot_be_used_for_tuning_and_is_reported_separately():
    # 11
    dev, hold = case(case_id="d"), case(case_id="h", split="holdout")
    with pytest.raises(ValueError, match="Holdout"):
        select_tuning_cases([dev, hold])
    assert select_tuning_cases([dev]) == [dev]
    records = [dict(ev.score_case(dev, obs(slot=resolved(), retrieved=[cand()]))),
               dict(ev.score_case(hold, obs(retrieved=[])))]
    by_split = {s: ev.compute_metrics([r for r in records if r["split"] == s]) for s in ("development", "holdout")}
    assert by_split["development"]["source_recall_at_1"]["value"] == 1.0
    assert by_split["holdout"]["source_recall_at_1"]["value"] == 0.0


def test_eval_never_writes_outside_tmp_and_live_is_opt_in(monkeypatch):
    # 12
    with pytest.raises(ValueError, match="under"):
        ev.output_dir(ROOT / "data" / "eval-should-not-exist")
    assert not (ROOT / "data" / "eval-should-not-exist").exists()
    out = ev.output_dir(ROOT / ".tmp" / "address-eval-tests" / uuid.uuid4().hex)
    monkeypatch.delenv("PARROTGO_EVAL_ALLOW_LIVE", raising=False)
    with pytest.raises(ValueError, match="paid API"):
        ev.configure_environment(out, live=True)
    from src.config import settings
    monkeypatch.setattr(settings, "PERSISTENT_DB_PATH", str(ROOT / "data" / "parrotgo.db"))
    with pytest.raises(ValueError, match="non-temporary"):
        ev.assert_safe_settings(out)


def test_production_compatible_verification_default_is_off(monkeypatch):
    monkeypatch.delenv("ADDRESS_VERIFICATION_ENABLED", raising=False)
    from src.config import Settings
    assert Settings().ADDRESS_VERIFICATION_ENABLED is False


def test_live_requires_explicit_request_ceiling(monkeypatch):
    monkeypatch.setenv("PARROTGO_EVAL_ALLOW_LIVE", "1")
    monkeypatch.setenv("VIETMAP_API_KEY", "test-key")
    with pytest.raises(ValueError, match="max_requests"):
        ev.evaluate(ROOT / "eval/address/cases.example.jsonl", ROOT / ".tmp/address-eval-tests/live-guard", live=True, configure=False)


def test_request_budget_stops_before_overage():
    budget = ev.RequestBudget(1)
    budget.reserve()
    with pytest.raises(ev.RequestBudgetExceeded):
        budget.reserve()


def test_request_budget_is_atomic_under_concurrency():
    budget = ev.RequestBudget(20)
    def reserve():
        try:
            budget.reserve()
            return True
        except ev.RequestBudgetExceeded:
            return False
    with ThreadPoolExecutor(max_workers=40) as pool:
        results = list(pool.map(lambda _: reserve(), range(40)))
    assert sum(results) == 20 and budget.actual == 20


@pytest.mark.parametrize("failure", [TimeoutError("timeout"), RuntimeError("rate_limit")])
def test_request_budget_counts_failed_attempts_and_does_not_retry_implicitly(failure):
    budget = ev.RequestBudget(2)
    budget.reserve()
    budget.record({"endpoint": "autocomplete", "status": type(failure).__name__, "latency_ms": 1.0})
    budget.reserve()
    assert budget.actual == 2 and len(budget.events) == 1


def test_preflight_estimator_is_network_free():
    cases, errors = load_cases(ROOT / "eval/address/cases.example.jsonl")
    estimate = ev.estimate_request_budget([c for c in cases if c.split == "development"])
    assert not errors and estimate["cases"] == 15 and estimate["expected"] == 30


def test_dry_run_writes_estimate_without_provider_call(tmp_path, monkeypatch):
    out = ROOT / ".tmp" / "address-eval-tests" / uuid.uuid4().hex
    metrics = ev.evaluate(ROOT / "eval/address/cases.example.jsonl", out, split="development", dry_run=True)
    assert metrics["meta"]["dry_run"] is True
    checkpoint = json.loads((out / "checkpoint.json").read_text(encoding="utf-8"))
    assert checkpoint["estimate"]["expected"] == 30 and not (out / "results.jsonl").exists()


def test_not_evaluated_cases_are_excluded_from_metrics():
    c = case()
    record = ev.not_evaluated_record(c, "budget exhausted")
    metrics = ev.compute_metrics([record])
    assert metrics["cases"] == 1 and metrics["with_ground_truth"] == 0
    assert metrics["outcomes"] == {"NOT_EVALUATED": 1}


def test_resume_reuses_completed_case_without_observing_again(monkeypatch):
    path = write_jsonl([raw(case_id="resume-1", address_phrase="Hồ Gươm")])
    out = ROOT / ".tmp" / "address-eval-tests" / uuid.uuid4().hex
    observed = {"n": 0}
    def fake_observe(case):
        observed["n"] += 1
        return obs(slot=resolved(), retrieved=[cand()])
    monkeypatch.setattr(ev, "observe_resolver", fake_observe)
    ev.evaluate(path, out, configure=False)
    ev.evaluate(path, out, configure=False, resume=True)
    assert observed["n"] == 1


def test_ai_assisted_review_never_promotes_verified_status():
    from eval.address.exploratory import review_csv
    rows = review_csv(ROOT / "eval/address/labeling-batch-01.filled.csv")
    assert len(rows) == 30
    assert all(r["original_label_status"].startswith("ai_") for r in rows)
    assert all(r["exploratory_status"] in {"READY_EXPLORATORY", "NEEDS_EVIDENCE", "AMBIGUOUS", "INVALID"} for r in rows)


@pytest.mark.parametrize("status,expected", [(401, "PROVIDER_AUTH_ERROR"), (403, "PROVIDER_AUTH_ERROR"),
                                              (429, "PROVIDER_RATE_LIMIT"), (500, "PROVIDER_SERVER_ERROR")])
def test_provider_http_failures_are_infrastructure_not_business_outcomes(status, expected):
    from eval.address.evaluate import classify_provider_events
    assert classify_provider_events([{"endpoint": "autocomplete", "status_code": status}]) == expected


def test_provider_failure_is_excluded_from_accuracy_and_recorded_separately():
    from eval.address.evaluate import compute_metrics, provider_error_record
    failure = provider_error_record(case(), "PROVIDER_AUTH_ERROR", [{"status_code": 401, "latency_ms": 4}])
    metrics = compute_metrics([failure])
    assert metrics["with_ground_truth"] == 0
    assert metrics["infrastructure_failures"]["PROVIDER_AUTH_ERROR"] == 1
    assert metrics["outcomes"] == {"PROVIDER_AUTH_ERROR": 1}


@pytest.mark.parametrize("event,expected", [({"status": "TimeoutError"}, "PROVIDER_TIMEOUT"),
                                              ({"status": "ConnectError"}, "NETWORK_ERROR")])
def test_timeout_and_network_events_are_not_business_outcomes(event, expected):
    from eval.address.evaluate import classify_provider_events
    assert classify_provider_events([event]) == expected


def test_detector_flags_a_query_that_dropped_the_house_number():
    c = case(utterance="Đón tôi ở 12 Cầu Giấy, Hà Nội", address_type="house_number",
             expected={"coords": P, "tolerance_m": 60, "house_number": "12"})
    rec = ev.score_case(c, obs(queries=("Cầu Giấy, Hà Nội",), extracted="Cầu Giấy, Hà Nội"))
    assert "query_dropped_house_number" in rec["flags"]
    kept = ev.score_case(c, obs(queries=("12 Cầu Giấy, Hà Nội",), extracted="12 Cầu Giấy, Hà Nội"))
    assert "query_dropped_house_number" not in kept["flags"]


def test_resolver_stage_end_to_end_on_mock_providers(monkeypatch):
    # Integration: runs the real resolver in mock mode and writes only under .tmp/.
    # PR-08C: main (37dc65a) searches the raw text first, so even the legacy path (PR-06 flag off) now keeps the
    # house number; the detector itself is covered by test_detector_flags_a_query_that_dropped_the_house_number.
    from src.config import settings
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", False)
    path = write_jsonl([raw(case_id="r1", address_phrase="Hồ Gươm"), raw(case_id="r2", address_phrase="12 Cầu Giấy, Hà Nội",
                        expected={"coords": {"lat": 21.0315, "lng": 105.7985}, "tolerance_m": 60, "house_number": "12"})])
    out = ROOT / ".tmp" / "address-eval-tests" / uuid.uuid4().hex
    metrics = ev.evaluate(path, out, configure=False)
    results = {json.loads(l)["case_id"]: json.loads(l) for l in (out / "results.jsonl").read_text(encoding="utf-8").splitlines()}
    assert results["r1"]["expected_rank"] == 1
    assert any("12" in q for q in results["r2"]["provider_queries"])
    assert "query_dropped_house_number" not in results["r2"]["flags"] and results["r2"]["outcome"] != "retrieval_miss"
    assert metrics["meta"]["dataset"]["synthetic_cases"] == 2 and metrics["meta"]["git"]["commit"]
    assert not list(out.glob("*.sqlite3"))  # resolver stage touches no booking DB


def test_schema_rejects_personal_data_and_fake_verified_synthetic():
    assert any("personal data" in e for e in validate_case(raw(utterance="gọi 0912345678 nhé")))
    assert any("synthetic" in e for e in validate_case(raw(label_status="verified", reviewer="x", reviewed_at="2026-10-16")))
    assert any("consent" in e for e in validate_case(raw(source_type="real_call", label_status="labeled", reviewer="x",
                                                          reviewed_at="2026-10-16", consent_scope="none_synthetic")))


def test_resolver_stage_detects_fixed_house_number_query():
    path = write_jsonl([raw(case_id="r2", address_phrase="12 Cầu Giấy, Hà Nội",
                            expected={"coords": {"lat": 21.0315, "lng": 105.7985}, "tolerance_m": 60, "house_number": "12",
                                      "name_tokens": ["12", "cau giay"]})])   # PR-06N: identity needs a name/id
    out = ROOT / ".tmp" / "address-eval-tests" / uuid.uuid4().hex
    ev.evaluate(path, out, configure=False)
    result = json.loads((out / "results.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert result["outcome"] == "correct_resolution" and "query_dropped_house_number" not in result["flags"]
