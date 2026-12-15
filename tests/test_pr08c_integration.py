"""PR-08C: regression tests for the approved main/feature integration decisions (Q1-Q6).

Offline only: the Vietmap HTTP client is a fake (synthetic rows, placeholder key); SQLite lives under pytest tmp.
"""

import copy
import json

import pytest

from src.config import settings

KEY = "placeholderKEY0123456789abcdef"
PILOT = "Hà Nội,Hải Phòng,Quảng Ninh,Bắc Ninh,Hưng Yên,Ninh Bình,Phú Thọ"


class FakeHttp:
    """Synthetic Vietmap: autocomplete rows by exact text (default: none), place detail by refid."""

    def __init__(self, autocomplete=None, place=None, default_rows=None):
        self.autocomplete, self.place, self.default_rows, self.calls = autocomplete or {}, place or {}, default_rows, []

    def get(self, url, params=None, **kwargs):
        endpoint = "autocomplete" if "autocomplete" in url else "place"
        key = params.get("text") if endpoint == "autocomplete" else params.get("refid")
        self.calls.append((endpoint, key))
        if endpoint == "autocomplete":
            body = copy.deepcopy(self.autocomplete.get(key, self.default_rows or []))
        else:
            body = copy.deepcopy(self.place.get(key) or {"lat": 21.03, "lng": 105.80, "display": "SYNTHETIC",
                                                         "city": "Thành phố Hà Nội"})

        class Resp:
            status_code = 200

            def json(self_inner):
                return body
        return Resp()


def row(name, ref, city="Thành phố Hà Nội", ward="Phường Cầu Giấy", **extra):
    return {"ref_id": ref, "name": name, "display": f"{name}, {ward}, {city}", "city": city, "ward": ward, **extra}


@pytest.fixture
def live(monkeypatch):
    from src.services.maps.client import vietmap_client
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    monkeypatch.setattr(settings, "MAP_CACHE_TTL_SECONDS", 0)
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "nationwide")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "")
    monkeypatch.setattr(vietmap_client, "mode", "live")
    monkeypatch.setattr(vietmap_client, "api_key", KEY)

    def use(**kwargs):
        http = FakeHttp(**kwargs)
        monkeypatch.setattr(vietmap_client, "_get_http_client", lambda: http)
        return http
    return use


def resolve(raw, role="pickup", budget=None):
    from src.core.state import get_initial_booking_slots
    from src.services.map_budget import use_budget
    from src.services.map_resolver import resolve_address_update

    def run():
        return resolve_address_update(update={"slot_name": role, "value": raw, "metadata": {}}, target=role,
                                      session_city=None, existing_slots=get_initial_booking_slots(), crm_profile=None)
    if budget is None:
        return run()
    with use_budget(budget):
        return run()


# ---------------------------------------------------------------- Q1: nationwide search, separate pilot scope


def test_q1_default_scope_is_every_province(monkeypatch):
    from src.services import service_area
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "nationwide")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "")
    assert service_area.serviceable_provinces() == service_area.VIETNAM_PROVINCES
    assert service_area.service_label() == service_area.SERVICE_LABEL
    assert service_area.in_service_area({"lat": 10.77, "lng": 106.70}, "Thành phố Hồ Chí Minh")


def test_q1_pilot_scope_limits_booking_not_search(monkeypatch):
    from src.services import service_area
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", PILOT)
    assert len(service_area.serviceable_provinces()) == 7
    assert service_area.in_service_area({"lat": 21.03, "lng": 105.85}, "Thành phố Hà Nội")
    assert not service_area.in_service_area({"lat": 10.77, "lng": 106.70}, "Thành phố Hồ Chí Minh")
    assert service_area.VIETNAM_PROVINCES >= service_area.serviceable_provinces()   # search coverage unchanged
    assert "Hà Nội" in service_area.service_label() and "toàn quốc" not in service_area.service_label()
    assert service_area.coverage_answer("Tổng đài có hỗ trợ ở Hồ Chí Minh không?") == "Tổng đài chưa hỗ trợ tại Hồ Chí Minh ạ."


def test_q1_mistyped_scope_fails_closed(monkeypatch):
    from src.services import service_area
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "Hà Nội,Không Có Tỉnh Này")
    assert service_area.serviceable_provinces() == {"ha noi"}
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "Không Có Tỉnh Này")
    assert service_area.serviceable_provinces() == set()


