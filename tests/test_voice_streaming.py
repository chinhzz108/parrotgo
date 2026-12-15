import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from src.web.application import create_app
from src.web.runtime import lifespan
from src.web.schemas import TTSRequest
from src.web.routes.tts import generate_speech, create_tts_ticket, stream_tts_ticket
from src.services.templates import RESPONSE_TEMPLATES

app = None


def request():
    return Request({'type': 'http', 'app': app, 'method': 'POST', 'path': '/api/tts', 'headers': []})


@pytest.fixture(autouse=True)
def clean_tts(monkeypatch):
    monkeypatch.setitem(globals(), 'app', create_app())
    monkeypatch.setenv('AZURE_SPEECH_KEY', 'test-key')
    monkeypatch.setenv('AZURE_SPEECH_REGION', 'southeastasia')
    app.state.runtime.tts_cache.clear()
    app.state.runtime.tts_tickets.clear()
    yield
    app.state.runtime.tts_cache.clear()
    app.state.runtime.tts_tickets.clear()


def test_first_audio_available_before_complete_synthesis_and_closes_on_cancel():
    async def exercise():
        last = asyncio.Event()
        async def chunks():
            yield b'first'
            await last.wait()
            yield b'last'
        upstream = SimpleNamespace(status_code=200, aiter_bytes=chunks, aclose=AsyncMock())
        app.state.runtime.tts_client = Mock(send=AsyncMock(return_value=upstream))
        response = await generate_speech(TTSRequest(text='private address'), request())
        assert await asyncio.wait_for(anext(response.body_iterator), 0.2) == b'first'
        assert not last.is_set()
        await response.body_iterator.aclose()
        upstream.aclose.assert_awaited_once()
        assert app.state.runtime.tts_cache.get(('southeastasia', 'vi-VN-HoaiMyNeural', 'audio-16khz-128kbitrate-mono-mp3', 'private address', 1.0)) is None
    asyncio.run(exercise())


def test_slow_audio_uses_prosody_and_separate_cache():
    async def exercise():
        async def chunks():
            yield b'audio'
        upstream = SimpleNamespace(status_code=200, aiter_bytes=chunks, aclose=AsyncMock())
        client = Mock(send=AsyncMock(return_value=upstream))
        app.state.runtime.tts_client = client
        text = RESPONSE_TEMPLATES['ask_vehicle_type']
        for rate in (1.0, .85):
            response = await generate_speech(TTSRequest(text=text, speech_rate=rate), request())
            assert b''.join([chunk async for chunk in response.body_iterator]) == b'audio'
            assert f"<prosody rate='{rate}'>" in client.build_request.call_args.kwargs['content'].decode()
        assert client.send.await_count == 2
        cached = await generate_speech(TTSRequest(text=text), request())
        assert cached.body == b'audio'
        assert client.send.await_count == 2
    asyncio.run(exercise())


def test_static_speech_cache_reuses_audio_and_ticket_is_single_use():
    async def exercise():
        async def chunks():
            yield b'first'
            yield b'last'
        upstream = SimpleNamespace(status_code=200, aiter_bytes=chunks, aclose=AsyncMock())
        client = Mock(send=AsyncMock(return_value=upstream))
        app.state.runtime.tts_client = client
        payload = TTSRequest(text=RESPONSE_TEMPLATES['ask_vehicle_type'])
        ticket = await create_tts_ticket(payload, request())
        assert payload.text not in ticket['audio_url']
        token = ticket['audio_url'].rsplit('/', 1)[1]
        response = await stream_tts_ticket(token, request())
        assert b''.join([chunk async for chunk in response.body_iterator]) == b'firstlast'
        with pytest.raises(HTTPException) as expired:
            await stream_tts_ticket(token, request())
        assert expired.value.status_code == 404
        cached = await generate_speech(payload, request())
        assert cached.body == b'firstlast'
        client.send.assert_awaited_once()
    asyncio.run(exercise())


def test_tts_error_is_closed_and_never_exposes_provider_body():
    async def exercise():
        upstream = SimpleNamespace(status_code=401, aclose=AsyncMock())
        app.state.runtime.tts_client = Mock(send=AsyncMock(return_value=upstream))
        with pytest.raises(HTTPException) as error:
            await generate_speech(TTSRequest(text='test'), request())
        assert error.value.status_code == 502
        assert 'test-key' not in str(error.value.detail)
        upstream.aclose.assert_awaited_once()
    asyncio.run(exercise())


