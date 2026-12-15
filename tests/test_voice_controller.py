import asyncio
import copy
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from src.config import settings
from src.services.voice_controller import (
    FILLERS,
    StaticVoiceAudio,
    VoiceController,
    classify,
    likely_echo,
)


class Speech:
    def __init__(self):
        self.done = asyncio.get_running_loop().create_future()
        self.interrupted = False

    def __await__(self):
        return asyncio.shield(self.done).__await__()

    def finish(self, interrupted=False):
        self.interrupted = interrupted
        if not self.done.done():
            self.done.set_result(None)


class Session:
    def __init__(self):
        self.output = SimpleNamespace(audio=Mock(can_pause=True))
        self.clear_user_turn = Mock()
        self.speeches = []
        self.controller = None

    def say(self, text, **kwargs):
        speech = Speech()
        self.speeches.append((text, kwargs, speech))
        self.controller.on_playback_started()
        return speech

    def interrupt(self, force=False):
        for _, _, speech in self.speeches:
            speech.finish(True)
        return asyncio.get_running_loop().create_future()


def controller():
    runner = Mock()
    runner.is_session_terminal.return_value = False
    runner.begin_voice_turn.side_effect = iter(range(1, 100))
    runner.prepare_voice_turn.return_value = SimpleNamespace(state={"intents": ["provide_info"]})
    runner.commit_voice_turn.return_value = "Mình đi đâu ạ?"
    runner.voice_snapshot.return_value = {"last_bot_action": {"action_type": "ask_slot", "target_slots": ["destination"]}}
    session, events = Session(), []
    result = VoiceController(session, runner, events.append)
    session.controller = result
    return result, runner, session, events


async def eventually(predicate):
    async def wait():
        while not predicate():
            await asyncio.sleep(.001)
    await asyncio.wait_for(wait(), 2)


def test_interrupted_greeting_is_acknowledged_and_sdk_cannot_cut_it(fast):
    async def exercise():
        c, runner, session, _events = controller()
        runner.prepare_voice_turn.return_value = SimpleNamespace(state={
            'intents': ['ask_question'], 'turn_extracted_slots': []})
        runner.commit_voice_turn.return_value = 'Em nghe rõ ạ. Điểm đến đúng không ạ?'
        c.pending_text = 'Câu cũ không được phát thay lời chào'
        c.current_turn = runner.begin_voice_turn()
        c.launch_process('alo', c.current_turn, True)
        await eventually(lambda: bool(session.speeches))
        assert session.speeches[0][0].startswith('Em nghe rõ')
        assert session.speeches[0][1]['allow_interruptions'] is False
        runner.commit_voice_turn.assert_called_once()
        session.speeches[0][2].finish()
        await c.processing
        await c.aclose()
    asyncio.run(exercise())


def test_echo_guard_recognizes_parrotgo_greeting():
    greeting = 'ParrotGo chào Minh. Xe đón mình ở đâu ạ?'
    assert likely_echo(greeting, greeting)


def test_playback_started_carries_exact_active_segment():
    c, _runner, _session, events = controller()
    c.current_turn = 4
    c.response_id = 'response-4'
    c.playback = 'filler'
    c.active_text = 'Dạ em kiểm tra thông tin ạ.'
    c.delivery.current = {'response_id': 'response-4', 'playback_id': 'playback-4'}
    c.playback_started_event = None
    c.on_playback_started('playback-4')
    event = next(item for item in events if item['type'] == 'voice_playback')
    assert event['phase'] == 'started'
    assert event['text'] == 'Dạ em kiểm tra thông tin ạ.'
    assert event['response_id'] == 'response-4'
    assert event['playback_id'] == 'playback-4'
