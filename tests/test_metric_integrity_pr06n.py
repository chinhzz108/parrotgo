"""PR-06N: evaluation metric integrity.

Historical records come from tests/fixtures/eval_history_pr06n.json (copies of three exploratory runs'
results.jsonl). Synthetic observations are marked. No provider is called.
"""

import json
from pathlib import Path

import pytest

from eval.address import evaluate as ev
from eval.address.schema import AddressCase

ROOT = Path(__file__).resolve().parents[1]
HISTORY = json.loads((ROOT / "tests/fixtures/eval_history_pr06n.json").read_text(encoding="utf-8"))
DATASET = {c["case_id"]: c for c in map(json.loads, (ROOT / "reports/pilot-v4/pr-06g/batch-01.ready.locked.jsonl").read_text(encoding="utf-8").splitlines())}
P = {"lat": 21.03235, "lng": 105.8126}


def dataset_case(case_id):
    raw = DATASET[case_id]
    return AddressCase(**{k: v for k, v in raw.items() if k in AddressCase.__dataclass_fields__})


def case(**over):
    base = dict(case_id="syn", utterance="Lotte Center Hà Nội", role="pickup", address_type="poi", difficulty="easy",
                source_type="synthetic", label_status="synthetic_fixture", consent_scope="none_synthetic", split="development",
                expected_outcome="resolve", expected={"coords": P, "tolerance_m": 75, "name_tokens": ["Lotte Center Hà Nội"]})
    base.update(over)
    return AddressCase(**base)


def history(run, case_id):
    return next(r for r in HISTORY["runs"][run]["records"] if r["case_id"] == case_id)


def rescore(run, case_id):
    return ev.rescore_record(dataset_case(case_id), history(run, case_id))


def obs(slot, retrieved=(), queries=("q",), tool="SUCCESS"):
    return {"stage": "resolver", "extracted_query": "q", "slot": slot, "tool_status": tool,
            "retrieved": list(retrieved), "provider_queries": list(queries)}


def provider(name, coords=P, place_id="p1", **extra):
    return {"place_id": place_id, "name": name, "formatted": f"{name}, Hà Nội", "coords": coords, "category": extra.pop("category", None),
            "house_number": extra.pop("house_number", None), "ward": None, "gate_id": None, "source": "provider"}


def resolved_slot(name, coords=P, place_id="p1", **extra):
    return {"status": "extracted", "coords": coords, "formatted": f"{name}, Hà Nội", "address_name": name,
            "place_id": place_id, "components": extra.pop("components", {}), **extra}


# ---------------------------------------------------------------- historical artifacts


def test_lotte_mart_is_not_lotte_center_even_within_28_m():
    record = rescore("exploratory-live-02-development", "cli-building_floor")
    assert record["outcome"] != "correct_resolution"
    assert record["resolution"]["coordinate_match"] is True and record["resolution"]["entity_match"] is False
    assert record["decision"] == "CONFIRM"
    smoke = rescore("exploratory-auth-smoke-01", "cli-building_floor")
    assert smoke["outcome"] != "correct_resolution" and smoke["resolution"]["entity_match"] is False


def test_vincom_tenants_make_the_clarification_not_fully_correct():
    record = rescore("exploratory-live-02-development", "cli-generic_chain")
    assert record["decision"] == "CLARIFY" and record["outcome"] == "clarification_with_invalid_options"
    assert set(record["invalid_options"]) == {"Pedro Vincom Center Bà Triệu", "Mango Vincom Center Bà Triệu"}


def test_fake_address_house_number_is_not_matched_from_the_customers_own_words():
    record = rescore("exploratory-live-02-development", "cli-fake")
    assert record["decision"] == "CONFIRM" and record["outcome"] == "false_confident_match"
    # selected readback says "số 999999…", but the provider's candidate had no house number
    assert record["resolution"]["house_number_match"] is False and record["resolution"]["street_match"] is False


def test_alley_numbers_offered_as_street_house_numbers():
    record = rescore("exploratory-live-02-development", "cli-regional_word")
    assert record["outcome"] == "clarification_with_invalid_options"
    assert set(record["invalid_options"]) == {"12 Phố Tôn Đức Thắng Văn Miếu - Quốc Tử Giám Hà Nội", "5 Phố Tôn Đức Thắng"}


def test_nguyen_hue_out_of_area_is_not_a_clarification():
    record = rescore("exploratory-live-02-development", "cli-ambiguous_city")
    assert record["decision"] == "OUT_OF_AREA" and record["outcome"] == "wrong_rejection"


def test_noi_bai_with_hcmc_rejected_is_not_a_clarification():
    record = rescore("exploratory-live-02-development", "cli-conflict")
    assert record["decision"] == "OUT_OF_AREA" and record["outcome"] == "wrong_rejection"


def test_401_run_records_are_provider_errors_not_outcomes():
    for case_id in ("cli-regional_word", "cli-generic_chain", "cli-building_floor", "cli-fake"):
        record = rescore("exploratory-live-01-development", case_id)
        assert record["outcome"] == "PROVIDER_AUTH_ERROR" and record["decision"] == "PROVIDER_ERROR"
    m = ev.compute_metrics([rescore("exploratory-live-01-development", c) for c in DATASET if DATASET[c]["split"] == "development"])
    assert m["infrastructure_failures"]["PROVIDER_AUTH_ERROR"] == 4 and m["outcomes"].get("correct_clarification", 0) == 0


