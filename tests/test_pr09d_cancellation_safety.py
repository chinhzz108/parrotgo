"""PR-09D: cancellation safety while a cancel question is pending (T1-T15). Offline, mock providers.

Policy: an explicit answer decides; booking information alone (or a conflicting "yes, but…") neither cancels nor
changes committed slots. It is held provisionally and replayed through normal extraction/validation on resume."""

import asyncio
import sqlite3

import pytest

from src.cli.runner import SessionRunner
from src.db.sqlite_manager import PersistenceError
from tests.test_voice_controller import fast  # noqa: F401  (fixture re-export: short voice timings)

SLOTS = ("pickup", "destination", "pickup_time", "vehicle_type", "passengers")


@pytest.fixture
def runner(tmp_path):
    r = SessionRunner(phone="0900000904", name="Khách thử", db_path=str(tmp_path / "pr09d.db"))
    r.start_new_session()
    r.db_file = tmp_path / "pr09d.db"
    return r


def _pending(runner, *prelude):
    for line in (*prelude, "Hủy yêu cầu đặt xe."):
        runner.handle_turn(line)
    state = runner.voice_snapshot()
    assert state["booking_status"] == "cancel_pending" and state["last_bot_action"]["action_type"] == "confirm_cancel"
    return state["booking_slots"]


def _say(runner, text, **kwargs):
    runner.handle_turn(text, **kwargs)
    return runner.voice_snapshot()


def _slots_equal(state, before):
    return all(state["booking_slots"][name] == before[name] for name in SLOTS)


def _bookings(runner):
    with sqlite3.connect(str(runner.db_file)) as conn:
        return conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]


def _asks_resume_or_cancel(state):
    action = state["last_bot_action"]
    return (state["booking_status"] == "cancel_pending" and action["action_type"] == "confirm_cancel"
            and (action.get("metadata") or {}).get("type") == "resume_or_cancel"
            and "tiếp tục đặt xe hay hủy" in state["final_response_text"])


# ---------------------------------------------------------------- explicit answers


def test_t1_confirmation_cancels_once(runner):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    state = _say(runner, "Đúng rồi.")
    assert state["booking_status"] == "canceled" and state["is_terminal"] and _bookings(runner) == 0


def test_t2_rejection_resumes_without_changes(runner):
    before = _pending(runner, "Cho tôi xe 4 chỗ.")
    state = _say(runner, "Không.")
    assert state["booking_status"] == "collecting" and _slots_equal(state, before)


def test_t3_explicit_resume_applies_the_requested_update(runner):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    state = _say(runner, "Không hủy nữa, cho tôi xe 7 chỗ.")
    assert state["booking_status"] == "collecting" and state["booking_slots"]["vehicle_type"]["value"] == "oto_7_cho"


# ---------------------------------------------------------------- ambiguous booking information


def test_t4_booking_information_alone_is_held_not_applied(runner):
    before = _pending(runner, "Cho tôi xe 4 chỗ.")
    state = _say(runner, "Cho tôi xe 7 chỗ.")
    assert _asks_resume_or_cancel(state) and _slots_equal(state, before) and _bookings(runner) == 0


def test_t5_several_updates_are_held_together(runner):
    before = _pending(runner)
    state = _say(runner, "Xe 4 chỗ, có 2 người, đi ngay bây giờ.")
    assert _asks_resume_or_cancel(state) and _slots_equal(state, before) and _bookings(runner) == 0


def test_t6_conflicting_yes_with_booking_information_does_not_cancel(runner):
    before = _pending(runner, "Cho tôi xe 4 chỗ.")
    state = _say(runner, "Đúng rồi, cho tôi xe 7 chỗ.")
    assert state["booking_status"] != "canceled" and not state["is_terminal"]
    assert _asks_resume_or_cancel(state) and _slots_equal(state, before)


def test_t7_resume_after_hold_replays_the_held_update(runner):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    _say(runner, "Cho tôi xe 7 chỗ.")
    state = _say(runner, "Tiếp tục đặt xe.")
    assert state["booking_status"] == "collecting" and state["booking_slots"]["vehicle_type"]["value"] == "oto_7_cho"
    assert not state.get("cancel_held_updates")


