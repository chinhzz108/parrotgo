"""Synthetic regressions for conversation and voice resilience; no live I/O."""
import asyncio

import pytest

from src.config import settings
from src.core.state import create_initial_state
from src.services.nlu.extractor import run_llm_extractor


def context(text, action=None, **extra):
    state = create_initial_state('test', '0', 'Test', '2026-10-15T16:00:00+07:00')
    return dict(user_text=text, booking_slots=state['booking_slots'], last_bot_action=action or {}, **extra)


@pytest.mark.parametrize('text', ['đi đến đó.', 'Đi đến đấy.', 'chỗ đó là điểm đến', 'đến đó'])
def test_reference_selects_pending_place(text):
    action = {'action_type':'general_reply', 'target_slots':[], 'metadata':{'type':'address_role'}}
    result = run_llm_extractor(context(text, action, pending_address_phrase='Hồ Tây'))
    assert result['extracted_slots'][0]['value'] == 'Hồ Tây'
    assert result['extracted_slots'][0]['slot_name'] == 'destination'


@pytest.mark.parametrize('end', ['.', '?'])
def test_indirect_dispute_never_becomes_address(end):
    result = run_llm_extractor(context('Hà Nội không có AEON Mall à' + end))
    assert result['address_dispute'] and not result['extracted_slots']


def test_discourse_is_removed_but_area_is_kept():
    action = {'action_type':'ask_slot','target_slots':['destination'],'metadata':{}}
    result = run_llm_extractor(context('ý tôi là Hồ Tây ở Tây Hồ', action))
    assert result['extracted_slots'][0]['value'] == 'Hồ Tây ở Tây Hồ'


def test_correction_of_location_question_stays_in_qa():
    result = run_llm_extractor(context('ý tôi là Hồ Tây', pending_location_query='Hồ khác'))
    assert result['intents'] == ['ask_question'] and not result['extracted_slots']
    assert result['questions'] == ['Hồ Tây ở đâu?']


def test_pending_role_blocks_old_booking():
    from src.core.nodes.action_policy import action_policy_node
    state = create_initial_state('test','0','Test','2026-10-15T16:00:00+07:00')
    state.update(pending_address_phrase='Hồ Tây', ready_to_book=True)
    assert action_policy_node(state)['last_bot_action']['metadata']['type'] == 'address_role'
    state.update(pending_address_phrase=None, pending_location_query='synthetic unresolved place')
    assert action_policy_node(state)['last_bot_action']['metadata']['type'] == 'location_query'


@pytest.mark.parametrize('text', ['không đến đó', 'đến đó à?', 'đi đến đấy được không?'])
def test_negative_or_question_is_not_positive_role_selection(text):
    action = {'action_type':'general_reply', 'target_slots':[], 'metadata':{'type':'address_role'}}
    result = run_llm_extractor(context(text, action, pending_address_phrase='Hồ Tây'))
    assert not any((u.get('metadata') or {}).get('role_answer') for u in result['extracted_slots'])


def test_transcript_identity_updates_one_row_without_merging_repeated_turns():
    from src.services.transcript_segments import TranscriptSegments
    segments = TranscriptSegments()
    first = segments.identify('track', None, False)
    assert segments.identify('track', None, False) == first
    assert segments.identify('track', None, True) == first
    assert segments.identify('track', None, True) != first
    assert segments.identify('other', 'sdk-id', True) == 'sdk-id'
    interim = segments.identify('late-id', None, False)
    assert segments.identify('late-id', 'provider-final-id', True) == interim
    assert segments.identify('late-id', 'provider-final-id', True) == interim


def test_output_ack_is_scoped_and_muting_requires_new_playback():
    from src.services.output_delivery import OutputDelivery
    delivery = OutputDelivery(required=True)
    delivery.output_state(True)
    ids = delivery.start('response', 'question')
    delivery.finish()
    assert not delivery.eligible
    assert not delivery.acknowledge({**ids, 'playback_id':'old', 'available':True})
    assert delivery.acknowledge({**ids, 'available':True})
    assert delivery.eligible
    delivery.output_state(False)
    delivery.output_state(True)
    assert not delivery.acknowledge({**ids, 'available':True})
    assert not delivery.eligible
    new_ids = delivery.start('response', 'question')
    assert new_ids['playback_id'] != ids['playback_id']
    assert delivery.acknowledge({**new_ids, 'available':True})
    assert not delivery.eligible
    delivery.finish()
    assert delivery.eligible