def test_interrupted_address_detail_requeries_and_only_speaks_new_result(tmp_path, monkeypatch, fast):
    from src.cli.runner import SessionRunner
    from unittest.mock import patch
    monkeypatch.setattr(settings, 'LLM_MODE', 'mock')
    monkeypatch.setattr(settings, 'GEO_DATA_PATH', str(tmp_path / 'places.json'))
    runner = SessionRunner('0', 'Test', db_path=str(tmp_path / 'booking.db'))

    def search(query, **kwargs):
        name = 'Vincom Ocean Park' if 'Ocean Park' in query else 'Vincom Bà Triệu'
        return {'tool_status': 'SUCCESS', 'name': name,
                'components': {'ward': 'Phường Lê Đại Hành', 'province_city': 'Hà Nội'},
                'coords': {'lat': 21.01, 'lng': 105.85}}

    async def exercise():
        with patch('src.services.map_resolver.geo_cache.lookup_address', return_value=[]), patch(
            'src.services.map_resolver.vietmap_client.resolve_address', side_effect=search
        ) as lookup:
            runner.handle_turn('Đi Vincom')
            before = runner.voice_snapshot()['booking_revision']
            c, _dummy, session, _events = controller()
            c.runner = runner
            c.played_text = 'Có phải mình muốn đến Vincom'
            c.pending_text = 'Câu xác nhận Bà Triệu cũ'
            c.question_delivered = False
            c.current_turn = runner.begin_voice_turn()
            c.launch_process('tôi bổ sung là ở Ocean Park', c.current_turn, True)
            await eventually(lambda: bool(session.speeches))
            assert 'Ocean Park' in lookup.call_args.args[0]
            assert 'Bà Triệu' not in lookup.call_args.args[0]
            assert 'Ocean Park' in session.speeches[0][0]
            assert 'Bà Triệu' not in session.speeches[0][0]
            state = runner.voice_snapshot()
            assert state['booking_revision'] > before
            assert state['booking_slots']['destination']['requires_confirmation']
            session.speeches[0][2].finish()
            await c.processing
            await c.aclose()
    asyncio.run(exercise())


@pytest.fixture
def fast(monkeypatch):
    for key, value in {
        "VOICE_DUCK_SECONDS": .005, "VOICE_PAUSE_SECONDS": .01,
        "VOICE_RECOVERY_SECONDS": .03, "VOICE_FILLER_DELAY_SECONDS": .01,
        "VOICE_SHORT_ENDPOINT_SECONDS": .005, "VOICE_ADDRESS_ENDPOINT_SECONDS": .005,
        "ANSWER_WAIT_SECONDS": 100,
    }.items():
        monkeypatch.setattr(settings, key, value)


@pytest.mark.parametrize("text,expected", [("ừm", "backchannel"), ("hiểu rồi", "backchannel"),
    ("ừm, nhưng đổi sang bảy chỗ", "content"), ("khoan", "stop"), ("dừng", "stop"),
    ("không", "content"), ("đúng rồi", "backchannel")])
def test_classifies_whole_utterance(text, expected):
    assert classify(text, overlapping=True) == expected


def test_confirmation_requires_delivered_question():
    action = {"action_type": "confirm_booking"}
    assert classify("đúng rồi", action=action) == "backchannel"
    assert classify("đúng rồi", action=action, question_delivered=True) == "content"
    assert classify("đúng rồi", action=action, question_delivered=True, overlapping=True) == "backchannel"


def test_suggestion_approval_reaches_core_only_after_question_is_delivered():
    action = {"action_type": "ask_slot", "target_slots": ["pickup"], "metadata": {"has_pending_suggestion": True}}
    assert classify("vâng", action=action, question_delivered=True) == "content"
    assert classify("vâng", action=action, question_delivered=False) == "backchannel"
    assert classify("vâng", action=action, question_delivered=True, overlapping=True) == "backchannel"


def test_acknowledgment_after_long_answer_resumes_without_confirming():
    action = {'action_type':'general_reply', 'metadata':{'acknowledgment_resumes':True}}
    assert classify('vâng', action=action) == 'content'
    assert classify('vâng', action=action, overlapping=True) == 'backchannel'