def test_t8_cancel_after_hold_discards_the_held_update(runner):
    before = _pending(runner, "Cho tôi xe 4 chỗ.")
    _say(runner, "Cho tôi xe 7 chỗ.")
    state = _say(runner, "Hủy đi.")
    assert state["booking_status"] == "canceled" and _slots_equal(state, before)
    assert not state.get("cancel_held_updates") and _bookings(runner) == 0


def test_t8b_plain_yes_to_the_resume_or_cancel_question_is_not_a_decision(runner):
    before = _pending(runner, "Cho tôi xe 4 chỗ.")
    _say(runner, "Cho tôi xe 7 chỗ.")
    state = _say(runner, "Đúng rồi.")
    assert _asks_resume_or_cancel(state) and _slots_equal(state, before)


# ---------------------------------------------------------------- voice lifecycle


def test_t9_duplicate_final_is_processed_once(fast):
    from tests.test_voice_controller import controller, eventually

    async def exercise():
        # A content final (a bare "Đúng rồi." with no pending question is a backchannel and starts no turn).
        c, runner, _session, _events = controller()
        c.on_transcript("Hủy yêu cầu đặt xe.", True, "seg-1")
        await eventually(lambda: runner.prepare_voice_turn.call_count == 1)
        c.on_transcript("Hủy yêu cầu đặt xe.", True, "seg-1")
        await asyncio.sleep(0.05)
        assert runner.prepare_voice_turn.call_count == 1 and runner.commit_voice_turn.call_count <= 1
        await c.aclose()
    asyncio.run(exercise())


def test_t10_answer_to_an_undelivered_cancel_question_does_not_cancel(runner):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    # Barge-in: the caller spoke over the cancellation question, so it was never heard in full.
    state = _say(runner, "Đúng rồi.", heard_response_id=None, question_delivered=False)
    assert state["booking_status"] == "cancel_pending" and not state["is_terminal"]


def test_t11_invalidated_turn_commits_nothing(runner):
    before = _pending(runner, "Cho tôi xe 4 chỗ.")
    snapshot = runner.voice_snapshot()
    turn = runner.begin_voice_turn()
    prepared = runner.prepare_voice_turn("Cho tôi xe 7 chỗ.", turn)
    runner.invalidate_voice_turn()
    assert runner.commit_voice_turn(prepared) is None
    state = runner.voice_snapshot()
    assert state == snapshot and _slots_equal(state, before) and not state.get("cancel_held_updates")


def test_t12_failed_cancel_commit_keeps_the_question_and_retries_once(runner, monkeypatch):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    original = runner.db.persist_turn
    calls = {"n": 0}

    def flaky(state, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise PersistenceError("simulated commit failure")
        return original(state, *args, **kwargs)
    monkeypatch.setattr(runner.db, "persist_turn", flaky)
    state = _say(runner, "Đúng rồi.")
    assert state["booking_status"] == "cancel_pending" and state["persistence_error"] == "commit_failed"
    state = _say(runner, "Đúng rồi.")
    assert state["booking_status"] == "canceled" and calls["n"] == 2 and _bookings(runner) == 0


def test_t13_operator_request_during_cancel_pending_hands_off(runner):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    state = _say(runner, "Cho tôi gặp tổng đài viên.")
    assert state["booking_status"] == "operator_required" and _bookings(runner) == 0
    assert not state.get("cancel_held_updates")


def test_t14_turn_after_cancellation_is_ignored(runner):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    _say(runner, "Đúng rồi.")
    assert runner.prepare_voice_turn("Cho tôi xe 7 chỗ.", runner.begin_voice_turn()) is None
    assert runner.voice_snapshot()["booking_status"] == "canceled"


@pytest.mark.parametrize("answers", [["Cho tôi xe 7 chỗ.", "Tiếp tục đặt xe."],
                                     ["Đúng rồi, cho tôi xe 7 chỗ.", "Không hủy nữa."],
                                     ["Xe 4 chỗ, có 2 người, đi ngay bây giờ.", "Hủy đi."]])
def test_t15_no_booking_without_final_confirmation(runner, answers):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    for line in answers:
        _say(runner, line)
    assert _bookings(runner) == 0 and runner.voice_snapshot()["booking_status"] != "booked"
