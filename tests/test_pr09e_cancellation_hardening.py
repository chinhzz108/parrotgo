"""PR-09E: bounded provisional updates, repeated ambiguity and checkpoint compatibility while a cancellation
question is pending. Offline, mock providers."""

import json
import sqlite3

import pytest

from src.cli.runner import SessionRunner
from src.db.dashboard_migrations import migrate_dashboard
from src.db.sqlite_manager import SQLiteManager
from tests.test_pr09d_cancellation_safety import SLOTS, _asks_resume_or_cancel, _bookings, _pending, _say, _slots_equal


@pytest.fixture
def runner(tmp_path):
    path = tmp_path / "pr09e.db"
    SQLiteManager(str(path))
    migrate_dashboard(str(path))
    r = SessionRunner(phone="0900000905", name="Khách thử", db_path=str(path))
    r.start_new_session()
    r.db_file = path
    return r


def _held(state):
    return state.get("cancel_held_updates") or []


def _held_bytes(state):
    return len(json.dumps(_held(state), ensure_ascii=False).encode("utf-8"))


def _support_choice(state):
    action = state["last_bot_action"]
    return (state["booking_status"] == "cancel_pending" and action["action_type"] == "confirm_cancel"
            and (action.get("metadata") or {}).get("type") == "cancel_support_choice")


# ---------------------------------------------------------------- bounded provisional storage


def test_twenty_ambiguous_turns_keep_held_data_bounded(runner):
    from src.core.nodes.cancel_gate import MAX_HELD_BYTES, MAX_HELD_ITEMS
    _pending(runner, "Cho tôi xe 4 chỗ.")
    sizes = []
    for line in ["Cho tôi xe 7 chỗ.", "Có 3 người.", "Cho tôi xe 4 chỗ.", "Đón tại 15 Lê Văn Lương, Hà Nội."] * 5:
        state = _say(runner, line)
        sizes.append(len(_held(state)))
    assert max(sizes) <= MAX_HELD_ITEMS and _held_bytes(state) <= MAX_HELD_BYTES
    assert sizes[-1] == sizes[3]        # after one round of each slot the store stops growing
    assert state["booking_status"] == "cancel_pending" and _bookings(runner) == 0


def test_latest_vehicle_wins_on_resume(runner):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    _say(runner, "Cho tôi xe 7 chỗ.")
    _say(runner, "Cho tôi xe 4 chỗ.")
    state = _say(runner, "Tiếp tục đặt xe.")
    assert state["booking_status"] == "collecting" and state["booking_slots"]["vehicle_type"]["value"] == "oto_4_cho"


def test_only_the_last_pickup_is_resolved_and_applied(runner):
    _pending(runner)
    # Numbered addresses: a bare POI after "Đón tại" is routed to a role question while confirm_cancel is pending (B8).
    for line in ["Đón tại 15 Lê Văn Lương, Hà Nội.", "Đón tại 12 Cầu Giấy, Hà Nội.", "Đón tại 22 Báo Khánh, Hà Nội."]:
        state = _say(runner, line)
        assert not (state.get("map_service_result") or {}).get("addresses")    # no map call before resume
    assert [u["slot_name"] for u in _held(state)].count("pickup") == 1
    state = _say(runner, "Tiếp tục đặt xe.")
    assert "22 Báo Khánh" in (state["booking_slots"]["pickup"]["raw"] or "")


def test_stopover_operations_keep_their_order_and_meaning():
    from src.core.nodes.cancel_gate import merge_held
    def op(value, operation):
        return {"slot_name": "stopovers", "value": value, "source_text": str(value), "metadata": {"operation": operation}}
    held = merge_held([], [op(["Hồ Gươm"], "append")])
    held = merge_held(held, [op(["Văn Miếu"], "append")])
    assert [u["value"] for u in held] == [["Hồ Gươm"], ["Văn Miếu"]]
    held = merge_held(held, [op(["Lăng Bác"], "replace")])            # a replace supersedes earlier stopover edits
    assert [(u["value"], u["metadata"]["operation"]) for u in held] == [(["Lăng Bác"], "replace")]
    held = merge_held(held, [op([], "clear"), op(["Hồ Tây"], "append")])
    assert [(u["value"], u["metadata"]["operation"]) for u in held] == [([], "clear"), (["Hồ Tây"], "append")]
    vehicle = {"slot_name": "vehicle_type", "value": "oto_7_cho", "source_text": "7 chỗ", "metadata": {"operation": "replace"}}
    held = merge_held(held, [vehicle])
    assert [u["slot_name"] for u in held] == ["stopovers", "stopovers", "vehicle_type"]


def test_overflow_keeps_existing_data_and_says_so(runner):
    from src.core.nodes.cancel_gate import MAX_STOPOVER_OPS
    _pending(runner, "Cho tôi xe 4 chỗ.")
    _say(runner, "Cho tôi xe 7 chỗ.")
    before_held = None
    for i in range(MAX_STOPOVER_OPS + 2):
        state = _say(runner, f"Thêm điểm dừng ghé qua số {i + 1} Tràng Tiền, Hà Nội.")
        if i == MAX_STOPOVER_OPS - 1:
            before_held = _held(state)
    assert _held(state) == before_held                                  # nothing already held is dropped
    assert any(u["slot_name"] == "vehicle_type" for u in _held(state))
    assert state.get("cancel_hold_overflow") and "chưa ghi nhận thêm" in state["final_response_text"]
    assert state["booking_status"] == "cancel_pending" and not state["is_terminal"] and _bookings(runner) == 0