def test_answer_segments_do_not_mark_question_delivered(fast):
    async def exercise():
        c, runner, session, _events = controller()
        question = 'Điểm đón đúng không ạ?'
        runner.commit_voice_turn.return_value = 'Xe bảy chỗ phù hợp. ' + question
        runner.voice_snapshot.return_value = {
            'presented_question':{'text':question,'action':{'action_type':'confirm_slots','target_slots':['pickup']}},
            'response_plan':[{'kind':'answer','text':'Xe bảy chỗ phù hợp.'}, {'kind':'question','text':question}]}
        c.current_turn = runner.begin_voice_turn()
        c.launch_process('Xe nào phù hợp?', c.current_turn)
        for _ in range(50):
            if session.speeches:
                break
            await asyncio.sleep(.01)
        assert session.speeches[0][0] == 'Xe bảy chỗ phù hợp.'
        assert not c.question_delivered
        session.speeches[0][2].finish()
        for _ in range(50):
            if len(session.speeches) == 2:
                break
            await asyncio.sleep(.01)
        assert session.speeches[1][0] == question
        assert not c.question_delivered
        session.speeches[1][2].finish()
        await c.processing
        assert c.question_delivered
        assert c.pending_text == question
        assert c.played_text == 'Xe bảy chỗ phù hợp. ' + question
        assert c.remaining_parts == []
        await c.aclose()
    asyncio.run(exercise())


def test_partial_answer_recovery_keeps_only_unplayed_text(fast):
    async def exercise():
        c, _runner, _session, _events = controller()
        c.playback = 'response'
        c.remaining_parts = [{'kind':'answer','text':'Đã nghe. Chưa nghe.'}, {'kind':'question','text':'Đúng không ạ?'}]
        c.on_playback_finished(True, 'Đã nghe.')
        assert c.recovery_text() == 'Chưa nghe. Đúng không ạ?'
        assert not c.question_delivered
        await c.aclose()
    asyncio.run(exercise())


def test_slow_speech_never_reuses_normal_static_audio(fast):
    from contextlib import asynccontextmanager
    async def exercise():
        c, _runner, _session, _events = controller()
        cache = StaticVoiceAudio()
        cache.audio['test'] = ((b'normal',24000,1,3),)
        c.audio_cache = cache
        @asynccontextmanager
        async def synthesize(text):
            async def chunks():
                yield SimpleNamespace(frame=b'slow')
            yield chunks()
        c.tts = SimpleNamespace(update_options=Mock(), synthesize=synthesize)
        c.speech_rate = .85
        async with c.ready_audio('test') as frames:
            assert [frame async for frame in frames] == [b'slow']
        assert c.tts.update_options.call_args.kwargs['prosody'].rate == .85
        await c.aclose()
    asyncio.run(exercise())


def test_unheard_confirmation_cannot_commit_even_with_other_update(real_runner):
    from test_booking_suggestions import ready_trip
    runner = real_runner
    runner.handle_turn('Xin chào')
    state = runner.voice_snapshot()
    proxy = SimpleNamespace(state=state)
    ready_trip(proxy)
    question = 'Thông tin chuyến đúng chưa ạ?'
    state.update(response_plan=[{'kind':'question','text':question}], presented_question={
        'text':question, 'action':state['last_bot_action'], 'booking_revision':state['booking_revision'], 'response_id':'generated'})
    runner.graph.update_state({'configurable':{'thread_id':runner.session_id}}, state)
    token = runner.begin_voice_turn()
    prepared = runner.prepare_voice_turn('Vâng', token, 'Chưa đọc tới câu hỏi.', False)
    assert prepared.state['booking_status'] != 'booking_pending'
    assert prepared.state['booking_id'] is None


def test_web_voice_requires_current_delivered_response(real_runner):
    from test_booking_suggestions import ready_trip
    runner = real_runner
    runner.handle_turn('Xin chào')
    state = runner.voice_snapshot()
    ready_trip(SimpleNamespace(state=state))
    question = 'Thông tin chuyến đúng chưa ạ?'
    state.update(response_plan=[{'kind':'question','text':question}], presented_question={
        'text':question, 'action':state['last_bot_action'], 'booking_revision':state['booking_revision'], 'response_id':'current'})
    runner.graph.update_state({'configurable':{'thread_id':runner.session_id}}, state)
    runner.handle_turn('Vâng', 'old-response', True)
    snapshot = runner.voice_snapshot()
    assert snapshot['booking_status'] == 'confirming'
    assert snapshot['booking_id'] is None
    current_id = snapshot['presented_question']['response_id']
    runner.handle_turn('Vâng', current_id, False)
    snapshot = runner.voice_snapshot()
    assert snapshot['booking_status'] == 'confirming'
    assert snapshot['booking_id'] is None
    runner.handle_turn('Vâng', snapshot['presented_question']['response_id'], True)
    assert runner.voice_snapshot()['booking_status'] == 'booked'


