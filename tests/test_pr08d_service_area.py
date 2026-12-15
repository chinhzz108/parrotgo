"""PR-08D: service area fails closed for pilots; default nationwide behavior is unchanged. Offline, synthetic data."""

import copy
import sqlite3

import pytest

from src.config import Settings, settings
from tests.test_pr08c_integration import PILOT, live, resolve, row  # noqa: F401  (fixture re-export)


def make(**env):
    return Settings(_env_file=None, LLM_MODE="mock", MAP_MODE="mock", RAG_ENABLED=False, **env)


# ---------------------------------------------------------------- configuration fails closed at startup


def test_local_default_is_unset_and_behaves_nationwide(monkeypatch):
    # PR-08E: local development may leave the mode unset; it then serves nationwide, exactly as main.
    from src.services import service_area
    s = make()
    assert s.APP_ENV == "local" and s.SERVICE_AREA_MODE is None and s.SERVICE_AREA_PROVINCES == ""
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", None)
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "")
    assert service_area.serviceable_provinces() == service_area.VIETNAM_PROVINCES


@pytest.mark.parametrize("provinces", ["", "   ", ",", "Không Có Tỉnh Này", "Hà Nội,Hai Phongg"])
def test_pilot_with_missing_or_unknown_provinces_refuses_to_start(provinces):
    with pytest.raises(ValueError, match="SERVICE_AREA_MODE=pilot"):
        make(SERVICE_AREA_MODE="pilot", SERVICE_AREA_PROVINCES=provinces)


def test_province_list_without_pilot_mode_is_rejected():
    with pytest.raises(ValueError, match="only valid with SERVICE_AREA_MODE=pilot"):
        make(SERVICE_AREA_PROVINCES="Hà Nội")


def test_valid_pilot_configuration_starts():
    s = make(SERVICE_AREA_MODE="pilot", SERVICE_AREA_PROVINCES="Hà Nội, TP.HCM")
    assert s.SERVICE_AREA_MODE == "pilot"


def test_unknown_mode_is_rejected():
    with pytest.raises(ValueError):
        make(SERVICE_AREA_MODE="all")


# ---------------------------------------------------------------- runtime fails closed if validation is bypassed


def test_pilot_with_empty_list_at_runtime_serves_nowhere(monkeypatch):
    from src.services import service_area
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "")
    assert service_area.serviceable_provinces() == set()
    assert not service_area.in_service_area({"lat": 21.03, "lng": 105.85}, "Thành phố Hà Nội")


def test_nationwide_ignores_any_stale_list(monkeypatch):
    from src.services import service_area
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "nationwide")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "Hà Nội")
    assert service_area.serviceable_provinces() == service_area.VIETNAM_PROVINCES


# ---------------------------------------------------------------- unverified is not out of area


def test_unverified_place_outside_pilot_is_not_reported_out_of_area(live, monkeypatch):
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", PILOT)
    live(default_rows=[row("12 Đường Nguyễn Huệ", "nh", city="Thành phố Hồ Chí Minh", ward="Phường Sài Gòn",
                           street="Đường Nguyễn Huệ", hs_num="12")],
         place={"nh": {"lat": 10.774, "lng": 106.703, "display": "12 Đường Nguyễn Huệ, Phường Sài Gòn, Thành phố Hồ Chí Minh",
                       "city": "Thành phố Hồ Chí Minh", "hs_num": "12", "street": "Đường Nguyễn Huệ"}})
    out = resolve("15 đường Nguyễn Huệ, Thành phố Hồ Chí Minh")
    slot = out["slot"]
    assert slot["clarification_kind"] != "out_of_area"            # the place itself was never verified
    assert slot["status"] == "needs_clarification" and not slot.get("service_area_allowed")


def test_verified_place_outside_pilot_is_out_of_area(live, monkeypatch):
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", PILOT)
    live(default_rows=[row("Chợ Bến Thành", "bt", city="Thành phố Hồ Chí Minh", ward="Phường Bến Thành")],
         place={"bt": {"lat": 10.7725, "lng": 106.698, "display": "Chợ Bến Thành, Phường Bến Thành, Thành phố Hồ Chí Minh",
                       "city": "Thành phố Hồ Chí Minh"}})
    out = resolve("Chợ Bến Thành, Thành phố Hồ Chí Minh")
    assert out["slot"]["clarification_kind"] == "out_of_area" and not out["slot"]["service_area_allowed"]
    assert any(e.get("verification") == "verified" for e in out["slot"].get("resolution_provenance") or [])


