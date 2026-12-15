"""PR-06: house-number preservation, candidate verification, AMBIGUOUS handling, POI read-back."""

from unittest.mock import Mock

import pytest

from src.config import settings
from src.core.state import get_initial_booking_slots
from src.services.map_resolver import resolve_address_update
from src.services.vietmap_v4 import resolve


def resolve_text(text, role="pickup"):
    return resolve_address_update({"slot_name": role, "value": text, "metadata": {}}, role, None, get_initial_booking_slots())


def v4(rows, place=None, details=None):
    """Fake Vietmap V4: autocomplete returns `rows`; place returns coords per ref (no network)."""
    calls = []

    def get(endpoint, params):
        calls.append((endpoint, dict(params)))
        if "autocomplete" in endpoint:
            return Mock(status_code=200, json=lambda: rows)
        detail = (details or {}).get(params["refid"], place or {"lat": 21.03, "lng": 105.84})
        return Mock(status_code=200, json=lambda: detail)

    client = Mock(api_key="test")
    client._get_http_client.return_value.get.side_effect = get
    return client, calls


def row(ref, name, ward="Phường Kim Liên", city="Hà Nội", hs_num=None, street=None):
    return {"ref_id": ref, "name": name, "display": f"{name}, {ward}, {city}", "ward": ward, "city": city,
            "hs_num": hs_num, "street": street}


def picked(calls):
    return [p["refid"] for e, p in calls if "place" in e]


# ---- 1. house number / alley preservation ------------------------------------------------

def test_house_number_is_kept_in_provider_query_and_readback():
    result = resolve_text("12 Cầu Giấy, Hà Nội")
    slot = result["slot"]
    assert slot["raw"] == "12 Cầu Giấy, Hà Nội"  # customer words never overwritten
    assert slot["status"] == "extracted" and slot["coords"] == {"lat": 21.0315, "lng": 105.7985}
    assert "12" in slot["formatted"]


def test_multi_level_alley_and_house_number_resolve():
    slot = resolve_text("3 ngách 51/16 Ngọa Long")["slot"]
    assert slot["status"] == "extracted" and slot["coords"] == {"lat": 21.0535, "lng": 105.7382}
    assert slot["raw"] == "3 ngách 51/16 Ngọa Long"


def test_specific_query_first_then_simplified_fallback(monkeypatch):
    from src.services.maps.client import vietmap_client
    seen = []
    original = vietmap_client.resolve_address

    def spy(raw, *args, **kwargs):
        seen.append(raw)
        return original(raw, *args, **kwargs)
    monkeypatch.setattr(vietmap_client, "resolve_address", spy)
    resolve_text("27 Lê Văn Lương")  # no fixture with this number: falls back to the street query
    assert seen[0] == "27 Lê Văn Lương" and "Lê Văn Lương" in seen[1:]


def test_street_match_does_not_verify_house_number():
    client, calls = v4([row("street", "Tràng Tiền", street="Tràng Tiền")])
    out = resolve(client, "15 Tràng Tiền", {})
    assert out["tool_status"] == "SUCCESS"
    assert out.get("house_number_verified") is False


def test_conflicting_house_number_is_not_selected():
    client, calls = v4([row("n17", "17 Tràng Tiền", hs_num="17", street="Tràng Tiền"),
                        row("street", "Tràng Tiền", street="Tràng Tiền")])
    out = resolve(client, "15 Tràng Tiền", {})
    assert picked(calls) == ["street"] and "17" not in str(out.get("formatted"))


# ---- 2. candidate verification instead of provider order --------------------------------

def test_wrong_poi_type_first_is_skipped():
    client, calls = v4([row("pharmacy", "Nhà thuốc Bạch Mai"), row("hospital", "Bệnh viện Bạch Mai")])
    out = resolve(client, "Bệnh viện Bạch Mai", {})
    assert out["tool_status"] == "SUCCESS" and picked(calls) == ["hospital"]