def test_commit_failure_replaces_success_audio_and_retry_requires_delivery(real_runner, monkeypatch):
    from test_booking_suggestions import ready_trip
    runner = real_runner
    runner.handle_turn('Xin chào')
    state = runner.voice_snapshot()
    ready_trip(SimpleNamespace(state=state))
    question = 'Thông tin chuyến đúng chưa ạ?'
    state.update(response_plan=[{'kind':'question','text':question}], presented_question={
        'text':question, 'action':state['last_bot_action'], 'booking_revision':state['booking_revision'], 'response_id':'current'})
    runner.graph.update_state({'configurable':{'thread_id':runner.session_id}}, state)
    with monkeypatch.context() as patcher:
        patcher.setattr(runner.db, 'persist_turn', Mock(side_effect=sqlite3.OperationalError('offline')))
        reply = runner.handle_turn('Vâng', 'current', True)
    state = runner.voice_snapshot()
    assert state['booking_status'] == 'confirming'
    assert state['persistence_error'] == 'commit_failed'
    assert state['booking_id'] is None and not state['is_terminal']
    assert 'thành công' not in reply
    assert state['response_plan'][0]['text'] == reply
    retry_id = state['presented_question']['response_id']
    assert retry_id and retry_id != 'current'
    assert state['response_plan'][0]['response_id'] == retry_id
    runner.handle_turn('Vâng', retry_id, False)
    state = runner.voice_snapshot()
    assert state['booking_status'] == 'confirming' and state['booking_id'] is None
    runner.handle_turn('Vâng', state['presented_question']['response_id'], True)
    assert runner.voice_snapshot()['booking_status'] == 'booked'


def test_backchannel_and_empty_overlap_resume_without_core(fast):
    async def exercise():
        c, runner, session, _events = controller()
        c.pending_text = "Địa chỉ này đúng chưa ạ?"
        speech = c.spawn(c.speak("Địa chỉ này đúng chưa ạ?", "response"))
        await asyncio.sleep(0)
        c.on_speech_start()
        await asyncio.sleep(.05)
        assert c.paused
        c.on_transcript("ừm", True, "ack")
        c.on_speech_end()
        await asyncio.sleep(.02)
        assert not c.paused
        assert session.speeches[0][2].interrupted is False
        runner.begin_voice_turn.assert_not_called()
        c.on_speech_start()
        await asyncio.sleep(.05)
        c.on_speech_end()
        await asyncio.sleep(.08)
        assert not c.paused
        runner.prepare_voice_turn.assert_not_called()
        session.speeches[0][2].finish()
        await speech
        assert c.question_delivered
        await c.aclose()
    asyncio.run(exercise())


def test_stop_then_silence_reasks_saved_question(fast):
    async def exercise():
        c, runner, session, _events = controller()
        c.pending_text = "Mình muốn xe đón ở đâu ạ?"
        task = c.spawn(c.speak(c.pending_text, "response"))
        await asyncio.sleep(0)
        c.on_speech_start()
        c.on_transcript("khoan", True, "stop")
        c.on_speech_end()
        await asyncio.sleep(.05)
        await task
        assert session.speeches[0][2].interrupted
        assert c.pending_text in session.speeches[-1][0]
        runner.prepare_voice_turn.assert_not_called()
        assert c.question_delivered is False
        await c.aclose()
    asyncio.run(exercise())


