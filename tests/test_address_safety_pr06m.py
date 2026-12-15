"""PR-06M: address verification safety.

Live cases replay the provider responses recorded by run exploratory-live-02-development
(tests/fixtures/vietmap_live_replay_pr06l.json). No network: the Vietmap HTTP client is a fake that
answers only from that file (or from inline synthetic rows, marked as such). Placeholder key.
"""

import copy
import json
from pathlib import Path

import pytest

from src.config import settings

ROOT = Path(__file__).resolve().parents[1]
REPLAY = json.loads((ROOT / "tests/fixtures/vietmap_live_replay_pr06l.json").read_text(encoding="utf-8"))
KEY = "placeholderKEY0123456789abcdef"
SYNTHETIC_POINT = {"lat": 21.0285, "lng": 105.8542}   # used only for Place lookups the live run never made


class ReplayHttp:
    def __init__(self, autocomplete, place):
        self.autocomplete, self.place, self.calls, self.is_closed = autocomplete, place, [], False

    def get(self, url, params=None, **kwargs):
        assert url.startswith("https://maps.vietmap.vn/api/") and params["apikey"] == KEY
        endpoint = "autocomplete" if "autocomplete" in url else "place"
        key = params.get("text") if endpoint == "autocomplete" else params.get("refid")
        self.calls.append((endpoint, key))
        if endpoint == "autocomplete":
            body = copy.deepcopy(self.autocomplete.get(key, []))
        else:
            body = copy.deepcopy(self.place.get(key) or {**SYNTHETIC_POINT, "display": "SYNTHETIC", "city": "Thành phố Hà Nội"})

        class Resp:
            status_code = 200
            text = json.dumps(body, ensure_ascii=False)

            def json(self_inner):
                return body
        return Resp()


@pytest.fixture
def live(monkeypatch):
    """Resolver against a replay/synthetic Vietmap; returns a setter for the responses."""
    from src.services.maps.client import vietmap_client
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    monkeypatch.setattr(settings, "MAP_CACHE_TTL_SECONDS", 0)
    monkeypatch.setattr(vietmap_client, "mode", "live")
    monkeypatch.setattr(vietmap_client, "api_key", KEY)
    state = {}

    def use(autocomplete=None, place=None):
        http = ReplayHttp(autocomplete if autocomplete is not None else REPLAY["autocomplete"],
                          place if place is not None else REPLAY["place"])
        monkeypatch.setattr(vietmap_client, "_get_http_client", lambda: http)
        state["http"] = http
        return http
    use()
    return use


@pytest.fixture
def catalog(monkeypatch):
    """The real snapshot catalogue in an isolated cache (the live run hydrated the same file)."""
    from src.db.in_memory_cache import GeoCache
    from src.services import map_resolver
    cache = GeoCache()
    assert cache.hydrate_snapshot(ROOT / "data/snapshot_places.json")
    monkeypatch.setattr(map_resolver, "geo_cache", cache)
    return cache


def resolve(raw, role="pickup"):
    from src.core.state import get_initial_booking_slots
    from src.services.map_resolver import resolve_address_update
    return resolve_address_update(update={"slot_name": role, "value": raw, "metadata": {}}, target=role,
                                  session_city=None, existing_slots=get_initial_booking_slots(), crm_profile=None)


def verification(slot):
    entries = [e for e in slot.get("resolution_provenance") or [] if isinstance(e, dict) and "verification" in e]
    return entries[-1] if entries else {}


def confirmed_copy(slot):
    """What the slot would look like if the customer said 'đúng' to whatever was read back."""
    s = copy.deepcopy(slot)
    s.update(status="confirmed", requires_confirmation=False, needs_pickup_detail=False)
    return s


def row(name, display=None, ref="r", **extra):
    return {"ref_id": ref, "name": name, "display": display or f"{name}, Phường Cầu Giấy, Thành phố Hà Nội",
            "city": "Thành phố Hà Nội", "ward": "Phường Cầu Giấy", **extra}


PLACE = {"lat": 21.0315, "lng": 105.7985, "display": "Hà Nội", "city": "Thành phố Hà Nội"}