def test_q1_nationwide_search_resolves_a_southern_address(live):
    http = live(autocomplete={"Chợ Bến Thành, Thành phố Hồ Chí Minh": [
        row("Chợ Bến Thành", "bt", city="Thành phố Hồ Chí Minh", ward="Phường Bến Thành")]},
        place={"bt": {"lat": 10.7725, "lng": 106.6980, "display": "Chợ Bến Thành, Phường Bến Thành, Thành phố Hồ Chí Minh",
                      "city": "Thành phố Hồ Chí Minh"}})
    out = resolve("Chợ Bến Thành, Thành phố Hồ Chí Minh")
    slot = out["slot"]
    assert http.calls[0] == ("autocomplete", "Chợ Bến Thành, Thành phố Hồ Chí Minh")
    assert slot["clarification_kind"] != "out_of_area" and slot["service_area_allowed"]
    assert "Hồ Chí Minh" in (slot.get("formatted") or "") and slot["requires_confirmation"]


def test_q1_located_place_outside_pilot_is_resolved_but_not_serviceable(live, monkeypatch):
    from src.services import vietmap_v4
    from src.services.maps.client import vietmap_client
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", PILOT)
    live(autocomplete={"Chợ Bến Thành, Thành phố Hồ Chí Minh": [
        row("Chợ Bến Thành", "bt", city="Thành phố Hồ Chí Minh", ward="Phường Bến Thành")]},
        place={"bt": {"lat": 10.7725, "lng": 106.6980, "display": "Chợ Bến Thành", "city": "Thành phố Hồ Chí Minh"}})
    provider = vietmap_v4.resolve(vietmap_client, "Chợ Bến Thành, Thành phố Hồ Chí Minh", {})
    assert provider["clarification_kind"] == "out_of_area"
    assert provider["location_resolved"] is True and provider["service_area_allowed"] is False
    assert provider["components"]["province_city"]


def test_q1_out_of_area_reply_names_the_pilot_scope(monkeypatch):
    from src.core.state import get_initial_booking_slots
    from src.services.templates import render_template_by_action
    action = {"action_type": "clarify_address", "target_slots": ["pickup"], "metadata": {"type": "out_of_area"}}
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "nationwide")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "")
    nationwide = render_template_by_action(action, get_initial_booking_slots())
    assert "toàn quốc" in nationwide                     # main's wording is unchanged by default
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", PILOT)
    pilot = render_template_by_action(action, get_initial_booking_slots())
    # PR-08D: the owner-proposed wording replaced the PR-08C draft that listed the provinces.
    assert "toàn quốc" not in pilot and "chưa hỗ trợ đặt xe tại khu vực này" in pilot


# ---------------------------------------------------------------- Q2: house number / alley / POI conflicts


def test_q2_conflicting_house_number_is_never_substituted_either_way():
    from src.services.driver_address import result_to_driver_address
    provider = {"tool_status": "SUCCESS", "name": "12 Đường Cầu Giấy", "formatted": "12 Đường Cầu Giấy, Phường Cầu Giấy, Hà Nội",
                "components": {"street": "Đường Cầu Giấy", "ward": "Phường Cầu Giấy", "province_city": "Thành phố Hà Nội"},
                "coords": {"lat": 21.03, "lng": 105.80}}
    out = result_to_driver_address(provider, "15 Cầu Giấy, Hà Nội", "pickup")
    assert out["address_name"] == "12 Đường Cầu Giấy"            # the customer's 15 is not written over the provider's 12
    assert out["requires_confirmation"]


def test_q2_same_house_number_reads_back_the_customer_form():
    from src.services.driver_address import result_to_driver_address
    provider = {"tool_status": "SUCCESS", "name": "12 Đường Cầu Giấy", "formatted": "12 Đường Cầu Giấy, Phường Cầu Giấy, Hà Nội",
                "components": {"street": "Đường Cầu Giấy", "ward": "Phường Cầu Giấy", "province_city": "Thành phố Hà Nội"},
                "coords": {"lat": 21.03, "lng": 105.80}}
    assert result_to_driver_address(provider, "12 Cầu Giấy, Hà Nội", "pickup")["address_name"] == "12 Cầu Giấy"


def test_q2_conflicting_alley_is_not_substituted():
    from src.services.driver_address import result_to_driver_address
    provider = {"tool_status": "SUCCESS", "name": "Ngõ 7 Phố Huế", "formatted": "Ngõ 7 Phố Huế, Phường Hai Bà Trưng, Hà Nội",
                "components": {"street": "Phố Huế", "ward": "Phường Hai Bà Trưng", "province_city": "Thành phố Hà Nội"},
                "coords": {"lat": 21.01, "lng": 105.85}}
    out = result_to_driver_address(provider, "số 3 ngõ 5 phố Huế, Hà Nội", "pickup")
    assert "ngõ 5" not in out["address_name"].lower() and out["requires_confirmation"]