def test_unclear_interruption_does_not_commit_or_increment_fallback(fast):
    async def exercise():
        c, runner, session, _events = controller()
        c.pending_text = "Điểm đón ở Bạch Mai đúng không ạ?"
        runner.prepare_voice_turn.return_value = SimpleNamespace(state={"intents": ["unclear"], "fallback_count": 4})
        c.current_turn = runner.begin_voice_turn()
        c.launch_process("tiếng không hiểu", c.current_turn, True)
        await asyncio.sleep(.02)
        runner.commit_voice_turn.assert_not_called()
        assert "Bạch Mai" in session.speeches[-1][0]
        await c.aclose()
    asyncio.run(exercise())


def test_filler_is_single_cached_playback_and_useful_audio_waits(fast):
    import time
    async def exercise():
        c, runner, session, events = controller()
        cache = StaticVoiceAudio()
        cache.audio[FILLERS[1]] = ((b"\x00\x00" * 480, 24000, 1, 480),)
        c.audio_cache = cache
        prepared = runner.prepare_voice_turn.return_value
        release = threading.Event()
        def prepare(*args):
            assert release.wait(2)
            return prepared
        runner.prepare_voice_turn.side_effect = prepare
        c.current_turn = runner.begin_voice_turn()
        from time import perf_counter
        c.response_origin = perf_counter()
        c.launch_process("bốn chỗ", c.current_turn)
        await eventually(lambda: bool(session.speeches))
        assert len(session.speeches) == 1
        assert session.speeches[0][0] == FILLERS[1]
        assert "audio" in session.speeches[0][1]
        assert session.speeches[0][1]["add_to_chat_ctx"] is False
        release.set()
        session.speeches[0][2].finish()
        await eventually(lambda: len(session.speeches)==2)
        assert len(session.speeches) == 2
        assert session.speeches[1][0] == "Mình đi đâu ạ?"
        stages = [e["stage"] for e in events if e["type"] == "voice_metric"]
        assert stages == ["first_audio", "useful_audio"]
        session.speeches[1][2].finish()
        await asyncio.sleep(.005)
        assert c.question_delivered
        assert c.answer_task is not None
        await c.aclose()
    asyncio.run(exercise())


@pytest.mark.parametrize('text,expected', [('nhưng đổi sang bảy chỗ','đón tôi ở Lăng Bác; nhưng đổi sang bảy chỗ'),
                                        ('giá bao nhiêu','đón tôi ở Lăng Bác; giá bao nhiêu')])
def test_uncommitted_carry_is_preserved_for_every_continuation(fast,text,expected):
    async def exercise():
        c,runner,session,events=controller()
        c.carry_input='đón tôi ở Lăng Bác'
        c.final_parts=[text]
        captured=[]
        c.launch_process=lambda value,*args: captured.append(value)
        await c._endpoint()
        assert captured==[expected]
        assert c.carry_input=='đón tôi ở Lăng Bác'
        await c.aclose()
    asyncio.run(exercise())


def test_unclear_interrupt_retries_retained_input_without_committing_noise(fast):
    async def exercise():
        c,runner,session,events=controller()
        retained='đón tôi ở Lăng Bác'
        c.carry_input=retained
        def prepare(text,*args):
            return SimpleNamespace(state={'intents':['provide_info'] if text==retained else ['unclear']})
        runner.prepare_voice_turn.side_effect=prepare
        c.current_turn=runner.begin_voice_turn()
        c.launch_process('abc xyz',c.current_turn,True)
        await eventually(lambda: runner.commit_voice_turn.call_count==1)
        assert [call.args[0] for call in runner.prepare_voice_turn.call_args_list]==['abc xyz',retained]
        assert c.carry_input==''
        await c.aclose()
    asyncio.run(exercise())


def test_interim_holds_endpoint_and_duplicate_final_is_ignored(fast):
    async def exercise():
        c, runner, _session, _events = controller()
        c.on_transcript("đón tôi ở", True, "a")
        c.on_transcript("phường Bạch", False, "b")
        await eventually(lambda: c.partial == "phường Bạch")
        runner.prepare_voice_turn.assert_not_called()
        c.on_transcript("phường Bạch Mai", True, "b")
        await eventually(lambda: runner.prepare_voice_turn.call_count == 1)
        assert runner.prepare_voice_turn.call_args.args[0] == "đón tôi ở phường Bạch Mai"
        c.on_transcript("phường Bạch Mai", True, "b")
        await eventually(lambda: "b" in c.seen_segments)
        assert runner.prepare_voice_turn.call_count == 1
        await c.aclose()
    asyncio.run(exercise())