# ---------------------------------------------------------------- 1-4: live artifact replays


def test_1_cli_fake_is_not_confirmed_and_never_read_back_as_real(live):
    out = resolve("số 999999 đường Không Tồn Tại XYZ, Hà Nội")
    slot = out["slot"]
    assert out["tool_status"] != "SUCCESS" and slot["status"] == "needs_clarification"
    assert "999999" not in (slot.get("formatted") or "") and not slot.get("address_name")
    assert verification(slot).get("verification") in {"rejected", "unverified"}
    assert not confirmed_ready(slot)


def test_2_lotte_mart_is_not_the_requested_lotte_center(live):
    slot = resolve("tầng 30 tòa Lotte Center, 54 Liễu Giai, Hà Nội")["slot"]
    assert slot["status"] == "needs_clarification" and slot["clarification_kind"] == "unverified_detail"
    assert not slot.get("address_name") and not slot.get("formatted")
    v = verification(slot)
    assert v["verification"] == "unverified" and v["reason"] == "entity" and "Lotte Mart" in v["returned_entity"]
    assert not confirmed_ready(slot)


def test_3_alley_numbers_are_not_offered_as_street_house_numbers(live):
    slot = resolve("hẻm 5 ngách 12 phố Tôn Đức Thắng, Hà Nội")["slot"]
    offered = " ".join(str(c.get("name") or c.get("formatted")) for c in slot.get("candidates") or [])
    assert "12 Phố Tôn Đức Thắng" not in offered and "5 Phố Tôn Đức Thắng" not in offered
    assert slot["status"] == "needs_clarification" and slot["raw"] == "hẻm 5 ngách 12 phố Tôn Đức Thắng, Hà Nội"
    assert verification(slot).get("verification") in {"unverified", "rejected"}
    assert not confirmed_ready(slot)


def test_4_generic_chain_asks_between_branches_not_tenants(live, catalog):
    http = live()
    slot = resolve("Vincom")["slot"]
    names = [c.get("name") for c in slot.get("candidates") or []]
    assert slot["status"] == "needs_clarification" and slot["clarification_kind"] == "distinguish"
    assert len(names) >= 2 and not any(n and ("Pedro" in n or "Mango" in n) for n in names)
    assert {"Vincom Center Bà Triệu", "Vincom Mega Mall Royal City"} <= set(names)
    assert http.calls == []                     # branches come from the catalogue; nothing guessed


# ---------------------------------------------------------------- 5-6: clarification policy


def test_5_street_named_after_a_city_is_not_out_of_area(live):
    http = live(autocomplete={"đường Nguyễn Huệ": [   # SYNTHETIC rows
        row("Đường Nguyễn Huệ", "Đường Nguyễn Huệ, Phường Hoa Lư, Tỉnh Ninh Bình", ref="nh-nb", city="Tỉnh Ninh Bình", ward="Phường Hoa Lư"),
        row("Phố Nguyễn Huệ", "Phố Nguyễn Huệ, Phường Hoàn Kiếm, Thành phố Hà Nội", ref="nh-hn", ward="Phường Hoàn Kiếm")]})
    slot = resolve("đường Nguyễn Huệ")["slot"]
    assert http.calls and http.calls[0] == ("autocomplete", "đường Nguyễn Huệ")
    assert slot["clarification_kind"] != "out_of_area" and slot["status"] == "needs_clarification"


def test_6_conflicting_city_for_known_place_asks_instead_of_rejecting(live):
    live(autocomplete={"sân bay Nội Bài": [row("Sân bay Quốc tế Nội Bài", "Sân bay Quốc tế Nội Bài, Xã Phú Minh, Thành phố Hà Nội",
                                                ref="nb", ward="Xã Phú Minh")]},     # SYNTHETIC row
         place={"nb": {"lat": 21.2187, "lng": 105.8042, "display": "Sân bay Quốc tế Nội Bài, Xã Phú Minh, Thành phố Hà Nội",
                       "city": "Thành phố Hà Nội"}})
    slot = resolve("sân bay Nội Bài, Thành phố Hồ Chí Minh")["slot"]
    assert slot["clarification_kind"] == "confirm_place" and slot["requires_confirmation"]
    from src.services.service_area import province_key
    conflict = verification(slot).get("city_conflict")
    assert "Hà Nội" in slot["formatted"] and conflict["stated"] == "Hồ Chí Minh"
    assert province_key(conflict["resolved"]) == province_key("Hà Nội")


