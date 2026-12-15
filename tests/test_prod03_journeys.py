"""PROD-03 customer journeys: targeted re-confirmation after the summary and natural cancel confirmation.
Offline only (mock NLU/maps), text level."""

import sqlite3

import pytest

from tests.test_loc01_location_bilingual import _runner, _say, _slots, mock_runtime  # noqa: F401

FULL = "Cho tôi xe 4 chỗ, đón tại 15 Lê Văn Lương, Hà Nội, đi Ga Hà Nội, đi ngay."


def _to_summary(r):
    for text in [FULL, "Ừ", "Ừ"]:
        reply, state = _say(r, text)
    assert state["last_bot_action"]["action_type"] == "confirm_booking", reply
    return state


def _bookings(tmp_path):
    with sqlite3.connect(tmp_path / "db.sqlite3") as conn:
        return conn.execute("select count(*) from bookings").fetchone()[0]


@pytest.mark.parametrize("change,slot,value", [
    ("Không, đổi sang xe 7 chỗ.", "vehicle_type", "oto_7_cho"),
    ("Không, cho tôi xe 7 chỗ.", "vehicle_type", "oto_7_cho"),
])
def test_changing_vehicle_after_summary_keeps_confirmed_addresses(mock_runtime, tmp_path, change, slot, value):
    r = _runner(tmp_path)
    before = _slots(_to_summary(r))
    reply, state = _say(r, change)
    after = _slots(state)
    assert after[slot]["value"] == value
    assert state.get("pending_address_edits") == [], reply
    assert (state["last_bot_action"].get("metadata") or {}).get("type") != "replace_address", reply
    for name in ("pickup", "destination"):
        assert after[name].get("formatted") == before[name].get("formatted")
    assert state["last_bot_action"]["action_type"] == "confirm_booking", reply
    reply, state = _say(r, "Đúng rồi")
    assert state["booking_status"] == "booked" and _bookings(tmp_path) == 1