@pytest.fixture
def real_runner(tmp_path, monkeypatch):
    from src.cli.runner import SessionRunner
    monkeypatch.setattr(settings, "LLM_MODE", "mock")
    monkeypatch.setattr(settings, "MAP_MODE", "mock")
    monkeypatch.setattr(settings, "RAG_ENABLED", False)
    monkeypatch.setattr(settings, "GEO_DATA_PATH", str(tmp_path / "places.json"))
    return SessionRunner(phone="0900000000", name="Test", db_path=str(tmp_path / "booking.db"))


def test_preparation_does_not_mutate_checkpoint_or_database(real_runner):
    runner = real_runner
    token = runner.begin_voice_turn()
    before = runner.voice_snapshot()
    prepared = runner.prepare_voice_turn("4 chỗ", token)
    assert runner.voice_snapshot() == before
    with sqlite3.connect(runner.db.db_path) as connection:
        assert connection.execute("SELECT count(*) FROM session_messages").fetchone()[0] == 0
    runner.invalidate_voice_turn()
    assert runner.commit_voice_turn(prepared) is None
    assert runner.voice_snapshot() == before
    token = runner.begin_voice_turn()
    prepared = runner.prepare_voice_turn("7 chỗ", token)
    assert runner.commit_voice_turn(prepared)
    state = runner.voice_snapshot()
    assert state["booking_slots"]["vehicle_type"]["value"] == "oto_7_cho"
    assert state["turn_index"] == 1
    assert runner.commit_voice_turn(prepared) is None


def test_late_executor_cannot_overwrite_new_turn(real_runner, monkeypatch):
    from src.core.nodes import extractor
    runner = real_runner
    old = runner.begin_voice_turn()
    started, release = threading.Event(), threading.Event()
    original = extractor.run_llm_extractor
    def delayed(context):
        if context["user_text"] == "4 chỗ":
            started.set()
            assert release.wait(3)
        return original(context)
    monkeypatch.setattr(extractor, "run_llm_extractor", delayed)
    with ThreadPoolExecutor(max_workers=2) as pool:
        future = pool.submit(runner.prepare_voice_turn, "4 chỗ", old)
        assert started.wait(3)
        runner.invalidate_voice_turn()
        new = runner.begin_voice_turn()
        prepared = runner.prepare_voice_turn("7 chỗ", new)
        assert runner.commit_voice_turn(prepared)
        expected = copy.deepcopy(runner.voice_snapshot())
        release.set()
        assert runner.commit_voice_turn(future.result(3)) is None
        assert runner.voice_snapshot() == expected


def test_echo_and_early_explicit_booking_approval_do_not_commit(fast):
    async def exercise():
        c, runner, session, _events = controller()
        task = c.spawn(c.speak("Dạ em ghi nhận xe bốn chỗ đón ở Bạch Mai ạ.", "response"))
        await asyncio.sleep(0)
        c.on_speech_start()
        c.on_transcript("Dạ em ghi nhận xe bốn chỗ đón ở Bạch Mai ạ", True, "echo")
        c.on_speech_end()
        await asyncio.sleep(.05)
        assert not session.speeches[0][2].interrupted
        runner.prepare_voice_turn.assert_not_called()
        session.speeches[0][2].finish()
        await task
        c.question_delivered = False
        c.pending_text = "Thông tin chuyến đi đã đúng chưa ạ?"
        runner.prepare_voice_turn.return_value = SimpleNamespace(state={"booking_status": "booking_pending"})
        c.current_turn = runner.begin_voice_turn()
        c.launch_process("xác nhận đặt xe", c.current_turn)
        await asyncio.sleep(.025)
        runner.commit_voice_turn.assert_not_called()
        session.speeches[-1][2].finish()
        await asyncio.sleep(.02)
        assert c.question_delivered
        await c.aclose()
    asyncio.run(exercise())


