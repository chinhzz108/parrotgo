"""PR-09C: the offline (mock) parser must not turn cancellation, repeat requests, small talk or negation into slot
updates. Live extraction is unaffected: these utterances reach the LLM. Offline, mock providers."""

import sqlite3

import pytest

from src.cli.runner import SessionRunner
from src.core.state import get_initial_booking_slots
from src.testing.robustness.corpus import DESTINATION, PICKUP

SLOTS = ("pickup", "destination", "pickup_time", "vehicle_type", "passengers")


@pytest.fixture
def runner(tmp_path):
    r = SessionRunner(phone="0900000903", name="Khách thử", db_path=str(tmp_path / "pr09c.db"))
    r.start_new_session()
    r.db_file = tmp_path / "pr09c.db"
    return r


def _turn(runner, text):
    before = runner.voice_snapshot().get("booking_slots") or get_initial_booking_slots()
    runner.handle_turn(text)
    state = runner.voice_snapshot()
    return before, state


def _changed(before, state):
    return [name for name in SLOTS if state["booking_slots"][name] != before[name]]


def _bookings(runner):
    with sqlite3.connect(str(runner.db_file)) as conn:
        return conn.execute("SELECT status, COUNT(*) FROM bookings GROUP BY status").fetchall()


# ---------------------------------------------------------------- A. cancellation


@pytest.mark.parametrize("prelude,text", [([], "Hủy yêu cầu đặt xe."),
                                          (["Cho tôi xe 4 chỗ."], "Tôi muốn hủy yêu cầu đặt xe.")],
                         ids=["fresh", "after-vehicle"])
def test_cancel_request_asks_for_confirmation_without_touching_slots(runner, prelude, text):
    for line in prelude:
        runner.handle_turn(line)
    before, state = _turn(runner, text)
    assert "cancel" in state["intents"] and state["booking_status"] == "cancel_pending"
    assert state["last_bot_action"]["action_type"] == "confirm_cancel"
    assert _changed(before, state) == [] and _bookings(runner) == []


def test_confirmed_cancel_ends_the_request_without_a_booking(runner):
    runner.handle_turn("Cho tôi xe 4 chỗ.")
    runner.handle_turn("Hủy yêu cầu đặt xe.")
    _, state = _turn(runner, "Đúng rồi.")
    assert state["booking_status"] == "canceled" and _bookings(runner) == []


def test_cancel_after_a_confirmed_booking_is_not_a_voice_turn(runner):
    # The voice session is terminal once booked; cancelling a confirmed booking belongs to the operator dashboard.
    for line in ["Xe 4 chỗ, có 2 người, đi ngay bây giờ.", f"Đón tôi tại {PICKUP}.", "Đúng rồi.",
                 f"Tôi muốn đến {DESTINATION}.", "Đúng rồi.", "Đúng rồi."]:
        runner.handle_turn(line)
    assert runner.voice_snapshot()["booking_status"] == "booked"
    assert runner.prepare_voice_turn("Hủy yêu cầu đặt xe.", runner.begin_voice_turn()) is None
    assert runner.voice_snapshot()["booking_status"] == "booked" and _bookings(runner) == [("confirmed", 1)]


# ---------------------------------------------------------------- B. repeat request, C. small talk


def test_repeat_request_is_not_an_address(runner):
    runner.handle_turn("Đón tôi sau 30 phút.")
    assert runner.voice_snapshot()["last_bot_action"]["target_slots"] == ["pickup"]
    before, state = _turn(runner, "Cho tôi nghe lại thông tin.")
    assert "repeat_request" in state["intents"]
    assert _changed(before, state) == [] and _bookings(runner) == []


def test_small_talk_with_a_day_word_is_not_a_pickup_time(runner):
    runner.handle_turn("Cho tôi xe 4 chỗ.")
    before, state = _turn(runner, "Hôm nay trời đẹp nhỉ.")
    assert _changed(before, state) == [] and _bookings(runner) == []


# ---------------------------------------------------------------- D. negation


@pytest.mark.parametrize("text", ["Không cần đổi sang xe 7 chỗ.",
                                  "Xe bảy chỗ chở mấy người, không cần đổi sang xe 7 chỗ."])
def test_negated_vehicle_change_keeps_the_vehicle(runner, text):
    runner.handle_turn("Cho tôi xe 4 chỗ.")
    before, state = _turn(runner, text)
    assert state["booking_slots"]["vehicle_type"]["value"] == "oto_4_cho"
    assert _changed(before, state) == []


# ---------------------------------------------------------------- E. vague time after "đổi sang"


def test_change_to_a_vague_time_is_never_a_destination(runner):
    runner.handle_turn("Cho tôi xe 4 chỗ.")
    before, state = _turn(runner, "Đổi sang chiều nay.")
    slots = state["booking_slots"]
    assert slots["destination"] == before["destination"] and slots["pickup"] == before["pickup"]
    assert slots["vehicle_type"] == before["vehicle_type"]
    # "chiều nay" has no hour: it is held for clarification, never accepted as a pickup time.
    assert slots["pickup_time"]["status"] == "needs_clarification"


# ---------------------------------------------------------------- controls: real data is still captured


@pytest.mark.parametrize("prelude,text,slot,expected", [
    (["Cho tôi xe 4 chỗ."], "Hồ Gươm.", "pickup", "Hồ Gươm"),                    # bare answer to the asked address
    ([], "Đón tôi tại Hồ Gươm.", "pickup", "Hồ Gươm"),
    ([], "Tôi muốn đến 12 Cầu Giấy.", "destination", "12 Cầu Giấy"),
])
def test_addresses_are_still_captured(runner, prelude, text, slot, expected):
    for line in prelude:
        runner.handle_turn(line)
    _, state = _turn(runner, text)
    assert expected in (state["booking_slots"][slot]["raw"] or "")


def test_time_with_an_hour_is_still_captured(runner):
    runner.handle_turn("Cho tôi xe 4 chỗ.")
    _, state = _turn(runner, "Đón tôi lúc 8 giờ sáng mai.")
    assert (state["booking_slots"]["pickup_time"]["value"] or "").endswith("T08:00:00+07:00")