def test_runner_bridge_cancellation_keeps_commit_before_invalidation():
    import threading
    from src.services.runner_bridge import RunnerBridge
    def exercise_runner():
        entered, release = threading.Event(), threading.Event()
        calls = []
        class Runner:
            def commit(self):
                entered.set()
                assert release.wait(2)
                calls.append('commit')
            def invalidate(self):
                calls.append('invalidate')
        return Runner(), entered, release, calls
    async def exercise():
        runner, entered, release, calls = exercise_runner()
        bridge = RunnerBridge(runner)
        task = asyncio.create_task(bridge.call('commit'))
        while not entered.is_set():
            await asyncio.sleep(.001)
        task.cancel()
        barrier = asyncio.create_task(bridge.call('invalidate'))
        await asyncio.sleep(.005)
        assert not barrier.done()  # audio event loop is still running
        task.cancel()  # shutdown and interruption may both cancel the caller
        await asyncio.sleep(.005)
        assert not barrier.done()
        release.set()
        await asyncio.gather(task, return_exceptions=True)
        await barrier
        assert calls == ['commit', 'invalidate']
    asyncio.run(exercise())


@pytest.mark.parametrize('partial', ['unfinished tail', ''])
def test_stt_timeout_does_not_commit_partial_or_erase_earlier_final(monkeypatch, partial):
    from test_voice_controller import controller
    from src.services.address_dialogue import TIMEOUT_MESSAGE
    async def exercise():
        c, runner, session, events = controller()
        monkeypatch.setattr(settings, 'VOICE_STT_FINAL_TIMEOUT_SECONDS', .001)
        c.final_parts = ['synthetic finalized prefix']
        c.partial = partial
        c.awaiting_stt_final = True
        accepted = []
        c.launch_process = lambda text, turn: accepted.append(text)
        await c._stt_final_timeout()
        assert accepted == [TIMEOUT_MESSAGE]
        assert c.carry_input == 'synthetic finalized prefix'
        assert not c.partial and not c.final_parts
        c.on_transcript('late obsolete final', True, 'expired')
        assert not c.final_parts
        runner.commit_voice_turn.assert_not_called()
        assert any(e.get('reason') == 'stt_final_timeout' for e in events)
        await c.aclose()
    asyncio.run(exercise())


def test_bounded_prefetch_closes_stream_when_interrupted():
    from contextlib import asynccontextmanager
    from src.services.audio_prefetch import AudioPrefetch
    async def exercise():
        closed = []
        @asynccontextmanager
        async def factory():
            async def frames():
                for value in range(100):
                    yield value
            try:
                yield frames()
            finally:
                closed.append(True)
        segment = AudioPrefetch(factory)
        frames = await segment.audio()
        assert await anext(frames) == 0
        await segment.close()
        assert closed == [True]
        assert segment.queue.qsize() <= 1
    asyncio.run(exercise())


@pytest.mark.parametrize('text,expected', [
    ('Tôi đi 5 người, xe nào phù hợp?', 5),
    ('Nếu tôi đi 5 người thì xe nào phù hợp?', None),
    ('Nếu đi 7 người thì sao, thực tế tôi đi 3 người, xe nào phù hợp?', 3),
])
def test_actual_party_size_excludes_hypothetical_clause(text, expected):
    from src.services.vehicle_advice import stated_passengers
    assert stated_passengers(text) == expected