def test_6b_stated_city_alone_is_not_out_of_area(live):
    # PR-08C (Q1/Q6): search is nationwide, so naming another province no longer rejects the address
    # before searching. A place that is not found stays not found; it is not reported as out of area.
    http = live(autocomplete={})
    slot = resolve("Vincom Thủ Đức, Thành phố Hồ Chí Minh")["slot"]
    assert http.calls and http.calls[0] == ("autocomplete", "Vincom Thủ Đức, Thành phố Hồ Chí Minh")
    assert slot["clarification_kind"] != "out_of_area" and slot["status"] == "needs_clarification"
    assert not slot.get("service_area_allowed")


def test_6b_pilot_scope_keeps_a_located_place_out_of_area(live, monkeypatch):
    # PR-08C (Q6): the pilot booking scope is a separate setting; a place found outside it stays out of area.
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "Hà Nội,Hải Phòng,Quảng Ninh,Bắc Ninh,Hưng Yên,Ninh Bình,Phú Thọ")
    live(autocomplete={"Vincom Thủ Đức, Thành phố Hồ Chí Minh": [row(   # SYNTHETIC row
            "Vincom Thủ Đức", "Vincom Thủ Đức, Phường Thủ Đức, Thành phố Hồ Chí Minh", ref="vtd",
            city="Thành phố Hồ Chí Minh", ward="Phường Thủ Đức")]},
         place={"vtd": {"lat": 10.8494, "lng": 106.7737, "display": "Vincom Thủ Đức, Phường Thủ Đức, Thành phố Hồ Chí Minh",
                        "city": "Thành phố Hồ Chí Minh"}})
    out = resolve("Vincom Thủ Đức, Thành phố Hồ Chí Minh")
    assert out["tool_status"] == "NOT_FOUND" and out["slot"]["clarification_kind"] == "out_of_area"
    assert not out["slot"]["service_area_allowed"] and out["slot"]["status"] == "needs_clarification"


# ---------------------------------------------------------------- 7-12: house number, fallback, alleys, accents


def test_7_matching_house_number_is_verified_and_confirmable(live):
    live(autocomplete={"12 Cầu Giấy, Hà Nội": [row("12 Cầu Giấy", ref="h12", hs_num="12")]}, place={"h12": PLACE})
    slot = resolve("12 Cầu Giấy, Hà Nội")["slot"]
    assert slot["status"] == "extracted" and slot["formatted"].startswith("12 Cầu Giấy")
    assert verification(slot)["verification"] == "verified" and verification(slot)["house_number_verified"] is True
    assert confirmed_ready(slot)


def test_8_missing_house_number_is_unverified(live):
    live(autocomplete={"12 Cầu Giấy, Hà Nội": [row("Đường Cầu Giấy", ref="st")]}, place={"st": PLACE})
    slot = resolve("12 Cầu Giấy, Hà Nội")["slot"]
    assert slot["clarification_kind"] == "unverified_detail" and verification(slot)["reason"] == "house_number"
    assert not confirmed_ready(slot)


def test_9_conflicting_house_number_is_rejected(live):
    live(autocomplete={"12 Cầu Giấy, Hà Nội": [row("14 Cầu Giấy", ref="h14", hs_num="14")], "Cầu Giấy, Hà Nội": []},
         place={"h14": PLACE})
    slot = resolve("12 Cầu Giấy, Hà Nội")["slot"]
    assert slot["status"] == "needs_clarification" and "14" not in (slot.get("formatted") or "")
    assert not confirmed_ready(slot)