# ---------------------------------------------------------------- synthetic rules


def test_two_pois_same_coordinates_different_identity():
    c = case()
    rec = ev.score_case(c, obs(resolved_slot("Lotte Mart Hà Nội Center"), [provider("Lotte Mart Hà Nội Center")]))
    assert rec["outcome"] == "false_confident_match" and rec["resolution"]["entity_match"] is False
    rec = ev.score_case(c, obs(resolved_slot("Lotte Center Hà Nội"), [provider("Lotte Center Hà Nội")]))
    assert rec["outcome"] == "correct_resolution" and rec["resolution"]["entity_match"] is True


def test_alias_verified_independently_by_place_id_counts_as_same_entity():
    c = case(utterance="bệnh viện 108", expected={"place_ids": ["bv108"], "name_tokens": ["Bệnh viện Trung ương Quân đội 108"]})
    rec = ev.score_case(c, obs(resolved_slot("BV 108", place_id="bv108"), [provider("BV 108", place_id="bv108")]))
    assert rec["outcome"] == "correct_resolution" and rec["resolution"]["entity_match"] is True
    c2 = case(utterance="bệnh viện 108", expected={"coords": P, "entity_names": ["Bệnh viện Trung ương Quân đội 108", "Bệnh viện 108"]})
    rec = ev.score_case(c2, obs(resolved_slot("Bệnh viện 108"), [provider("Bệnh viện 108")]))
    assert rec["outcome"] == "correct_resolution"


def test_missing_provider_category_is_not_a_category_match():
    c = case(expected={"coords": P, "name_tokens": ["Lotte Center Hà Nội"], "category": "office_tower"})
    rec = ev.score_case(c, obs(resolved_slot("Lotte Center Hà Nội"), [provider("Lotte Center Hà Nội")]))
    assert rec["resolution"]["category_match"] is None and rec.get("category_match") is not True
    assert ev.compute_metrics([rec])["poi_category_mismatch_rate"]["denominator"] == 0


def test_provider_auth_error_is_not_counted():
    rec = ev.provider_error_record(case(), "PROVIDER_AUTH_ERROR", [{"status_code": 401}])
    assert rec["decision"] == "PROVIDER_ERROR"
    m = ev.compute_metrics([rec])
    assert m["with_ground_truth"] == 0 and m["decision_outcomes"] == {"PROVIDER_ERROR": 1}


def test_clarify_with_real_distinguishing_options_is_correct():
    c = case(utterance="Vincom", expected_outcome="clarify", expected={})
    slot = {"status": "needs_clarification", "clarification_kind": "distinguish",
            "candidates": [{"name": "Vincom Center Bà Triệu", "formatted": "Vincom Center Bà Triệu, Hà Nội"},
                           {"name": "Vincom Mega Mall Royal City", "formatted": "Vincom Mega Mall Royal City, Hà Nội"}]}
    rec = ev.score_case(c, obs(slot, tool="AMBIGUOUS"))
    assert rec["decision"] == "CLARIFY" and rec["outcome"] == "correct_clarification" and rec["invalid_options"] == []


def test_clarify_with_wrong_options_is_not_fully_correct():
    c = case(utterance="hẻm 5 ngách 12 phố Tôn Đức Thắng, Hà Nội", expected_outcome="clarify", expected={})
    slot = {"status": "needs_clarification", "clarification_kind": "distinguish",
            "candidates": [{"name": "12 Phố Tôn Đức Thắng"}, {"name": "Phố Tôn Đức Thắng"}]}
    rec = ev.score_case(c, obs(slot, tool="AMBIGUOUS"))
    assert rec["outcome"] == "clarification_with_invalid_options" and rec["invalid_options"] == ["12 Phố Tôn Đức Thắng"]
    m = ev.clarify_report([rec])
    assert m["correct_clarification"]["numerator"] == 0 and m["clarification_with_invalid_options"] == 1


def test_label_without_identity_evidence_is_insufficient_evidence():
    c = case(expected={"coords": P, "tolerance_m": 75})          # coordinates only: no name, no place id
    rec = ev.score_case(c, obs(resolved_slot("Toà nhà X"), [provider("Toà nhà X")]))
    assert rec["outcome"] == "INSUFFICIENT_EVIDENCE" and rec["resolution"]["insufficient_evidence"] is True
    m = ev.compute_metrics([rec])
    assert m["with_ground_truth"] == 0 and m["insufficient_evidence"] == 1


def test_out_of_area_is_still_correct_for_a_reject_label():
    c = case(utterance="Vincom Thủ Đức, TP.HCM", expected_outcome="reject_out_of_area", expected={})
    rec = ev.score_case(c, obs({"status": "needs_clarification", "clarification_kind": "out_of_area"}, tool="NOT_FOUND"))
    assert rec["decision"] == "OUT_OF_AREA" and rec["outcome"] == "correct_rejection"