def test_q2_house_number_conflict_asks_instead_of_confirming(live):
    live(default_rows=[row("12 Đường Cầu Giấy", "n12", street="Đường Cầu Giấy", hs_num="12")])
    out = resolve("15 Cầu Giấy, Hà Nội")
    slot = out["slot"]
    assert out["tool_status"] != "SUCCESS" and slot["status"] == "needs_clarification"
    assert "12" not in (slot.get("formatted") or "") and slot["raw"] == "15 Cầu Giấy, Hà Nội"


# ---------------------------------------------------------------- Q3: multi-branch disambiguation


def _v4(rows, place=None):
    from unittest.mock import Mock
    http = FakeHttp(default_rows=rows, place=place)
    client = Mock(api_key=KEY)
    client._get_http_client.return_value = http
    return client, http


def test_q3_branches_in_different_provinces_ask_for_the_province(monkeypatch):
    from src.services import vietmap_v4
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    monkeypatch.setattr(settings, "MAP_CACHE_TTL_SECONDS", 0)
    client, http = _v4([row("Vincom Plaza", "hn", ward="Phường Cầu Giấy"),
                        row("Vincom Plaza", "hp", city="Thành phố Hải Phòng", ward="Phường Ngô Quyền")])
    out = vietmap_v4.resolve(client, "Vincom Plaza", {})
    assert out["tool_status"] == "AMBIGUOUS" and out["clarification_kind"] == "city"
    assert [c for c in http.calls if c[0] == "place"] == []


def test_q3_branches_in_one_province_ask_for_the_branch(monkeypatch):
    from src.services import vietmap_v4
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    monkeypatch.setattr(settings, "MAP_CACHE_TTL_SECONDS", 0)
    client, http = _v4([row("Vincom Plaza", "a", ward="Phường Cầu Giấy"), row("Vincom Plaza", "b", ward="Phường Láng")])
    out = vietmap_v4.resolve(client, "Vincom Plaza", {})
    assert out["tool_status"] == "AMBIGUOUS" and out["clarification_kind"] == "distinguish"
    assert {c["ref_id"] for c in out["candidates"]} == {"a", "b"}


def test_q3_stated_province_selects_without_asking(monkeypatch):
    from src.services import vietmap_v4
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    monkeypatch.setattr(settings, "MAP_CACHE_TTL_SECONDS", 0)
    client, http = _v4([row("Vincom Plaza", "hn", ward="Phường Cầu Giấy"),
                        row("Vincom Plaza", "hp", city="Thành phố Hải Phòng", ward="Phường Ngô Quyền")],
                       place={"hp": {"lat": 20.86, "lng": 106.68, "display": "Vincom Plaza, Hải Phòng", "city": "Thành phố Hải Phòng"}})
    out = vietmap_v4.resolve(client, "Vincom Plaza, Hải Phòng", {})
    assert out["tool_status"] == "SUCCESS" and ("place", "hp") in http.calls


def test_q3_distinguishing_detail_selects_without_asking(monkeypatch):
    from src.services import vietmap_v4
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    monkeypatch.setattr(settings, "MAP_CACHE_TTL_SECONDS", 0)
    client, http = _v4([row("Vincom Plaza", "a", ward="Phường Cầu Giấy"), row("Vincom Plaza", "b", ward="Phường Láng")])
    out = vietmap_v4.resolve(client, "Vincom Plaza Láng", {})
    assert out["tool_status"] == "SUCCESS" and ("place", "b") in http.calls


# ---------------------------------------------------------------- Q4: shared budget of 6 provider requests


def test_q4_worst_case_fallbacks_stay_within_six_requests(live):
    from src.services.map_budget import RequestBudget
    http = live()   # every query finds nothing: all fallbacks and the city probe are attempted
    out = resolve("cổng 2 sân bay Nội Bài, ngách 4 ngõ 8, Thành phố Hồ Chí Minh", budget=RequestBudget())
    assert len(http.calls) <= 6
    assert out["slot"]["status"] == "needs_clarification" and out["slot"]["raw"]


def test_q4_exhausted_budget_is_a_controlled_result_not_an_exception(live):
    from src.services.map_budget import BudgetExhausted, RequestBudget
    http = live(default_rows=[row("Phố Huế", "hue", street="Phố Huế")])
    out = resolve("12 phố Huế, Hà Nội", budget=RequestBudget(limit=1))   # autocomplete fits, place does not
    assert len(http.calls) == 1
    assert out["tool_status"] == "API_ERROR" and out["slot"]["clarification_kind"] == "request_budget_exhausted"
    assert out["slot"]["raw"] == "12 phố Huế, Hà Nội" and out["slot"]["status"] == "needs_clarification"
    assert issubclass(BudgetExhausted, TimeoutError)          # older callers catching TimeoutError still work


