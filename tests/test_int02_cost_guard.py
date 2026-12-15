from concurrent.futures import ThreadPoolExecutor

import pytest


def test_session_budget_reserves_before_provider_call(monkeypatch):
    monkeypatch.setattr("src.services.voice_cost_guard.settings.VOICE_MAX_CALL_DURATION_SECONDS", 60)
    monkeypatch.setattr("src.services.voice_cost_guard.settings.VOICE_MAX_LLM_REQUESTS_PER_SESSION", 1)
    from src.services.voice_cost_guard import VoiceBudgetExhausted, close_session, reserve, start_session

    _, token = start_session()
    try:
        reserve("llm")
        with pytest.raises(VoiceBudgetExhausted):
            reserve("llm")
    finally:
        close_session(token)


def test_shared_budget_is_race_safe(monkeypatch):
    monkeypatch.setattr("src.services.voice_cost_guard.settings.VOICE_MAX_CALL_DURATION_SECONDS", 60)
    monkeypatch.setattr("src.services.voice_cost_guard.settings.VOICE_MAX_TTS_REQUESTS_PER_SESSION", 2)
    from src.services.voice_cost_guard import VoiceBudgetExhausted, close_session, reserve, start_session

    budget, token = start_session()
    try:
        def attempt():
            try:
                budget.reserve("tts")
                return True
            except VoiceBudgetExhausted:
                return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: attempt(), range(20)))
        assert sum(results) == 2
    finally:
        close_session(token)


def test_expired_session_rejects_provider_reservation(monkeypatch):
    monkeypatch.setattr("src.services.voice_cost_guard.settings.VOICE_MAX_CALL_DURATION_SECONDS", 30)
    from src.services.voice_cost_guard import VoiceBudgetExhausted, SessionBudget

    budget = SessionBudget(expires_at=0, limits={"map": 1})
    with pytest.raises(VoiceBudgetExhausted):
        budget.reserve("map")


def test_map_budget_carries_session_limit_into_executor(monkeypatch):
    monkeypatch.setattr("src.services.voice_cost_guard.settings.VOICE_MAX_CALL_DURATION_SECONDS", 60)
    monkeypatch.setattr("src.services.voice_cost_guard.settings.VOICE_MAX_MAP_REQUESTS_PER_SESSION", 1)
    from src.services.map_budget import BudgetExhausted, RequestBudget, use_budget, consume
    from src.services.voice_cost_guard import close_session, start_session

    _, token = start_session()
    try:
        budget = RequestBudget(limit=3)
        def attempt():
            try:
                with use_budget(budget):
                    consume()
                return True
            except Exception:
                return False
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: attempt(), range(8)))
        assert sum(results) == 1
    finally:
        close_session(token)


def test_tts_prewarm_is_disabled_by_default():
    from src.config import Settings

    assert Settings().VOICE_TTS_PREWARM_ENABLED is False
