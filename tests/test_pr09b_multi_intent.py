"""PR-09B: one spoken turn may ask a question and request a slot change; both are honoured in one commit.

Offline, mock providers. The FAQ answer comes from configured capacities, never invented."""

import sqlite3

import pytest

from src.cli.runner import SessionRunner
from src.config import settings

OTHER = ("pickup", "destination", "pickup_time", "passengers")


@pytest.fixture
def runner(tmp_path):
    r = SessionRunner(phone="0900000902", name="Khách thử", db_path=str(tmp_path / "pr09b.db"))
    r.start_new_session()
    r.handle_turn("Đón tôi tại Hồ Gươm.")
    r.db_file = tmp_path / "pr09b.db"
    return r


def _turn(runner, text):
    before = runner.voice_snapshot()["booking_slots"]
    runner.handle_turn(text)
    state = runner.voice_snapshot()
    return before, state


def _no_booking(runner, state):
    assert state["booking_status"] != "booked" and not state.get("booking_id")
    with sqlite3.connect(str(runner.db_file)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 0


def _unchanged(before, after, names):
    for name in names:
        assert after[name] == before[name], name


def _four_seat_answer(text):
    return f"bốn chỗ tối đa {settings.MAX_PASSENGERS_OTO_4_CHO} hành khách" in text


@pytest.mark.parametrize("text", ["Xe bốn chỗ chở mấy người, cho tôi xe 7 chỗ.",
                                  "Xe bốn chỗ chở mấy người? Cho tôi xe 7 chỗ."],
                         ids=["comma", "question-mark"])
def test_question_then_request_answers_and_changes_the_vehicle(runner, text):
    before, state = _turn(runner, text)
    assert state["booking_slots"]["vehicle_type"]["value"] == "oto_7_cho"
    assert _four_seat_answer(state["final_response_text"])
    _unchanged(before, state["booking_slots"], OTHER)
    _no_booking(runner, state)


def test_request_then_question_still_answers_and_changes_the_vehicle(runner):
    before, state = _turn(runner, "Cho tôi xe 7 chỗ, xe bốn chỗ chở mấy người?")
    assert state["booking_slots"]["vehicle_type"]["value"] == "oto_7_cho"
    assert _four_seat_answer(state["final_response_text"])
    _unchanged(before, state["booking_slots"], OTHER)
    _no_booking(runner, state)


def test_question_with_two_slot_requests_updates_both(runner):
    before, state = _turn(runner, "Xe bốn chỗ chở mấy người, cho tôi xe 7 chỗ, có 3 người.")
    slots = state["booking_slots"]
    assert slots["vehicle_type"]["value"] == "oto_7_cho" and slots["passengers"]["value"] == 3
    assert _four_seat_answer(state["final_response_text"])
    _unchanged(before, slots, ("pickup", "destination", "pickup_time"))
    _no_booking(runner, state)


def test_question_with_an_unclear_clause_changes_nothing(runner):
    before, state = _turn(runner, "Xe bốn chỗ chở mấy người, cái kia thì sao.")
    assert _four_seat_answer(state["final_response_text"])
    _unchanged(before, state["booking_slots"], OTHER + ("vehicle_type",))
    _no_booking(runner, state)


def test_self_correction_in_the_same_turn_keeps_the_last_choice(runner):
    before, state = _turn(runner, "Xe bốn chỗ chở mấy người, cho tôi xe 7 chỗ, à thôi xe 4 chỗ.")
    assert state["booking_slots"]["vehicle_type"]["value"] == "oto_4_cho"
    assert _four_seat_answer(state["final_response_text"])
    _unchanged(before, state["booking_slots"], OTHER)
    _no_booking(runner, state)


@pytest.mark.parametrize("text,negated", [
    ("Xe bảy chỗ chở mấy người, không cần đổi sang xe 7 chỗ.", "không cần đổi sang xe 7 chỗ"),
    ("Không đổi sang xe 7 chỗ nữa.", "Không đổi sang xe 7 chỗ nữa"),
    ("Đừng đổi sang xe 7 chỗ.", "Đừng đổi sang xe 7 chỗ"),
    ("Tôi không muốn chọn xe 7 chỗ.", "không muốn chọn xe 7 chỗ"),
])
def test_clause_split_keeps_a_negation_with_the_change_it_negates(text, negated):
    # Splitting must never leave a bare "đổi sang xe 7 chỗ" clause behind a "không cần"/"đừng" fragment.
    from src.services.utterance import clauses
    parts = clauses(text)
    assert any(negated in part for part in parts), parts
    assert not any(p.strip(" .").lower() in {"không", "không cần", "đừng", "tôi không muốn"} for p in parts), parts


def test_extractor_returns_question_and_update_together():
    from src.core.state import get_initial_booking_slots
    from src.services.nlu.extractor import run_llm_extractor
    result = run_llm_extractor({
        "user_text": "Xe bốn chỗ chở mấy người, cho tôi xe 7 chỗ.", "booking_slots": get_initial_booking_slots(),
        "last_bot_action": {"action_type": "ask_slot", "target_slots": ["pickup"], "metadata": {}},
        "timezone": "Asia/Ho_Chi_Minh", "turn_received_at": "2026-10-17T09:00:00+07:00", "booking_revision": 0})
    assert "ask_question" in result["intents"] and result["questions"]
    assert all("cho tôi" not in q.lower() for q in result["questions"])
    assert [(u["slot_name"], u["value"]) for u in result["extracted_slots"]] == [("vehicle_type", "oto_7_cho")]