def test_q4_map_service_uses_the_default_ceiling_of_six():
    from src.services.map_budget import RequestBudget
    assert RequestBudget().left == 6


# ---------------------------------------------------------------- Q5: one operator request, one metric


def test_q5_repeated_operator_required_commits_record_one_handoff_metric(tmp_path):
    from src.cli.runner import SessionRunner
    from src.services import handoff_metrics
    runner = SessionRunner(phone="0900000001", name="Khách thử", db_path=str(tmp_path / "pr08c.db"))
    runner.start_new_session()
    before = handoff_metrics.snapshot()["handoff_intent_persisted"]
    runner.handle_turn("cho tôi gặp tổng đài viên")
    state = runner.graph.get_state({"configurable": {"thread_id": runner.session_id}}).values
    assert state["booking_status"] == "operator_required"
    assert handoff_metrics.snapshot()["handoff_intent_persisted"] == before + 1
    # A second mechanism (or a later turn) committing the same handoff intent is not a second transfer.
    again = {**state, "turn_index": state["turn_index"] + 1, "user_current_input": "alo", "final_response_text": "Dạ em đang chuyển ạ."}
    runner.db.persist_turn(again)
    assert handoff_metrics.snapshot()["handoff_intent_persisted"] == before + 1


def test_q5_dashboard_queues_one_handoff_per_call(tmp_path):
    from src.db.dashboard_store import DashboardConflict, DashboardStore
    from src.db.dashboard_migrations import migrate_dashboard
    from src.db.sqlite_manager import SQLiteManager
    db = str(tmp_path / "dash.sqlite3")
    SQLiteManager(db_path=db)
    migrate_dashboard(db)
    store = DashboardStore(db)
    call_id = store.create_call(None, "room-pr08c")["call_id"]
    store.request_handoff(call_id, "address_unverified")
    with pytest.raises(DashboardConflict):
        store.request_handoff(call_id, "customer_requested")     # the second mechanism cannot queue a second request


# ---------------------------------------------------------------- booking guard with main's booking_outcome


@pytest.mark.parametrize("dashboard,status", [(True, "operator_required"), (False, "collecting")])
def test_unverified_address_never_reaches_a_confirmed_booking(tmp_path, monkeypatch, dashboard, status):
    # PR-08E: the handoff is only recorded where an operator queue exists; either way nothing is booked.
    monkeypatch.setattr(settings, "DASHBOARD_ENABLED", dashboard)
    import sqlite3
    from src.core.nodes.persistence import persistence_node
    from src.cli.runner import SessionRunner
    runner = SessionRunner(phone="0900000001", name="Khách thử", db_path=str(tmp_path / "guard.db"))
    runner.start_new_session()
    runner.handle_turn("chào em")
    state = runner.graph.get_state({"configurable": {"thread_id": runner.session_id}}).values
    slots = copy.deepcopy(state["booking_slots"])
    for target in ("pickup", "destination"):
        slots[target].update(status="confirmed", raw="15 Cầu Giấy, Hà Nội", formatted="12 Cầu Giấy, Hà Nội",
                             address_name="12 Cầu Giấy", components={"ward": "Phường Cầu Giấy", "province_city": "Thành phố Hà Nội"},
                             coords={"lat": 21.03, "lng": 105.80}, service_area_allowed=True, requires_confirmation=False,
                             resolution_provenance=[{"verification": "unverified", "reason": "house_number"}])
    slots["vehicle_type"]["value"] = slots["vehicle_type"].get("value") or "4 chỗ"
    slots["pickup_time"]["value"] = slots["pickup_time"].get("value") or "ngay"
    candidate = {**state, "booking_slots": slots, "booking_status": "booking_pending", "turn_index": state["turn_index"] + 1,
                 "final_response_text": "Dạ em đặt xe ạ.", "messages": [{"role": "bot", "content": "Dạ em đặt xe ạ."}]}
    out = persistence_node(candidate, db_manager=runner.db)
    assert out["booking_status"] == status and out["booking_id"] is None and not out["is_terminal"]
    assert ("tổng đài viên" in out["final_response_text"]) is dashboard
    assert "booking_outcome" not in out or not out.get("booking_outcome")
    with sqlite3.connect(str(tmp_path / "guard.db")) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 0