def test_experimental_flags_stay_disabled_by_default(monkeypatch):
    from src.config import Settings
    for name in ('MAP_PARALLEL_ENABLED', 'STT_ALIAS_ENABLED', 'OUTING_ENABLED'):
        monkeypatch.delenv(name, raising=False)
    baseline = Settings(_env_file=None, APP_ENV='local', DASHBOARD_ENABLED=False, CUSTOMER_AUTH_ENABLED=False)
    assert not baseline.MAP_PARALLEL_ENABLED and not baseline.STT_ALIAS_ENABLED and not baseline.OUTING_ENABLED
    assert baseline.VOICE_STT_FINAL_TIMEOUT_SECONDS == 3
    assert baseline.VOICE_CORE_TIMEOUT_SECONDS == 8
    assert baseline.VOICE_AUDIO_TIMEOUT_SECONDS == 12


def test_two_failed_decisions_offer_support_then_silence_ends(tmp_path, monkeypatch):
    from src.cli.runner import SessionRunner
    from src.services.address_dialogue import TIMEOUT_MESSAGE
    monkeypatch.setattr(settings, 'GEO_DATA_PATH', str(tmp_path / 'places.json'))
    runner = SessionRunner('0', 'Test', db_path=str(tmp_path / 'booking.db'))
    runner.handle_turn('Xin chào')
    runner.handle_turn(TIMEOUT_MESSAGE)
    assert not runner.voice_snapshot()['awaiting_support_choice']
    runner.handle_turn(TIMEOUT_MESSAGE)
    assert runner.voice_snapshot()['awaiting_support_choice']
    assert runner.voice_snapshot()['booking_status'] != 'operator_required'
    runner.handle_turn(TIMEOUT_MESSAGE)
    assert runner.voice_snapshot()['booking_status'] == 'canceled'


def test_delivery_requires_current_ack_and_unmuting_replays_question():
    from test_voice_controller import controller, eventually
    async def exercise():
        c, runner, session, events = controller()
        c.delivery.required = True
        c.delivery.available = True
        c.pending_text = 'Synthetic question?'
        speech = asyncio.create_task(c.speak(c.pending_text, 'response'))
        await eventually(lambda: bool(session.speeches))
        old = dict(c.delivery.current)
        session.speeches[0][2].finish()
        await speech
        assert not c.question_delivered
        c.on_delivery_ack({**old, 'available':True})
        assert c.question_delivered
        c.on_output_state({'protocol':1,'available':False})
        assert not c.question_delivered
        c.on_output_state({'protocol':1,'available':True})
        await eventually(lambda: len(session.speeches) == 2)
        c.on_delivery_ack({**old, 'available':True})
        assert not c.question_delivered
        session.speeches[1][2].finish()
        await eventually(lambda: c.delivery.finished)
        c.on_delivery_ack({**c.delivery.current, 'available':True})
        assert c.question_delivered
        await c.aclose()
    asyncio.run(exercise())


def test_stale_playback_callbacks_cannot_change_new_playback():
    from test_voice_controller import controller
    async def exercise():
        c, runner, session, events = controller()
        c.delivery.start('response', 'new')
        c.playback = 'response'
        c.playback_started_event = asyncio.Event()
        c.remaining_parts = [{'kind':'answer','text':'Synthetic answer.'}]
        c.on_playback_started('old')
        c.on_playback_progress(0, 1, 'old')
        c.on_playback_finished(True, 'Synthetic ', 'old')
        assert not c.playback_started_event.is_set()
        assert c.remaining_parts[0]['text'] == 'Synthetic answer.'
        assert not events
        await c.aclose()
    asyncio.run(exercise())


def test_mic_muted_is_not_reported_as_stalled_recognition(monkeypatch):
    from test_voice_controller import controller
    async def exercise():
        c, runner, session, events = controller()
        monkeypatch.setattr(settings, 'VOICE_STT_PROGRESS_TIMEOUT_SECONDS', .001)
        c.user_speaking = True
        c.input_muted = True
        await c._stt_progress_timeout()
        assert not events
        c.input_muted = False
        await c._stt_progress_timeout()
        assert any(e['type'] == 'voice_health' and e['status'] == 'stt_stalled' for e in events)
        await c.aclose()
    asyncio.run(exercise())