def test_10_fallback_without_house_number_only_gives_an_unverified_result(live):
    http = live(autocomplete={"12 Cầu Giấy, Hà Nội": [], "Cầu Giấy, Hà Nội": [row("Đường Cầu Giấy", "Đường Cầu Giấy, Phường Dịch Vọng, Thành phố Hà Nội",
                                                                                      ref="st", ward="Phường Dịch Vọng")]},
                place={"st": PLACE})
    slot = resolve("12 Cầu Giấy, Hà Nội")["slot"]
    assert ("autocomplete", "Cầu Giấy, Hà Nội") in http.calls
    assert slot["clarification_kind"] == "unverified_detail" and verification(slot)["fallback_query"] == "Cầu Giấy, Hà Nội"
    assert not slot.get("formatted") and not confirmed_ready(slot)


@pytest.mark.parametrize("name,hs,ok", [("8 Ngách 12 Ngõ 68 Cầu Giấy", "8", True), ("Ngõ 68 Cầu Giấy", None, False),
                                        ("8 Cầu Giấy", "8", False)])
def test_11_nested_alley_must_match_its_structure(live, name, hs, ok):
    raw = "số 8 ngách 12 ngõ 68 Cầu Giấy, Hà Nội"
    extra = {"hs_num": hs} if hs else {}
    # The client drops the leading "số" before sending; the replay is keyed by the text actually sent.
    live(autocomplete={"8 ngách 12 ngõ 68 Cầu Giấy, Hà Nội": [row(name, ref="a", **extra)]}, place={"a": PLACE})
    slot = resolve(raw)["slot"]
    assert (slot["status"] == "extracted") is ok
    assert confirmed_ready(slot) is ok


@pytest.mark.parametrize("query,name,compatible", [
    ("Bệnh viện Thanh Nhàn", "Bệnh viện Thanh Nhân", False),       # tone mark changes the name
    ("benh vien thanh nhan", "Bệnh viện Thanh Nhàn", True),         # customer typed without accents
    ("Bệnh viện Thanh Nhàn", "Bệnh viện Thanh Nhàn", True),
    ("số 999999 đường Không Tồn Tại XYZ, Hà Nội", "Không Tôn Tại Đường Nguyễn Xiển", False),
])
def test_12_accent_only_differences_do_not_override_a_name_conflict(query, name, compatible, monkeypatch):
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    from src.services.address_verification import assess
    assert assess(query, {"name": name, "formatted": f"{name}, Hà Nội", "components": {}}).compatible is compatible


# ---------------------------------------------------------------- 13-14: entity identity, category


def test_13_building_and_tenant_at_the_same_point(monkeypatch):
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    from src.services.address_verification import decide
    cands = [{"name": "Lotte Mart Hà Nội Center Phố Liễu Giai", "formatted": "Lotte Mart Hà Nội Center Phố Liễu Giai, Phường Giảng Võ, Thành phố Hà Nội", "components": {}},
             {"name": "Lotte Center Hà Nội", "formatted": "Lotte Center Hà Nội, 54 Liễu Giai, Phường Giảng Võ, Thành phố Hà Nội", "components": {}}]
    verdict = decide("tầng 30 tòa Lotte Center, 54 Liễu Giai, Hà Nội", cands)
    assert verdict.kind == "select" and verdict.selected["name"] == "Lotte Center Hà Nội"
    assert any("child_entity" in r["reasons"] for r in verdict.rejected)


def test_14_missing_category_is_not_invented(live):
    live(autocomplete={"Lotte Center Hà Nội": [row("Lotte Center Hà Nội", ref="lc")]}, place={"lc": PLACE})
    slot = resolve("Lotte Center Hà Nội")["slot"]
    assert "category" not in slot and all("category" not in c for c in slot.get("candidates") or [])
    from src.services.address_verification import category
    assert category("Lotte Center Hà Nội") is None


# ---------------------------------------------------------------- 15-17: confirmation, booking guard, handoff


def confirmed_ready(slot):
    from src.core.validators import address_ready
    return address_ready(confirmed_copy(slot), "pickup")


def test_15_customer_agreement_does_not_verify_an_unverified_address(live):
    live(autocomplete={"12 Cầu Giấy, Hà Nội": [row("Đường Cầu Giấy", ref="st")]}, place={"st": PLACE})
    slot = resolve("12 Cầu Giấy, Hà Nội")["slot"]
    agreed = confirmed_copy(slot)
    from src.core.validators import address_ready
    assert agreed["status"] == "confirmed" and address_ready(agreed, "pickup") is False


