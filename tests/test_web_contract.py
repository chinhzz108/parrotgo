"""Public contract and runtime isolation across the Web module extraction."""

import asyncio
import json
from pathlib import Path
from unittest.mock import Mock

from src.web.application import create_app
from src.web.runtime import WebRuntime


def test_openapi_matches_pre_refactor_contract():
    expected = json.loads(
        (Path(__file__).parent / "fixtures/web_openapi.json").read_text(
            encoding="utf-8"
        )
    )
    actual = create_app().openapi()
    assert actual['components']['schemas']['CreateSessionRequest']['properties'].pop('start_typed') == {'type':'boolean','title':'Start Typed','default':False}
    rate = actual['components']['schemas']['TTSRequest']['properties'].pop('speech_rate')
    assert rate == {'type':'number', 'maximum':2.0, 'minimum':0.5, 'title':'Speech Rate', 'default':1.0}
    turn = actual['components']['schemas']['TurnRequest']
    assert turn['required'] == ['message']
    assert turn['properties'].pop('heard_response_id')['anyOf'] == [{'type':'string'}, {'type':'null'}]
    assert turn['properties'].pop('question_delivered')['anyOf'] == [{'type':'boolean'}, {'type':'null'}]
    assert actual == expected  # All previous routes/fields remain identical.


def test_apps_do_not_share_session_or_tts_state():
    first, second = create_app(), create_app()
    a, b = first.state.runtime, second.state.runtime
    assert a is not b
    assert a.admission is b.admission  # Capacity must still be shared by default.
    a.sessions["one"] = {"example": True}
    a.tts_tickets.put("ticket", {"text": "test"}, 60)
    a.tts_cache.put("audio", b"test", 60)
    assert b.sessions == {}
    assert b.tts_tickets.get("ticket") is None
    assert b.tts_cache.get("audio") is None


def test_reaper_keeps_locked_or_active_session_and_removes_expired():
    async def exercise():
        admission = Mock()
        admission.is_active.side_effect = lambda lease, kind: lease == "active"
        runtime = WebRuntime(admission_store=admission)
        locked = asyncio.Lock()
        await locked.acquire()
        runtime.sessions.update(
            {
                "locked": {"lease_id": "locked", "lock": locked},
                "active": {"lease_id": "active", "lock": asyncio.Lock()},
                "expired": {"lease_id": "expired", "lock": asyncio.Lock()},
            }
        )
        runtime.reap_expired_sessions()
        assert set(runtime.sessions) == {"locked", "active"}
        locked.release()
        runtime.reap_expired_sessions()
        assert set(runtime.sessions) == {"active"}

    asyncio.run(exercise())


def test_compatibility_facades_use_same_implementations():
    from src import livekit_agent
    from src.services import llm_extractor, vietmap_client
    from src.services.maps import client
    from src.services.nlu import errors, extractor, mock, prompt, providers, rules
    from src.web import server
    from src.web.presentation import extract_booking_state
    from src.web.schemas import CreateSessionRequest

    assert llm_extractor.run_llm_extractor is extractor.run_llm_extractor
    assert llm_extractor.ExtractorServiceError is errors.ExtractorServiceError
    assert llm_extractor.mock_extract is mock.mock_extract
    assert llm_extractor._build_live_prompt is prompt._build_live_prompt
    assert llm_extractor._focused_address_reply is rules._focused_address_reply
    assert llm_extractor._provider_cooldowns is providers._provider_cooldowns
    assert vietmap_client.VietmapClient is client.VietmapClient
    assert vietmap_client.vietmap_client is client.vietmap_client
    assert server.CreateSessionRequest is CreateSessionRequest
    assert server.extract_booking_state is extract_booking_state
    assert callable(livekit_agent.entrypoint)
    assert server.app.state.runtime is not None
    assert not hasattr(server, "sessions_db")