def test_server_transport_is_shared_and_closed_at_shutdown():
    async def exercise():
        async with lifespan(app):
            client = app.state.runtime.tts_client
            assert app.state.runtime.tts_client is client
            assert not client.is_closed
        assert client.is_closed
    asyncio.run(exercise())


def test_tts_ticket_expires_without_calling_provider():
    from src.services.ttl_cache import TTLCache

    now = [100.0]
    app.state.runtime.tts_tickets = TTLCache(clock=lambda: now[0])

    async def exercise():
        ticket = await create_tts_ticket(TTSRequest(text="expired speech"), request())
        now[0] += 61
        token = ticket["audio_url"].rsplit("/", 1)[1]
        with pytest.raises(HTTPException) as error:
            await stream_tts_ticket(token, request())
        assert error.value.status_code == 404
        assert app.state.runtime.tts_client is None

    asyncio.run(exercise())


def test_livekit_keeps_audio_open_during_speech_and_processing(monkeypatch):
    from src import livekit_agent as voice
    from src.services import voice_controller

    async def exercise():
        handlers = {}
        session = Mock()
        session.on.side_effect = lambda name: lambda fn: handlers.setdefault(name, fn)
        session.start = AsyncMock()
        runner = Mock(session_id=None)
        runner.is_session_terminal.return_value = False
        cache = SimpleNamespace(warm=AsyncMock(), contains=lambda text: False)
        monkeypatch.setattr(voice_controller, 'StaticVoiceAudio', lambda: cache)
        monkeypatch.setattr(voice, 'AgentSession', Mock(return_value=session))
        monkeypatch.setattr(voice, 'SessionRunner', Mock(return_value=runner))
        monkeypatch.setattr(voice.azure, 'STT', Mock())
        monkeypatch.setattr(voice.azure, 'TTS', Mock(return_value=SimpleNamespace(aclose=AsyncMock())))
        monkeypatch.setattr(voice, 'admission', Mock())
        callbacks = []
        ctx = SimpleNamespace(
            connect=AsyncMock(), wait_for_participant=AsyncMock(return_value=SimpleNamespace(metadata='{}')),
            proc=SimpleNamespace(userdata={'vad': Mock()}),
            room=SimpleNamespace(name='test-room', on=Mock(), local_participant=SimpleNamespace(publish_data=AsyncMock())),
            shutdown=Mock(), add_shutdown_callback=callbacks.append,
        )
        class Speech:
            interrupted = False
            def __await__(self):
                async def done():
                    return None
                return done().__await__()
        session.say.return_value = Speech()
        await voice.entrypoint(ctx)
        session.say.assert_called_once()
        assert session.say.call_args.kwargs['add_to_chat_ctx'] is False
        for state in ('speaking', 'thinking', 'listening'):
            handlers['agent_state_changed'](SimpleNamespace(new_state=state))
            session.input.set_audio_enabled.assert_called_with(True)
        runner.is_session_terminal.return_value = True
        handlers['agent_state_changed'](SimpleNamespace(new_state='listening'))
        for _ in range(100):
            if session.input.set_audio_enabled.call_args.args == (False,):
                break
            await asyncio.sleep(.001)
        session.input.set_audio_enabled.assert_called_with(False)
        handlers['close'](None)
        for callback in callbacks:
            await callback()
    asyncio.run(exercise())


def test_worker_prewarm_owns_http_transport_and_does_not_commit_fake_turn(monkeypatch):
    from src import livekit_agent as voice
    from src.services import voice_controller
    runner = Mock()
    cache = SimpleNamespace(warm=AsyncMock())
    tts = SimpleNamespace(aclose=AsyncMock())
    factory = Mock(return_value=tts)
    monkeypatch.setattr(voice, 'SessionRunner', Mock(return_value=runner))
    monkeypatch.setattr(voice.silero.VAD, 'load', Mock())
    monkeypatch.setattr(voice.azure, 'TTS', factory)
    monkeypatch.setattr(voice_controller, 'StaticVoiceAudio', lambda: cache)
    monkeypatch.setattr(voice.settings, 'VOICE_TTS_PREWARM_ENABLED', True)
    proc = SimpleNamespace(userdata={})
    voice.prewarm(proc)
    assert proc.userdata['static_voice_audio'] is cache
    cache.warm.assert_awaited_once()
    assert factory.call_args.kwargs['http_session'].closed
    runner.handle_turn.assert_not_called()