# ---------------------------------------------------------------- repeated ambiguity


def test_third_ambiguous_turn_offers_support_choice_without_deciding(runner):
    before = _pending(runner, "Cho tôi xe 4 chỗ.")
    first = _say(runner, "Cho tôi xe 7 chỗ.")
    second = _say(runner, "Có 3 người.")
    assert _asks_resume_or_cancel(first) and _asks_resume_or_cancel(second)
    third = _say(runner, "Đón tại Hồ Gươm.")
    assert _support_choice(third) and "tổng đài viên" in third["final_response_text"]
    assert third["booking_status"] == "cancel_pending" and _slots_equal(third, before) and _bookings(runner) == 0
    fourth = _say(runner, "Xe 4 chỗ nhé.")
    assert _support_choice(fourth) and fourth["booking_status"] == "cancel_pending"   # stays, never alternates


@pytest.mark.parametrize("answer,status", [("Tiếp tục đặt xe.", "collecting"), ("Hủy đi.", "canceled"),
                                           ("Cho tôi gặp tổng đài viên.", "operator_required")])
def test_clear_answer_after_support_choice_decides_and_resets(runner, answer, status):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    for line in ["Cho tôi xe 7 chỗ.", "Có 3 người.", "Đón tại Hồ Gươm."]:
        _say(runner, line)
    state = _say(runner, answer)
    assert state["booking_status"] == status and not state.get("cancel_ambiguity_count") and not _held(state)
    if status == "collecting":
        assert state["booking_slots"]["vehicle_type"]["value"] == "oto_7_cho" and state["booking_slots"]["passengers"]["value"] == 3
    assert _bookings(runner) == 0


def test_silence_during_cancel_support_choice_does_not_cancel(runner):
    from src.services.address_dialogue import TIMEOUT_MESSAGE
    _pending(runner, "Cho tôi xe 4 chỗ.")
    for line in ["Cho tôi xe 7 chỗ.", "Có 3 người.", "Đón tại Hồ Gươm."]:
        _say(runner, line)
    state = _say(runner, TIMEOUT_MESSAGE)
    assert state["booking_status"] == "cancel_pending" and _bookings(runner) == 0


# ---------------------------------------------------------------- voice interruption


def test_cancel_spoken_over_an_unfinished_resume_question_does_not_cancel(runner):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    held = _held(_say(runner, "Cho tôi xe 7 chỗ."))
    with sqlite3.connect(str(runner.db_file)) as conn:
        messages = conn.execute("SELECT COUNT(*) FROM session_messages").fetchone()[0]
    state = _say(runner, "Hủy đi.", heard_response_id=None, question_delivered=False)
    assert state["booking_status"] == "cancel_pending" and not state["is_terminal"]
    assert _held(state) == held and _asks_resume_or_cancel(state)
    with sqlite3.connect(str(runner.db_file)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM session_messages").fetchone()[0] == messages + 1
    assert _bookings(runner) == 0


# ---------------------------------------------------------------- checkpoint compatibility


def _resume_in_new_runner(runner, mutate=None):
    with sqlite3.connect(str(runner.db_file)) as conn:
        if mutate:
            saved = json.loads(conn.execute("SELECT checkpoint_json FROM agent_requests WHERE request_id=?",
                                            (runner.db.request_id,)).fetchone()[0])
            mutate(saved)
            conn.execute("UPDATE agent_requests SET checkpoint_json=? WHERE request_id=?",
                         (json.dumps(saved, ensure_ascii=False), runner.db.request_id))
    fresh = SessionRunner(phone="0900000905", name="Khách thử", db_path=str(runner.db_file))
    fresh.start_new_session()
    fresh.resume_request(runner.db.request_id, authorized_session_id=runner.session_id)
    return fresh


def test_reconnect_restores_held_updates_and_resume_applies_them(runner):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    _say(runner, "Cho tôi xe 7 chỗ.")
    fresh = _resume_in_new_runner(runner)
    restored = fresh.voice_snapshot()
    assert restored["booking_status"] == "cancel_pending" and [u["slot_name"] for u in _held(restored)] == ["vehicle_type"]
    state = _say(fresh, "Tiếp tục đặt xe.")
    assert state["booking_status"] == "collecting" and state["booking_slots"]["vehicle_type"]["value"] == "oto_7_cho"


def test_checkpoint_without_the_new_fields_is_handled_fail_closed(runner):
    before = _pending(runner, "Cho tôi xe 4 chỗ.")
    _say(runner, "Cho tôi xe 7 chỗ.")

    def strip(saved):
        for key in ("cancel_held_updates", "cancel_resume_question", "cancel_ambiguity_count", "cancel_hold_overflow"):
            saved.pop(key, None)
    fresh = _resume_in_new_runner(runner, strip)
    state = _say(fresh, "Tiếp tục đặt xe.")
    assert state["booking_status"] == "collecting" and _slots_equal(state, before)    # nothing replayed, nothing invented


def test_stale_writer_cannot_commit_held_updates_after_resume(runner):
    _pending(runner, "Cho tôi xe 4 chỗ.")
    fresh = _resume_in_new_runner(runner)
    turn = runner.begin_voice_turn()
    prepared = runner.prepare_voice_turn("Cho tôi xe 7 chỗ.", turn)
    assert runner.commit_voice_turn(prepared) is None or not _held(fresh.voice_snapshot())
    assert not _held(fresh.voice_snapshot())