def _ready_slots(pickup):
    from src.core.state import get_initial_booking_slots
    slots = get_initial_booking_slots()
    good = {**copy.deepcopy(pickup), "formatted": "12 Cầu Giấy, Phường Cầu Giấy, Hà Nội", "components": {"ward": "Phường Cầu Giấy", "province_city": "Hà Nội"},
            "location_precision": "anchor", "status": "confirmed", "requires_confirmation": False, "needs_pickup_detail": False,
            "address_name": "12 Cầu Giấy", "service_area_allowed": True, "coords": {"lat": 21.0315, "lng": 105.7985}}
    slots["pickup"] = good
    slots["destination"] = {**copy.deepcopy(good), "resolution_provenance": [], "raw": "Hồ Gươm"}
    slots["vehicle_type"] = {**slots["vehicle_type"], "value": "oto_4_cho", "status": "confirmed"}
    slots["pickup_time"] = {**slots["pickup_time"], "value": "now", "status": "confirmed"}
    return slots


def test_16_booking_cannot_be_ready_or_committed_with_an_unverified_address(monkeypatch):
    from src.core.validators import check_is_ready_to_book
    from src.core.nodes.persistence import persistence_node
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    unverified = {"resolution_provenance": [{"verification": "unverified", "reason": "house_number"}]}
    verified = {"resolution_provenance": [{"verification": "verified"}]}
    stamp = "2026-10-16T10:00:00+07:00"
    assert check_is_ready_to_book(_ready_slots(verified), stamp) is True
    assert check_is_ready_to_book(_ready_slots(unverified), stamp) is False

    class Manager:
        calls = []
        def persist_turn(self, state):
            self.calls.append(state["booking_status"])
            return {"booking_id": "b1"}
    manager = Manager()
    state = {"booking_status": "booking_pending", "booking_slots": _ready_slots(unverified), "turn_received_at": stamp,
             "messages": [], "booking_revision": 1, "last_bot_action": None}
    out = persistence_node(state, db_manager=manager)
    assert out["booking_status"] != "booked" and "booked" not in manager.calls and not out.get("booking_id")


def test_17_unverified_address_rounds_lead_to_existing_handoff(monkeypatch):
    from src.core.nodes.state_reducer import state_reducer_node   # noqa: F401  (import check)
    from tests.test_address_reliability import runner
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    r = runner("pr06m-handoff")
    for _ in range(settings.ADDRESS_MAX_CLARIFY_ROUNDS - 1):
        r.handle_turn("Đón tôi ở số 999999 đường Không Tồn Tại XYZ")
        assert not r.voice_snapshot()["awaiting_support_choice"]
    r.handle_turn("Đón tôi ở số 999999 đường Không Tồn Tại XYZ")
    assert r.voice_snapshot()["awaiting_support_choice"]
    r.handle_turn("cho tôi gặp tổng đài viên")
    state = r.voice_snapshot()
    assert state["booking_status"] == "operator_required" and not state.get("booking_id")


# ---------------------------------------------------------------- 18: flag off


def test_18_flag_off_keeps_legacy_behaviour_and_data(live, monkeypatch):
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", False)
    live(autocomplete={"Cầu Giấy, Hà Nội": [row("Đường Cầu Giấy", ref="st")]}, place={"st": PLACE})
    out = resolve("12 Cầu Giấy, Hà Nội")
    slot = out["slot"]
    assert slot["raw"] == "12 Cầu Giấy, Hà Nội"
    assert not verification(slot)                       # no PR-06M verification record without the flag
    from src.core.validators import check_is_ready_to_book
    stamp = "2026-10-16T10:00:00+07:00"
    assert check_is_ready_to_book(_ready_slots({"resolution_provenance": []}), stamp) is True   # legacy slots unaffected
    # A record made while the flag was on still blocks booking after the flag is turned off (fail safe).
    assert check_is_ready_to_book(_ready_slots({"resolution_provenance": [{"verification": "unverified"}]}), stamp) is False
