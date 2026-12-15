"""LOC-01 (test-first): location intelligence and Vietnamese/English text-level dialogue.

Offline: mock NLU/map, synthetic customers, ADDRESS_VERIFICATION_ENABLED=true (production setting, conftest).
These tests cover text-level behavior only; they say nothing about bilingual audio (STT/TTS), which needs live
Azure configuration and separate acceptance."""

import os
import re
import sqlite3

import pytest

from src.config import settings

VI_MARKS = re.compile(r"[ăâđêôơưàáạảãằắặẳẵầấậẩẫèéẹẻẽềếệểễìíịỉĩòóọỏõồốộổỗờớợởỡùúụủũừứựửữỳýỵỷỹ]", re.I)


@pytest.fixture
def mock_runtime(monkeypatch, tmp_path):
    for key, value in {"LLM_MODE": "mock", "MAP_MODE": "mock", "RAG_ENABLED": False,
                       "GEO_DATA_PATH": str(tmp_path / "places.json")}.items():
        monkeypatch.setattr(settings, key, value)


def _runner(tmp_path):
    from src.cli.runner import SessionRunner
    r = SessionRunner(phone="0900000321", name="Khách thử", db_path=str(tmp_path / "db.sqlite3"))
    r.start_new_session()
    return r


def _say(r, text, delivered=True):
    state = r.voice_snapshot()
    question = state.get("presented_question") or {}
    reply = r.handle_turn(text, question.get("response_id") if delivered else None, delivered if question else None)
    return reply, r.voice_snapshot()


def _english(text):
    """English reply: no Vietnamese diacritics outside proper nouns we inserted, and English function words."""
    stripped = re.sub(r"Trần Quốc Hoàn|Lê Văn Lương|Nhân Chính|Hà Nội|Hồ Gươm|Hoàn Kiếm|Vinhomes Times City|Ga Hà Nội|"
                      r"Lê Duẩn|Văn Miếu|Cầu Giấy|Quan Hoa|Tòa T5", "", text)
    return not VI_MARKS.search(stripped) and bool(re.search(r"\b(?:the|you|your|please|do|is|I|we|to|a)\b", text))


def _slots(state):
    return state["booking_slots"]


# ---------------------------------------------------------------- A, B, C: street level and English names