def test_terminal_wait_preserves_progressing_audio_but_bounds_stalled_audio(monkeypatch):
    from time import perf_counter
    from test_voice_controller import controller
    async def exercise():
        c, runner, session, events = controller()
        monkeypatch.setattr(settings, 'VOICE_CLOSE_TIMEOUT_SECONDS', .03)
        c.playback = 'response'
        waiter = asyncio.create_task(c.wait_for_terminal_playout())
        for _ in range(5):
            await asyncio.sleep(.01)
            c.last_output_progress = perf_counter()
        assert not waiter.done()  # healthy audio may exceed the idle budget
        await asyncio.wait_for(waiter, .2)  # no further progress eventually closes
        await c.aclose()
    asyncio.run(exercise())


def test_missing_final_while_bot_speaks_settles_old_playback_before_retry(monkeypatch):
    from test_voice_controller import controller, eventually
    from src.services.address_dialogue import TIMEOUT_MESSAGE
    async def exercise():
        c, runner, session, events = controller()
        monkeypatch.setattr(settings, 'VOICE_STT_FINAL_TIMEOUT_SECONDS', .001)
        c.pending_text = 'Synthetic question?'
        speech = c.spawn(c.speak(c.pending_text, 'response'))
        await eventually(lambda: bool(session.speeches))
        c.partial = 'unfinished'
        c.awaiting_stt_final = True
        accepted = []
        c.launch_process = lambda text, turn: accepted.append(text)
        await c._stt_final_timeout()
        assert session.speeches[0][2].interrupted
        await speech
        assert accepted == [TIMEOUT_MESSAGE]
        assert not c.interrupted
        await c.aclose()
    asyncio.run(exercise())


def test_livekit_connection_voice_output_state_does_not_repeat_greeting(monkeypatch):
    import json
    from unittest.mock import Mock, AsyncMock
    from types import SimpleNamespace
    from src import livekit_agent as voice
    from src.services import voice_controller

    async def exercise():
        room_handlers = {}
        session = Mock()
        session.on.side_effect = lambda name: lambda fn: None
        session.start = AsyncMock()
        runner = Mock(session_id=None)
        runner.is_session_terminal.return_value = False
        runner.initialize_greeting.return_value = {'last_bot_action': {'action_type': 'ask_slot', 'target_slots': ['pickup']}}
        cache = SimpleNamespace(warm=AsyncMock(), contains=lambda text: False)
        participant = SimpleNamespace(identity='customer-1', metadata='{}')
        callbacks = []
        ctx = SimpleNamespace(
            connect=AsyncMock(),
            wait_for_participant=AsyncMock(return_value=participant),
            proc=SimpleNamespace(userdata={'vad': Mock()}),
            room=SimpleNamespace(
                name='test-room',
                on=lambda name: lambda fn: room_handlers.setdefault(name, fn),
                local_participant=SimpleNamespace(publish_data=AsyncMock()),
                metadata='{}',
            ),
            shutdown=Mock(),
            add_shutdown_callback=callbacks.append,
        )
        class Speech:
            interrupted = False
            def __await__(self):
                async def done():
                    return None
                return done().__await__()

        say_calls = []
        session.say.side_effect = lambda text, **kw: (say_calls.append(text), Speech())[1]

        monkeypatch.setattr(voice_controller, 'StaticVoiceAudio', lambda: cache)
        monkeypatch.setattr(voice, 'AgentSession', Mock(return_value=session))
        monkeypatch.setattr(voice, 'SessionRunner', Mock(return_value=runner))
        monkeypatch.setattr(voice.azure, 'STT', Mock())
        monkeypatch.setattr(voice.azure, 'TTS', Mock(return_value=SimpleNamespace(aclose=AsyncMock())))
        monkeypatch.setattr(voice, 'admission', Mock())

        entry_task = asyncio.create_task(voice.entrypoint(ctx))
        await asyncio.sleep(0.05)

        on_data = room_handlers.get('data_received')
        assert on_data is not None
        packet = SimpleNamespace(
            participant=participant,
            data=json.dumps({'type': 'voice_output_state', 'protocol': 1, 'available': True}).encode()
        )
        on_data(packet)

        await asyncio.sleep(0.2)
        await entry_task

        assert len(say_calls) == 1
        assert 'Xe đón mình ở đâu ạ?' in say_calls[0]
        for callback in callbacks:
            await callback()

    asyncio.run(exercise())

