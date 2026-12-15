import asyncio

import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from src.livekit_agent import _call_deadline_watchdog


def test_call_deadline_closes_controller_audio_and_owned_job():
    async def exercise():
        ctx = SimpleNamespace(shutdown=Mock())
        controller = SimpleNamespace(aclose=AsyncMock())
        session = SimpleNamespace(input=SimpleNamespace(set_audio_enabled=AsyncMock()))
        state = {"requested": False, "lock": asyncio.Lock()}

        await _call_deadline_watchdog(
            ctx, 0.0, {"value": controller}, {"value": session}, state
        )

        controller.aclose.assert_awaited_once()
        session.input.set_audio_enabled.assert_awaited_once_with(False)
        ctx.shutdown.assert_called_once_with(reason="voice call duration exceeded")

    asyncio.run(exercise())


def test_call_deadline_shutdown_is_idempotent_across_racing_watchdogs():
    async def exercise():
        ctx = SimpleNamespace(shutdown=Mock())
        controller = SimpleNamespace(aclose=AsyncMock())
        session = SimpleNamespace(input=SimpleNamespace(set_audio_enabled=AsyncMock()))
        state = {"requested": False, "lock": asyncio.Lock()}
        refs = ({"value": controller}, {"value": session})

        await asyncio.gather(*(
            _call_deadline_watchdog(ctx, 0.0, refs[0], refs[1], state)
            for _ in range(2)
        ))

        controller.aclose.assert_awaited_once()
        session.input.set_audio_enabled.assert_awaited_once_with(False)
        ctx.shutdown.assert_called_once_with(reason="voice call duration exceeded")

    asyncio.run(exercise())


def test_call_deadline_does_not_require_a_controller_during_startup():
    async def exercise():
        ctx = SimpleNamespace(shutdown=Mock())
        state = {"requested": False, "lock": asyncio.Lock()}

        await _call_deadline_watchdog(ctx, 0.0, {"value": None}, {"value": None}, state)

        ctx.shutdown.assert_called_once_with(reason="voice call duration exceeded")

    asyncio.run(exercise())



def test_controller_close_is_idempotent_so_shutdown_cleanup_still_runs():
    """Watchdog closes the controller, then the job shutdown callback closes it again before closing TTS."""
    import asyncio
    from tests.test_voice_controller import controller

    async def exercise():
        c, runner, _session, _events = controller()
        await c.aclose()
        await c.aclose()                       # must not raise: cleanup_voice continues to tts.aclose()
        return c, runner
    c, runner = asyncio.run(exercise())
    assert c.closed and c.session_budget_token is None


def test_runner_refuses_a_booking_commit_after_the_call_deadline(tmp_path, monkeypatch):
    """A prepared, confirmed booking turn is not committed once the call deadline has passed."""
    import sqlite3
    from time import monotonic
    from src.config import settings
    from src.cli.runner import SessionRunner
    for key, value in {"LLM_MODE": "mock", "MAP_MODE": "mock", "RAG_ENABLED": False,
                       "GEO_DATA_PATH": str(tmp_path / "places.json")}.items():
        monkeypatch.setattr(settings, key, value)
    db = tmp_path / "booking.sqlite3"
    runner = SessionRunner(phone="0900000111", name="Khách thử", db_path=str(db))
    runner.start_new_session()
    for text in ["Cho tôi xe 4 chỗ, đón tại 15 Lê Văn Lương, Hà Nội, đi Ga Hà Nội, đi ngay.", "Ừ", "Ừ"]:
        question = runner.voice_snapshot().get("presented_question") or {}
        runner.handle_turn(text, question.get("response_id"), True if question else None)
    question = runner.voice_snapshot()["presented_question"]
    prepared = runner.prepare_voice_turn("Ừ", runner.begin_voice_turn(), question["text"], True)
    assert runner.commit_voice_turn(prepared, deadline=monotonic() - 1) is None
    assert runner.voice_snapshot()["booking_status"] != "booked"
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 0


def test_controller_never_commits_after_the_session_deadline(monkeypatch):
    import asyncio
    from time import monotonic
    from src.config import settings
    from tests.test_voice_controller import controller
    monkeypatch.setattr(settings, "VOICE_FILLER_DELAY_SECONDS", .01)

    async def exercise():
        c, runner, _session, _events = controller()
        c.session_deadline = monotonic() - 1
        c.current_turn = runner.begin_voice_turn()
        c.launch_process("đúng rồi", c.current_turn)
        await asyncio.sleep(.2)
        await c.aclose()
        return runner
    runner = asyncio.run(exercise())
    runner.commit_voice_turn.assert_not_called()


@pytest.mark.parametrize("provider", ["llm", "tts", "map"])
def test_provider_requests_are_rejected_after_the_deadline(provider):
    from time import monotonic
    from src.services.voice_cost_guard import SessionBudget, VoiceBudgetExhausted
    budget = SessionBudget(expires_at=monotonic() - 1, limits={"llm": 24, "tts": 48, "map": 18})
    with pytest.raises(VoiceBudgetExhausted):
        budget.reserve(provider)
    assert budget.used[provider] == 0