def test_pending_booking_is_only_persisted_once_after_valid_commit(real_runner, monkeypatch):
    from src.core.state import empty_address_slot
    def resolve(update, target, **kwargs):
        slot = empty_address_slot()
        slot.update(raw=str(update['value']), address_name=f'Test {target}',
                    formatted=f'Test {target}, Ward A, Hà Nội',
                    components={'ward': 'Ward A', 'province_city': 'Hà Nội'},
                    coords={'lat': 21.03, 'lng': 105.84}, service_area_allowed=True,
                    location_precision='anchor', status='extracted', requires_confirmation=True)
        return {'slot': slot, 'tool_status': 'SUCCESS'}
    monkeypatch.setattr('src.core.nodes.map_service.resolve_address_update', resolve)
    runner = real_runner
    for text in ('4 chỗ', 'đón tôi tại địa điểm A', 'đúng rồi', 'đi đến địa điểm B', 'đúng rồi'):
        runner.handle_turn(text)
    assert runner.voice_snapshot()['last_bot_action']['action_type'] == 'confirm_booking'
    token = runner.begin_voice_turn()
    prepared = runner.prepare_voice_turn('đúng rồi', token)
    assert prepared.state['booking_status'] == 'booking_pending'
    with sqlite3.connect(runner.db.db_path) as connection:
        assert connection.execute('SELECT count(*) FROM bookings').fetchone()[0] == 0
    runner.invalidate_voice_turn()
    assert runner.commit_voice_turn(prepared) is None
    new = runner.begin_voice_turn()
    prepared = runner.prepare_voice_turn('đúng rồi', new)
    assert runner.commit_voice_turn(prepared)
    assert runner.is_session_terminal()
    assert runner.commit_voice_turn(prepared) is None
    with sqlite3.connect(runner.db.db_path) as connection:
        assert connection.execute('SELECT count(*) FROM bookings').fetchone()[0] == 1


def test_filler_covers_slow_tts_and_stream_closes_on_interruption(fast):
    async def exercise():
        c, runner, session, _events = controller()
        cache = StaticVoiceAudio()
        cache.audio[FILLERS[1]] = ()
        c.audio_cache = cache
        release = asyncio.Event()
        class Stream:
            closed = False
            def __aiter__(self):
                return self
            async def __anext__(self):
                await release.wait()
                return SimpleNamespace(frame=Mock())
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                self.closed = True
        stream = Stream()
        c.tts = SimpleNamespace(synthesize=lambda text: stream)
        c.current_turn = runner.begin_voice_turn()
        c.launch_process('bốn chỗ', c.current_turn)
        await asyncio.sleep(.05)
        assert session.speeches[0][0] == FILLERS[1]
        # Core has already committed; the delay is now TTS, not provider NLU.
        runner.commit_voice_turn.assert_called_once()
        c.on_speech_start()
        c.on_transcript('đổi sang bảy chỗ', False, 'correction')
        await asyncio.sleep(.02)
        assert not stream.closed
        assert not session.speeches[0][2].interrupted
        c.on_transcript('đổi sang bảy chỗ', True, 'correction')
        await asyncio.sleep(.02)
        assert stream.closed
        assert len(session.speeches) == 1
        assert session.speeches[0][2].interrupted
        await c.aclose()
    asyncio.run(exercise())


def test_playback_does_not_wait_for_ui_publish(fast):
    async def exercise():
        c, runner, session, _events = controller()
        blocked = asyncio.Event()
        publishes = []
        async def publish(event):
            await blocked.wait()
        def emit(event):
            publishes.append(asyncio.create_task(publish(event)))
        c.emit = emit
        c.current_turn = runner.begin_voice_turn()
        c.launch_process('bốn chỗ', c.current_turn)
        await asyncio.sleep(.025)
        assert session.speeches[0][0] == 'Mình đi đâu ạ?'
        assert not blocked.is_set()
        await c.aclose()
        blocked.set()
        await asyncio.gather(*publishes)
    asyncio.run(exercise())


