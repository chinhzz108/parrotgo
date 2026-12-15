"""PROD-03: read-only post-booking support on a live voice call (offline, real runner and SQLite, fake LiveKit)."""
import asyncio
import sqlite3
from time import monotonic

import pytest

from src.config import settings
from src.services.voice_controller import VoiceController
from tests.test_loc01_location_bilingual import mock_runtime  # noqa: F401
from tests.test_prod03_journeys import FORBIDDEN, _booked, _bookings
from tests.test_voice_controller import Session, eventually, fast  # noqa: F401


def _rows(tmp_path):
    with sqlite3.connect(tmp_path / "db.sqlite3") as conn:
        return conn.execute("select booking_id, status, dispatch_status, slots_json, booking_revision from bookings").fetchall()


def _support(tmp_path, *, enter=True):
    runner, _, state = _booked(tmp_path)
    session, events = Session(), []
    c = VoiceController(session, runner, events.append)
    session.controller = c
    c.terminal = True
    c.notify_terminal(state)
    c.terminal_delivery["finished"] = True          # the booked result was played and acknowledged
    closes = []
    c.terminal_callback = lambda reason="request completed": closes.append(reason)
    if enter:
        assert c.enter_support_mode()
    return c, runner, session, events, closes, state


async def _speak_turn(c, session, text, segment):
    before = len(session.speeches)
    c.on_speech_start()
    c.on_transcript(text, True, segment)
    c.on_speech_end()
    await eventually(lambda: len(session.speeches) > before)
    session.speeches[-1][2].finish()
    await eventually(lambda: c.playback is None)
    return session.speeches[-1][0]


def test_status_questions_on_the_call_are_read_only(mock_runtime, fast, tmp_path):
    async def exercise():
        c, runner, session, events, closes, state = _support(tmp_path)
        rows = _rows(tmp_path)
        replies = [await _speak_turn(c, session, text, f"s{i}") for i, text in
                   enumerate(["Khi nào tài xế đến?", "Giá bao nhiêu tiền?", "Biển số xe là gì?"])]
        for reply in replies:
            assert state["booking_reference"] in reply and state["booking_id"] not in reply, reply
            assert not any(w in reply.lower() for w in FORBIDDEN), reply
        assert "chưa có thông tin tài xế" in replies[0]
        assert _rows(tmp_path) == rows and _bookings(tmp_path) == 1
        after = runner.voice_snapshot()
        assert after["turn_index"] == state["turn_index"] and after["booking_slots"] == state["booking_slots"]
        assert [e["kind"] for e in events if e.get("type") == "post_booking_support"] == ["status"] * 3
        assert not closes and c.support_mode
        runner.prepare_voice_turn = None             # the booking graph is never used in support mode
        await c.aclose()
    asyncio.run(exercise())


def test_repeated_confirmations_and_duplicate_stt_finals_never_book_again(mock_runtime, fast, tmp_path):
    async def exercise():
        c, runner, session, _, _, state = _support(tmp_path)
        reply = await _speak_turn(c, session, "Đúng rồi, đặt đi", "dup")
        assert "không tạo thêm đơn" in reply
        spoken = len(session.speeches)
        c.on_speech_start()
        c.on_transcript("Đúng rồi, đặt đi", True, "dup")   # the same STT final delivered again
        c.on_speech_end()
        await asyncio.sleep(.05)
        assert len(session.speeches) == spoken and runner.post_booking_turns.count("confirm") == 1
        await _speak_turn(c, session, "Ừ đúng rồi", "again")
        assert _bookings(tmp_path) == 1
        await c.aclose()
    asyncio.run(exercise())


def test_change_cancel_and_human_requests_go_to_staff_without_mutation(mock_runtime, fast, tmp_path):
    async def exercise():
        c, runner, session, _, _, _ = _support(tmp_path)
        rows = _rows(tmp_path)
        for i, text in enumerate(["Hủy đơn giúp tôi", "Đổi điểm đến sang 12 Cầu Giấy", "Cho tôi gặp nhân viên"]):
            reply = await _speak_turn(c, session, text, f"m{i}")
            assert "nhân viên" in reply and "chưa chuyển máy trực tiếp được" in reply, reply
        assert runner.post_booking_turns == ["cancel", "change", "human"]
        assert _rows(tmp_path) == rows and _rows(tmp_path)[0][1:3] == ("confirmed", "not_integrated")
        await c.aclose()
    asyncio.run(exercise())