def test_open_change_request_after_summary_still_asks_what_to_change(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _to_summary(r)
    reply, state = _say(r, "Không, đổi điểm đến.")
    assert state["booking_status"] != "booked" and _bookings(tmp_path) == 0
    assert "destination" in (state.get("pending_address_edits") or []), reply


@pytest.mark.parametrize("answer", ["Đúng, hủy đi.", "Có, hủy đi", "Phải, hủy luôn", "Đúng rồi, hủy đi ạ"])
def test_affirmative_cancel_answer_cancels_once(mock_runtime, tmp_path, answer):
    r = _runner(tmp_path)
    _say(r, "Cho tôi xe 4 chỗ, đón tại 15 Lê Văn Lương, Hà Nội.")
    _, state = _say(r, "Hủy yêu cầu đặt xe.")
    assert state["booking_status"] == "cancel_pending"
    reply, state = _say(r, answer)
    assert state["booking_status"] == "canceled", reply
    assert _bookings(tmp_path) == 0


def test_affirmative_cancel_answer_to_unheard_question_decides_nothing(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Cho tôi xe 4 chỗ, đón tại 15 Lê Văn Lương, Hà Nội.")
    _say(r, "Hủy yêu cầu đặt xe.")
    _, state = _say(r, "Đúng, hủy đi.", delivered=False)
    assert state["booking_status"] == "cancel_pending"


def test_affirmative_word_alone_is_not_a_cancel_phrase():
    from src.core.nodes.cancel_gate import CANCEL
    assert not CANCEL.fullmatch("Đúng rồi") and not CANCEL.fullmatch("Có") and not CANCEL.fullmatch("Không hủy")


# --- Post-booking support -------------------------------------------------------------------------

def _booked(tmp_path):
    r = _runner(tmp_path)
    _to_summary(r)
    reply, state = _say(r, "Đúng rồi")
    assert state["booking_status"] == "booked" and _bookings(tmp_path) == 1
    return r, reply, state


FORBIDDEN = ("tài xế đang", "tài xế sẽ đến", "phút nữa", "đã điều", "đã thanh toán", "biển số xe là", "giá cuối cùng là")


def test_success_message_is_honest_about_operator_confirmation(mock_runtime, tmp_path):
    _, reply, state = _booked(tmp_path)
    assert state["booking_id"] not in reply
    assert state["booking_reference"] in reply and "Nhân viên điều phối sẽ xác nhận" in reply
    assert "chưa có tài xế" in reply


@pytest.mark.parametrize("question,kind", [
    ("Khi nào tài xế đến?", "status"), ("Tài xế tên gì, biển số bao nhiêu?", "status"),
    ("Giá bao nhiêu tiền?", "status"), ("Đơn của tôi thế nào rồi?", "other"),
])
def test_post_booking_questions_are_answered_from_the_committed_row(mock_runtime, tmp_path, question, kind):
    r, _, before = _booked(tmp_path)
    reply = r.post_booking_turn(question)
    after = r.voice_snapshot()
    assert r.post_booking_turns[-1] == kind and before["booking_reference"] in reply
    assert before["booking_id"] not in reply                                   # the internal UUID is never shown
    assert not any(word in reply.lower() for word in FORBIDDEN), reply
    assert after["booking_slots"] == before["booking_slots"] and after["booking_revision"] == before["booking_revision"]
    assert after["turn_index"] == before["turn_index"]  # the booking graph did not run again
    assert _bookings(tmp_path) == 1


@pytest.mark.parametrize("repeat", ["Đúng rồi", "Ừ", "Ok đặt đi", "Vâng ạ"])
def test_repeated_final_confirmation_is_idempotent(mock_runtime, tmp_path, repeat):
    r, _, state = _booked(tmp_path)
    for _ in range(3):
        reply = r.post_booking_turn(repeat)
    assert "không tạo thêm đơn" in reply and state["booking_reference"] in reply and state["booking_id"] not in reply
    assert _bookings(tmp_path) == 1


@pytest.mark.parametrize("request_text,kind", [("Hủy đơn giúp tôi.", "cancel"), ("Đổi điểm đến sang 12 Cầu Giấy.", "change")])
def test_changing_a_saved_booking_offers_an_operator_and_mutates_nothing(mock_runtime, tmp_path, request_text, kind):
    r, _, before = _booked(tmp_path)
    reply = r.post_booking_turn(request_text)
    assert r.post_booking_turns[-1] == kind and "nhân viên" in reply
    with sqlite3.connect(tmp_path / "db.sqlite3") as conn:
        assert conn.execute("select status, dispatch_status from bookings").fetchall() == [("confirmed", "not_integrated")]
    assert r.voice_snapshot()["booking_slots"] == before["booking_slots"]


def test_post_booking_never_describes_a_dispatch_state_it_does_not_know():
    from src.services.post_booking import post_booking_reply
    _, reply = post_booking_reply("Khi nào tài xế đến?", {"booking_id": "b1", "customer_reference": "PG-0123456789AB",
                                                         "status": "confirmed", "dispatch_status": "accepted"})
    assert "b1" not in reply and "PG-0123456789AB" not in reply and "nhân viên" in reply
    _, reply = post_booking_reply("Khi nào tài xế đến?", None)
    assert "nhân viên" in reply


def test_voice_turns_after_booking_are_refused(mock_runtime, tmp_path):
    r, _, _ = _booked(tmp_path)
    assert r.prepare_voice_turn("Khi nào tài xế đến?", r._voice_epoch) is None


def test_post_booking_support_is_explicit_and_only_for_booked(mock_runtime, tmp_path):
    r, _, _ = _booked(tmp_path)
    with pytest.raises(ValueError):
        r.handle_turn("Khi nào tài xế đến?")  # the terminal guard is unchanged
    assert _bookings(tmp_path) == 1
    (tmp_path / "c").mkdir()
    c = _runner(tmp_path / "c")
    assert c.post_booking_turn("Khi nào tài xế đến?") is None
    _say(c, "Cho tôi xe 4 chỗ, đón tại 15 Lê Văn Lương, Hà Nội.")
    _say(c, "Hủy yêu cầu đặt xe.")
    _say(c, "Đúng rồi")
    assert c.is_session_terminal() and c.post_booking_turn("Khi nào tài xế đến?") is None


def test_post_booking_english(mock_runtime, tmp_path):
    from src.services.post_booking import post_booking_reply
    _, reply = post_booking_reply("When will the driver arrive?", {"booking_id": "b1", "customer_reference": "PG-0123456789AB",
                                                                   "status": "confirmed",
                                                                   "dispatch_status": "not_integrated"}, "en")
    assert "PG-0123456789AB" in reply and "b1" not in reply and "don't have a driver" in reply


# --- Multi-slot extraction ------------------------------------------------------------------------

@pytest.mark.parametrize("text,pickup,destination", [
    ("Đặt xe 4 chỗ từ Times City đến sân bay Nội Bài lúc 7 giờ sáng mai.", "Times City", "sân bay Nội Bài"),
    ("Cho tôi xe 4 chỗ từ 15 Lê Văn Lương, Hà Nội đến Ga Hà Nội, đi ngay.", "15 Lê Văn Lương", "Ga Hà Nội"),
    ("Tôi muốn đến Ga Hà Nội, đón tôi ở 15 Lê Văn Lương, Hà Nội.", "15 Lê Văn Lương", "Ga Hà Nội"),
    ("Đi từ Times City tới Ga Hà Nội", "Times City", "Ga Hà Nội"),
])
def test_route_sentence_captures_both_ends_in_the_right_direction(mock_runtime, tmp_path, text, pickup, destination):
    reply, state = _say(_runner(tmp_path), text)
    slots = _slots(state)
    assert pickup in (slots["pickup"].get("raw") or "") and destination in (slots["destination"].get("raw") or "")
    assert not slots["pickup"].get("verified") and not slots["destination"].get("verified")
    assert state["last_bot_action"]["action_type"] == "confirm_slots" and state["booking_status"] != "booked"


def test_route_sentence_keeps_vehicle_and_time(mock_runtime, tmp_path):
    _, state = _say(_runner(tmp_path), "Đặt xe 4 chỗ từ Times City đến sân bay Nội Bài lúc 7 giờ sáng mai.")
    assert _slots(state)["vehicle_type"]["value"] == "oto_4_cho"
    assert "T07:00" in str(_slots(state)["pickup_time"]["value"])


def test_route_join_is_limited_to_the_rule_parser():
    from src.services.utterance import clauses
    text = "Đặt xe 4 chỗ từ Times City đến sân bay Nội Bài lúc 7 giờ sáng mai."
    assert len(clauses(text)) == 2 and len(clauses(text, join_routes=True)) == 1
    assert clauses("Cho tôi xe 7 chỗ, đến Ga Hà Nội", join_routes=True) == clauses("Cho tôi xe 7 chỗ, đến Ga Hà Nội")


# --- Ambiguous pickup -----------------------------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ("Gần chợ.", "chợ nào"), ("Ở cổng bệnh viện.", "cổng bệnh viện nào"), ("Gần cổng số 2.", "cổng số 2 của địa điểm nào"),
])
def test_generic_landmark_gets_one_targeted_question(mock_runtime, tmp_path, text, expected):
    r = _runner(tmp_path)
    reply, state = _say(r, text)
    assert expected in reply and "tỉnh hoặc thành phố" not in reply
    pickup = _slots(state)["pickup"]
    assert not pickup.get("verified") and pickup.get("status") != "confirmed" and not pickup.get("formatted")
    reply, state = _say(r, text)  # asked once; the existing clarification path takes over
    assert (state["last_bot_action"].get("metadata") or {}).get("type") != "generic_landmark"


@pytest.mark.parametrize("text", ["Tôi không nhớ địa chỉ.", "Tôi không biết địa chỉ chính xác, tôi đang ở gần chợ."])
def test_unknown_address_asks_for_a_nearby_landmark_once(mock_runtime, tmp_path, text):
    r = _runner(tmp_path)
    reply, state = _say(r, text)
    assert (state["last_bot_action"].get("metadata") or {}).get("type") == "nearby_landmark" and "địa điểm dễ thấy" in reply
    reply, state = _say(r, text)
    assert (state["last_bot_action"].get("metadata") or {}).get("type") != "nearby_landmark"


@pytest.mark.parametrize("value", ["Gần chợ Bến Thành", "cổng bệnh viện Bạch Mai", "cổng cấp cứu Bệnh viện E",
                                   "15 Lê Văn Lương", "Times City", "chợ Đồng Xuân"])
def test_named_places_are_not_generic(value):
    from src.services.vague_location import generic_landmark
    assert generic_landmark(value) is None


def test_named_landmark_after_the_question_proceeds_normally(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Gần chợ.")
    reply, state = _say(r, "Chợ Đồng Xuân, Hà Nội")
    assert "chợ nào" not in reply and state["booking_status"] != "booked"