def test_wrong_first_candidate_with_unrelated_name_is_skipped():
    client, calls = v4([row("nail", "Tiệm nail Hồng"), row("station", "Ga Hà Nội", ward="Phường Văn Miếu")])
    out = resolve(client, "Ga Hà Nội", {})
    assert picked(calls) == ["station"]


def test_no_compatible_candidate_is_not_success():
    client, calls = v4([row("nail", "Tiệm nail Việt"), row("food", "Nhà hàng Đức Anh")])
    out = resolve(client, "Bệnh viện Việt Đức", {})
    assert out["tool_status"] != "SUCCESS" and picked(calls) == []


def test_two_same_name_pois_ask_to_distinguish():
    client, calls = v4([row("bt", "Vincom Center", ward="Phường Hai Bà Trưng"),
                        row("nct", "Vincom Center", ward="Phường Láng")])
    out = resolve(client, "Vincom Center", {})
    assert out["tool_status"] == "AMBIGUOUS" and out["clarification_kind"] == "distinguish"
    assert [c["ref_id"] for c in out["candidates"]] == ["bt", "nct"] and picked(calls) == []


def test_extra_evidence_disambiguates_namesakes():
    client, calls = v4([row("bt", "Vincom Center", ward="Phường Hai Bà Trưng"),
                        row("nct", "Vincom Center", ward="Phường Láng")])
    out = resolve(client, "Vincom Center Láng", {})
    assert out["tool_status"] == "SUCCESS" and picked(calls) == ["nct"]


def test_hospital_with_several_gates_keeps_gate_unverified():
    slot = resolve_text("cổng cấp cứu Bệnh viện E", role="destination")["slot"]
    assert "Bệnh viện E" in slot["formatted"]
    assert "cổng cấp cứu" in (slot.get("note") or "") and "chưa xác minh" in slot["note"]
    assert not slot.get("gate_id") and not slot.get("gate_resolved")


def test_flag_off_keeps_legacy_first_candidate(monkeypatch):
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", False)
    # No exact name match: the legacy path takes the provider's first candidate without verification.
    client, calls = v4([row("pharmacy", "Nhà thuốc Bạch Mai"), row("hospital", "Bệnh viện Bạch Mai")])
    resolve(client, "Bạch Mai", {})
    assert picked(calls) == ["pharmacy"]
    # PR-08C: main (37dc65a) made an exact provider name match win on the legacy path too.
    client, calls = v4([row("pharmacy", "Nhà thuốc Bạch Mai"), row("hospital", "Bệnh viện Bạch Mai")])
    resolve(client, "Bệnh viện Bạch Mai", {})
    assert picked(calls) == ["hospital"]


# ---- 3. AMBIGUOUS is never auto-converted to SUCCESS ------------------------------------

def test_legacy_ambiguous_campuses_are_not_auto_selected():
    slot = resolve_text("Đại học Thương Mại")["slot"]
    assert slot["status"] == "needs_clarification" and slot["clarification_kind"] == "distinguish"
    assert len(slot["candidates"]) == 2


def test_distinguish_question_names_only_known_candidates():
    from src.services.templates import render_template_by_action
    slots = get_initial_booking_slots()
    slots["pickup"] = resolve_text("Đại học Thương Mại")["slot"]
    text = render_template_by_action({"action_type": "clarify_address", "target_slots": ["pickup"], "metadata": {"type": "distinguish"}}, slots)
    assert "?" in text and text.count("?") == 1
    names = " ".join(str(c.get("name") or c.get("formatted")) for c in slots["pickup"]["candidates"])
    for word in ("Cơ sở 3", "Hồ Tùng Mậu 99"):
        assert word not in text and word not in names


# ---- 4. POI name read-back ---------------------------------------------------------------

def test_poi_name_kept_in_readback():
    slot = resolve_text("Bệnh viện 108", role="destination")["slot"]
    assert "108" in slot["formatted"] and "Bệnh viện" in slot["formatted"]