def test_static_pcm_is_reused_and_incomplete_synthesis_is_not_cached():
    async def exercise():
        cache = StaticVoiceAudio()
        frame = SimpleNamespace(data=b'\x00\x00' * 480, sample_rate=24000,
                                num_channels=1, samples_per_channel=480)
        class Stream:
            def __init__(self, fail):
                self.fail = fail
                self.done = False
            def __aiter__(self):
                return self
            async def __anext__(self):
                if not self.done:
                    self.done = True
                    return SimpleNamespace(frame=frame)
                if self.fail:
                    raise RuntimeError('provider disconnected')
                raise StopAsyncIteration
            async def __aenter__(self):
                return self
            async def __aexit__(self, *args):
                return None
        tts = SimpleNamespace(synthesize=Mock(side_effect=lambda text: Stream(False)))
        await cache.warm(tts, (FILLERS[0],))
        await cache.warm(tts, (FILLERS[0],))
        tts.synthesize.assert_called_once()
        assert cache.byte_count == 960
        assert len([f async for f in cache.frames(FILLERS[0])]) == 1
        tts.synthesize.side_effect = lambda text: Stream(True)
        with pytest.raises(RuntimeError):
            await cache.warm(tts, (FILLERS[1],))
        assert not cache.contains(FILLERS[1])
    asyncio.run(exercise())


def test_four_concurrent_sessions_keep_state_and_commits_separate(real_runner):
    from src.cli.runner import SessionRunner
    runners = [real_runner] + [SessionRunner(phone=f'090000000{i}', name='Test',
                                            db_path=real_runner.db.db_path) for i in range(1, 4)]
    inputs = ['4 chỗ', '7 chỗ', 'xe máy', '4 chỗ']
    tokens = [runner.begin_voice_turn() for runner in runners]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(runner.prepare_voice_turn, text, token)
                   for runner, text, token in zip(runners, inputs, tokens, strict=True)]
        for runner, future in zip(runners, futures, strict=True):
            assert runner.commit_voice_turn(future.result(3))
    assert [r.voice_snapshot()['booking_slots']['vehicle_type']['value'] for r in runners] == [
        'oto_4_cho', 'oto_7_cho', None, 'oto_4_cho']
    assert runners[2].voice_snapshot()['unsupported_vehicle'] == 'xe máy'
    assert len({r.session_id for r in runners}) == 4
    with sqlite3.connect(real_runner.db.db_path) as connection:
        assert connection.execute('SELECT count(*) FROM session_messages').fetchone()[0] == 4


def test_interrupt_does_not_resume_paused_audio_and_clears_buffer():
    async def exercise():
        c, runner, session, events = controller()
        audio_mock = Mock(can_pause=True)
        session.output.audio = audio_mock
        c.paused = True
        c.ducked = True
        c._interrupt()
        assert not c.paused
        assert not c.ducked
        assert c.interrupted
        audio_mock.resume.assert_not_called()
        audio_mock.clear_buffer.assert_called_once()
        voice_controls = [e for e in events if e.get('type') == 'voice_control']
        assert [e['command'] for e in voice_controls] == ['interrupt']
        # Even if restore() is called after interrupt, it must not resume
        c.restore()
        audio_mock.resume.assert_not_called()
        await c.aclose()
    asyncio.run(exercise())


def test_cancelled_speak_cancels_underlying_speech_handle():
    class CancellableSpeech(Speech):
        def __init__(self):
            super().__init__()
            self.interrupt_called = False

        def interrupt(self, force=False):
            self.interrupt_called = True
            self.finish(interrupted=True)

    async def exercise():
        c, runner, session, _events = controller()
        speech_handle = CancellableSpeech()
        session.say = Mock(return_value=speech_handle)

        speak_task = asyncio.create_task(c.speak('Xin chào', 'response'))
        await asyncio.sleep(0.01)
        session.say.assert_called_once()
        speak_task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await speak_task
        assert speech_handle.interrupt_called
        await c.aclose()
    asyncio.run(exercise())