def test_A_vietnamese_street_destination_keeps_the_street_and_uses_known_city(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Đón tôi tại 15 Lê Văn Lương, Hà Nội.")
    _say(r, "Ừ")
    reply, state = _say(r, "Tôi muốn đi đường Trần Quốc Hoàn.")
    assert "tỉnh hoặc thành phố" not in reply, reply                   # city is already known from context
    assert "Trần Quốc Hoàn" in reply and re.search(r"số nhà|địa điểm|mốc", reply)
    assert "Trần Quốc Hoàn" in (_slots(state)["destination"].get("raw") or "")


def test_B_english_street_destination_is_a_destination_answered_in_english(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    reply, state = _say(r, "I want to go to Tran Quoc Hoan Street")
    assert state.get("response_language") == "en"
    assert "Tran Quoc Hoan" in (_slots(state)["destination"].get("raw") or "") + reply
    assert _slots(state)["pickup"]["status"] == "empty"                # not mistaken for the pickup
    assert _english(reply), reply


def test_C_vietnamese_landmark_named_in_english_resolves_to_the_landmark(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    reply, state = _say(r, "Please pick me up at Hoan Kiem Lake")
    assert state.get("response_language") == "en" and _english(reply), reply
    assert "Hồ Gươm" in (_slots(state)["pickup"].get("formatted") or "") or "Hoàn Kiếm" in (_slots(state)["pickup"].get("formatted") or "")


# ---------------------------------------------------------------- D, E, U: code switching and language changes


def test_D_code_switching_keeps_vietnamese_and_the_entrance_detail(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    reply, state = _say(r, "Đón bác ở Times City, main entrance")
    assert state.get("response_language", "vi") == "vi" and VI_MARKS.search(reply)
    pickup = _slots(state)["pickup"]
    assert "Times City" in reply and re.search(r"lối vào chính|main entrance", (pickup.get("entrance_detail") or "") + reply, re.I)


def test_E_customer_switches_language_and_slots_survive(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    reply, state = _say(r, "I want to go to Tran Quoc Hoan Street")
    assert _english(reply)
    reply, state = _say(r, "Can we speak Vietnamese?")
    assert state.get("response_language") == "vi" and VI_MARKS.search(reply), reply
    assert "Trần Quốc Hoàn" in reply or "Tran Quoc Hoan" in reply              # the trip so far is kept
    assert "Tran Quoc Hoan" in (_slots(state)["destination"].get("raw") or "")


def test_U_english_guest_stays_in_english_for_following_questions(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Please pick me up at 15 Le Van Luong, Hanoi")
    reply, state = _say(r, "Yes")
    assert state.get("response_language") == "en" and _english(reply), reply
    assert _slots(state)["pickup"]["status"] == "confirmed"


def test_U2_explicit_request_for_english(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    reply, state = _say(r, "Cho tôi nói tiếng Anh được không?")
    assert state.get("response_language") == "en" and _english(reply), reply


# ---------------------------------------------------------------- F, G, J, K, V: evidence and large places


def test_F_unverified_landmark_is_not_confirmed(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    reply, state = _say(r, "Đón tôi ở gần chợ nhé")
    assert _slots(state)["pickup"]["status"] != "confirmed"


def test_G_verified_mall_is_read_back_by_its_name(mock_runtime, tmp_path):
    reply, _ = _say(_runner(tmp_path), "Đón tôi ở Times City")
    assert "Times City" in reply


def test_J_tower_in_the_same_utterance_is_kept_as_an_unverified_entrance_detail(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    reply, state = _say(r, "Đón tôi ở Times City, tòa T5")
    pickup = _slots(state)["pickup"]
    assert "T5" in reply, reply
    assert pickup.get("entrance_detail") and "T5" in pickup["entrance_detail"]
    assert pickup.get("entrance_verified") is False                     # user-supplied, not map-verified


def test_K_customer_without_house_number_is_asked_for_a_nearby_place(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở đường Lê Văn Lương, Hà Nội")
    reply, state = _say(r, "Bác không nhớ số nhà đâu")
    assert re.search(r"không sao|không cần số nhà", reply, re.I), reply
    assert re.search(r"gần|mốc|địa điểm", reply) and "gặp tổng đài viên" not in reply
    assert "Lê Văn Lương" in (_slots(state)["pickup"].get("formatted") or _slots(state)["pickup"].get("raw") or "")


@pytest.mark.parametrize("slot,expected", [
    ({}, "UNRESOLVED"),
    ({"raw": "Hà Nội", "components": {"province_city": "Hà Nội"}, "location_precision": "province"}, "AREA_ONLY"),
    ({"raw": "đường Lê Văn Lương", "address_name": "Đường Lê Văn Lương", "components": {"street": "Lê Văn Lương", "province_city": "Hà Nội"},
      "location_precision": "road"}, "STREET_LEVEL"),
    ({"address_name": "Vinhomes Times City", "components": {"province_city": "Hà Nội"}, "location_precision": "poi",
      "coords": {"lat": 20.995, "lng": 105.867}}, "POI_LEVEL"),
    ({"address_name": "15 Lê Văn Lương", "components": {"ward": "Nhân Chính", "province_city": "Hà Nội", "detail": "15"},
      "location_precision": "exact", "coords": {"lat": 21.0, "lng": 105.8},
      "resolution_provenance": [{"verification": "verified"}]}, "ADDRESS_VERIFIED"),
])
def test_V_location_evidence_levels_are_explicit(slot, expected):
    from src.services.location_evidence import location_evidence
    assert location_evidence(slot)["level"] == expected


def test_V2_entrance_detail_never_implies_verified_coordinates():
    from src.services.location_evidence import location_evidence
    street = {"address_name": "Đường Lê Văn Lương", "components": {"street": "Lê Văn Lương", "province_city": "Hà Nội"},
              "location_precision": "road", "entrance_detail": "Cổng số 2", "entrance_verified": False}
    evidence = location_evidence(street)
    assert evidence["level"] == "STREET_LEVEL" and evidence["entrance_detail"] == "Cổng số 2"
    assert evidence["verified_coordinates"] is False and evidence["exact_pin"] is False


def test_V3_street_level_is_never_bookable(mock_runtime):
    from src.core.validators import address_ready
    street = {"status": "confirmed", "address_name": "Đường Lê Văn Lương", "formatted": "Đường Lê Văn Lương, Hà Nội",
              "components": {"street": "Lê Văn Lương", "province_city": "Hà Nội"}, "location_precision": "road",
              "coords": {"lat": 21.0, "lng": 105.8}, "service_area_allowed": True}
    assert address_ready(street, "pickup") is False


# ---------------------------------------------------------------- L, Q, S: controls, fares, handoff


def test_L_slower_speech_request_is_a_control_not_an_address(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    reply, state = _say(r, "Cháu nói chậm lại nhé")
    assert _slots(state)["pickup"]["status"] == "empty" and not _slots(state)["pickup"].get("raw")
    assert (state.get("conversation_control") or {}).get("command") == "slow"


@pytest.mark.parametrize("question,language", [("Giá bao nhiêu tiền?", "vi"), ("How much is the fare?", "en")])
def test_Q_fare_is_never_invented(mock_runtime, tmp_path, question, language):
    r = _runner(tmp_path)
    reply, state = _say(r, question)
    assert not re.search(r"\d[\d.,]*\s*(?:đ|đồng|vnd|k|nghìn|ngàn)\b", reply, re.I), reply
    if language == "en":
        assert _english(reply), reply


def test_S_english_human_handoff_keeps_context_and_language(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Please pick me up at 15 Le Van Luong, Hanoi")
    reply, state = _say(r, "I want to talk to a human")
    assert state["booking_status"] == "operator_required" and _english(reply), reply
    assert _slots(state)["pickup"].get("raw")


# ---------------------------------------------------------------- P, R: consent and exactly one booking


def test_R_english_booking_is_created_once_and_described_as_a_request(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    for text in ["I need a 4 seat car from 15 Le Van Luong, Hanoi to Hanoi Railway Station now", "Yes", "Yes"]:
        reply, state = _say(r, text)
    assert state["last_bot_action"]["action_type"] == "confirm_booking" and _english(reply), reply
    reply, state = _say(r, "Yes")
    assert state["booking_status"] == "booked" and _english(reply), reply
    assert not re.search(r"driver (?:is|has been) assigned|on (?:the|his|her) way|arriv", reply, re.I)
    with sqlite3.connect(tmp_path / "db.sqlite3") as conn:
        assert conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 1


def test_P_address_yes_is_not_booking_consent_in_english(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    for text in ["I need a 4 seat car from 15 Le Van Luong, Hanoi to Hanoi Railway Station now", "Yes", "Yes"]:
        _reply, state = _say(r, text)
    assert state["booking_status"] != "booked"
    _reply, state = _say(r, "Yes", delivered=False)
    assert state["booking_status"] != "booked"