def test_nationwide_default_books_the_same_southern_place(live):
    live(default_rows=[row("Chợ Bến Thành", "bt", city="Thành phố Hồ Chí Minh", ward="Phường Bến Thành")],
         place={"bt": {"lat": 10.7725, "lng": 106.698, "display": "Chợ Bến Thành", "city": "Thành phố Hồ Chí Minh"}})
    slot = resolve("Chợ Bến Thành, Thành phố Hồ Chí Minh")["slot"]
    assert slot["service_area_allowed"] and slot["clarification_kind"] != "out_of_area"


# ---------------------------------------------------------------- no booking outside the pilot scope


def _pending(tmp_path, province, coords):
    from src.cli.runner import SessionRunner
    runner = SessionRunner(phone="0900000001", name="Khách thử", db_path=str(tmp_path / "area.db"))
    runner.start_new_session()
    runner.handle_turn("chào em")
    state = runner.graph.get_state({"configurable": {"thread_id": runner.session_id}}).values
    slots = copy.deepcopy(state["booking_slots"])
    for target in ("pickup", "destination"):
        slots[target].update(status="confirmed", raw="Chợ Bến Thành", formatted="Chợ Bến Thành", address_name="Chợ Bến Thành",
                             components={"ward": "Phường Bến Thành", "province_city": province}, coords=coords,
                             service_area_allowed=True, requires_confirmation=False,
                             resolution_provenance=[{"verification": "verified", "reason": None}])
    slots["vehicle_type"]["value"] = "oto_4_cho"
    slots["pickup_time"]["value"] = slots["pickup_time"].get("value") or "ngay"
    candidate = {**state, "booking_slots": slots, "booking_status": "booking_pending", "turn_index": state["turn_index"] + 1,
                 "final_response_text": "Dạ em đặt xe ạ.", "messages": [{"role": "bot", "content": "Dạ em đặt xe ạ."}]}
    return runner, candidate


def _bookings(tmp_path):
    with sqlite3.connect(str(tmp_path / "area.db")) as conn:
        return conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]


@pytest.mark.parametrize("province,coords", [("Thành phố Hồ Chí Minh", {"lat": 10.77, "lng": 106.70}),
                                             (None, {"lat": 21.03, "lng": 105.85}),          # scope not provable
                                             ("Thành phố Hà Nội", None)])
def test_pilot_never_books_outside_or_unprovable_scope(tmp_path, monkeypatch, province, coords):
    from src.core.nodes.persistence import persistence_node
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", PILOT)
    runner, candidate = _pending(tmp_path, province, coords)
    out = persistence_node(candidate, db_manager=runner.db)
    assert out["booking_status"] == "collecting" and out["booking_id"] is None and not out["is_terminal"]
    assert "chưa hỗ trợ đặt xe tại khu vực này" in out["final_response_text"]
    assert _bookings(tmp_path) == 0


def test_pilot_books_inside_scope(tmp_path, monkeypatch):
    from src.core.nodes.persistence import persistence_node
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", PILOT)
    runner, candidate = _pending(tmp_path, "Thành phố Hà Nội", {"lat": 21.03, "lng": 105.85})
    out = persistence_node(candidate, db_manager=runner.db)
    assert out["booking_status"] == "booked" and out["booking_id"] and _bookings(tmp_path) == 1


def test_nationwide_default_books_a_southern_address(tmp_path, monkeypatch):
    from src.core.nodes.persistence import persistence_node
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "nationwide")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "")
    runner, candidate = _pending(tmp_path, "Thành phố Hồ Chí Minh", {"lat": 10.77, "lng": 106.70})
    assert persistence_node(candidate, db_manager=runner.db)["booking_status"] == "booked" and _bookings(tmp_path) == 1


# ---------------------------------------------------------------- wording


@pytest.mark.parametrize("dashboard", [True, False])
def test_out_of_area_wording_offers_an_operator_only_when_available(monkeypatch, dashboard):
    from src.services.templates import out_of_area_text
    monkeypatch.setattr(settings, "DASHBOARD_ENABLED", dashboard)
    text = out_of_area_text()
    assert text.startswith("Dạ, hiện tại tổng đài chưa hỗ trợ đặt xe tại khu vực này. Anh/chị vui lòng kiểm tra lại")
    assert ("tổng đài viên" in text) is dashboard


def test_customer_data_export_is_excluded_from_the_image():
    from pathlib import Path
    lines = (Path(__file__).resolve().parents[1] / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert "parrotgo_data_user/" in lines