def test_station_name_kept_in_readback():
    slot = resolve_text("Ga Hà Nội")["slot"]
    assert "Ga Hà Nội" in slot["formatted"]


# ---- regressions that must keep passing --------------------------------------------------

def test_provider_empty_result_is_not_found():
    client, calls = v4([])
    assert resolve(client, "Không có gì", {})["tool_status"] == "NOT_FOUND"


def test_provider_http_error_is_api_error():
    client = Mock(api_key="test")
    client._get_http_client.return_value.get.side_effect = ValueError("map_http_error")
    assert resolve(client, "Bệnh viện Bạch Mai", {})["tool_status"] == "API_ERROR"


def test_provider_timeout_becomes_api_error_at_map_node(monkeypatch):
    from src.core.nodes.map_service import map_service_node
    from src.core.state import create_initial_state
    from src.services.maps.client import vietmap_client

    def slow(*args, **kwargs):
        raise TimeoutError("Turn budget exhausted")
    monkeypatch.setattr(vietmap_client, "resolve_address", slow)
    state = create_initial_state("s", "0", "x", "2026-10-16T02:00:00+07:00")
    state["turn_extracted_slots"] = [{"slot_name": "pickup", "value": "Bệnh viện Bạch Mai", "metadata": {}}]
    out = map_service_node(state)
    assert out["tool_status"] == "API_ERROR"
    assert out["map_service_result"]["addresses"]["pickup"]["status"] == "needs_clarification"


def test_old_administrative_address_is_not_a_confident_poi():
    slot = resolve_text("phường Hàng Trống, quận Hoàn Kiếm, Hà Nội")["slot"]
    assert slot["status"] != "extracted"


# ---- graph-level: mid-call change and handoff for an unverifiable address -----------------

def runner(tmp_name):
    import uuid
    from pathlib import Path
    from src.cli.runner import SessionRunner
    root = Path(__file__).resolve().parents[1] / ".tmp" / "address-reliability" / uuid.uuid4().hex
    root.mkdir(parents=True)
    r = SessionRunner(phone="0900000001", name="Khách thử", db_path=str(root / f"{tmp_name}.sqlite3"))
    r.start_new_session()
    return r


def test_changing_pickup_mid_call_reconfirms_and_books_nothing():
    r = runner("change")
    r.handle_turn("Đón tôi ở Bệnh viện 108")
    r.handle_turn("đúng rồi")
    assert r.voice_snapshot()["booking_slots"]["pickup"]["status"] == "confirmed"
    reply = r.handle_turn("à đổi điểm đón sang Ga Hà Nội")
    state = r.voice_snapshot()
    pickup = state["booking_slots"]["pickup"]
    assert "Ga Hà Nội" in reply and pickup["requires_confirmation"] and pickup["status"] == "extracted"
    assert state["booking_status"] == "collecting" and not state.get("booking_id")


def test_unverifiable_address_offers_existing_handoff_flow():
    r = runner("handoff")
    for _ in range(settings.ADDRESS_MAX_CLARIFY_ROUNDS - 1):
        r.handle_turn("Đón tôi ở số 999999 đường Không Tồn Tại XYZ")
        assert not r.voice_snapshot()["awaiting_support_choice"]
    offer = r.handle_turn("Đón tôi ở số 999999 đường Không Tồn Tại XYZ")
    assert r.voice_snapshot()["awaiting_support_choice"] and "tổng đài viên" in offer
    r.handle_turn("cho tôi gặp tổng đài viên")
    state = r.voice_snapshot()
    assert state["booking_status"] == "operator_required" and not state.get("booking_id")


def test_numbered_street_readback_is_not_reduced_to_a_bare_number():
    slot = resolve_text("12 Cầu Giấy, Hà Nội")["slot"]
    assert slot["formatted"].startswith("12 Cầu Giấy")