def test_barge_in_keeps_support_mode_and_stale_answers_are_dropped(mock_runtime, fast, tmp_path):
    async def exercise():
        c, runner, session, _, closes, _ = _support(tmp_path)
        c.on_speech_start()
        c.on_transcript("Khi nào tài xế đến?", True, "b1")
        c.on_speech_end()
        await eventually(lambda: len(session.speeches) == 1)
        # The caller interrupts the answer with a new question.
        reply = await _speak_turn(c, session, "Hủy đơn giúp tôi", "b2")
        assert c.support_mode and not c.terminal and not closes
        assert "chưa bị hủy" in reply             # Sprint 04: recorded for staff, booking unchanged
        stale = c.current_turn - 1
        spoken = len(session.speeches)
        await c._support_turn("Khi nào tài xế đến?", stale)
        assert len(session.speeches) == spoken            # an answer for a superseded turn is never played
        await c.aclose()
    asyncio.run(exercise())


def test_support_ends_when_idle_or_after_the_turn_limit(mock_runtime, fast, tmp_path, monkeypatch):
    async def exercise():
        monkeypatch.setattr(settings, "VOICE_POST_BOOKING_IDLE_SECONDS", .02)
        c, *_rest, closes, _ = _support(tmp_path / "idle")
        await eventually(lambda: closes)
        assert closes == ["post-booking support idle"] and c.terminal and not c.support_mode
        assert not c.enter_support_mode()                 # once ended, the call closes; support never restarts
        await c.aclose()

        monkeypatch.setattr(settings, "VOICE_POST_BOOKING_IDLE_SECONDS", 100)
        monkeypatch.setattr(settings, "VOICE_POST_BOOKING_MAX_TURNS", 1)
        c, runner, session, _, closes, _ = _support(tmp_path / "limit")
        await _speak_turn(c, session, "Khi nào tài xế đến?", "l1")
        await eventually(lambda: closes)
        assert closes == ["post-booking support turn limit"] and c.terminal
        c.on_transcript("Giá bao nhiêu?", True, "l2")          # input after the end is ignored
        await asyncio.sleep(.05)
        assert runner.post_booking_turns == ["status"]
        await c.aclose()
    for name in ("idle", "limit"):
        (tmp_path / name).mkdir()
    asyncio.run(exercise())


def test_deadline_disconnect_and_flag_bound_support(mock_runtime, fast, tmp_path, monkeypatch):
    async def exercise():
        c, runner, session, *_ = _support(tmp_path / "deadline", enter=False)
        c.session_deadline = monotonic() - 1
        assert not c.enter_support_mode()
        await c.aclose()

        c, runner, session, *_ = _support(tmp_path / "late")
        c.session_deadline = monotonic() - 1               # the 180-second deadline passes during support
        await c._support_turn("Khi nào tài xế đến?", c.current_turn)
        assert not session.speeches and runner.post_booking_turns == []
        await c.aclose()

        c, runner, session, *_ = _support(tmp_path / "disconnect")
        await c.aclose()                                    # caller hung up
        assert not c.enter_support_mode()
        await c._support_turn("Khi nào tài xế đến?", c.current_turn)
        assert not session.speeches

        monkeypatch.setattr(settings, "VOICE_POST_BOOKING_SUPPORT_ENABLED", False)
        c, *_ = _support(tmp_path / "off", enter=False)
        assert not c.enter_support_mode()
        await c.aclose()
    for name in ("deadline", "late", "disconnect", "off"):
        (tmp_path / name).mkdir()
    asyncio.run(exercise())


@pytest.mark.parametrize("change", [{"acknowledged": False}, {"failed": True}, {"booking_status": "canceled"}])
def test_support_requires_a_delivered_booked_result(mock_runtime, tmp_path, change):
    async def exercise():
        c, *_ = _support(tmp_path, enter=False)
        c.terminal_delivery.update(change)
        assert not c.enter_support_mode() and c.terminal
        await c.aclose()
    asyncio.run(exercise())


def test_agent_closes_only_after_support_ends():
    """The agent enters support after a delivered result and closes when the controller calls back."""
    import inspect
    from src import livekit_agent
    source = inspect.getsource(livekit_agent.entrypoint)
    assert "delivery_reason == 'delivered' and controller.enter_support_mode()" in source
    assert "terminal_close_task = None" in source
