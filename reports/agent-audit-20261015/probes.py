"""Offline audit reproductions; assertions record current gaps, not desired behavior."""
import asyncio
import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from src.config import settings
from src.cli.runner import SessionRunner
from src.services.voice_controller import VoiceController, classify, continuation
from src.services.nlu.extractor import run_llm_extractor
from src.core.validators import validate_extractor_output
from src.db.in_memory_cache import GeoCache
from src.services.map_resolver import resolve_address_update
from src.core.state import get_initial_booking_slots
from src.services.address_dialogue import TIMEOUT_MESSAGE

OUT = Path('reports/agent-audit-20261015/probes.json')
TMP = Path('.tmp/agent-audit-20261015')
results = []


def save(name, data):
    results.append({'probe':name, **data})


class Speech:
    def __init__(self):
        self.done = asyncio.get_running_loop().create_future()
        self.interrupted = False
    def __await__(self):
        return asyncio.shield(self.done).__await__()


class Session:
    def __init__(self):
        self.output = SimpleNamespace(audio=Mock(can_pause=True))
        self.clear_user_turn = Mock()
        self.speeches = []
    def say(self, text, **kwargs):
        speech = Speech()
        self.speeches.append((text, speech))
        return speech
    def interrupt(self, **kwargs):
        for _, speech in self.speeches:
            speech.interrupted = True
            if not speech.done.done(): speech.done.set_result(None)


def controller():
    runner = Mock()
    runner.is_session_terminal.return_value = False
    runner.begin_voice_turn.side_effect = iter(range(1, 100))
    runner.prepare_voice_turn.return_value = SimpleNamespace(state={'intents':['provide_info']})
    runner.commit_voice_turn.return_value = 'Mình đi đâu ạ?'
    runner.voice_snapshot.return_value = {'response_plan':[{'kind':'question','text':'Mình đi đâu ạ?'}]}
    session = Session()
    return VoiceController(session, runner, lambda event: None), runner, session


async def main():
    c, runner, session = controller()
    events = []
    c.emit = events.append
    c.current_turn = 1
    c.response_origin = time.perf_counter()
    c.playback = 'response'
    c.on_playback_started()
    c.on_playback_started()
    first = [e for e in events if e.get('stage') == 'first_audio']
    useful = [e for e in events if e.get('stage') == 'useful_audio']
    assert len(first) == 1 and len(useful) == 2
    save('useful_audio_counts_segments_not_first_per_turn', {'turns':1,'response_segments':2,'first_audio_samples':len(first),'useful_audio_samples':len(useful)})
    await c.aclose()

    c, runner, session = controller()
    # Browser muting is entirely local and is never transmitted to this controller.
    session.client_speaker_muted = True
    c.pending_text = 'Thông tin chuyến này đúng chưa ạ?'
    c.pending_action = {'action_type':'confirm_booking'}
    task = asyncio.create_task(c.speak(c.pending_text, 'response'))
    await asyncio.sleep(0)
    session.speeches[0][1].done.set_result(None)
    await task
    verdict = classify('vâng',question_delivered=c.question_delivered,action=c.pending_action)
    assert c.question_delivered and verdict == 'content'
    save('server_delivery_does_not_know_browser_muted', {'client_speaker_muted':True,'server_question_delivered':c.question_delivered,'approval_classification':verdict,'note':'Server mock plus separate actual browser-handler probe; physical playback not measured.'})
    await c.aclose()

    with patch.object(settings, 'ANSWER_WAIT_SECONDS', .04), patch.object(settings, 'VOICE_RECOVERY_SECONDS', .02):
        c, runner, session = controller()
        c.arm_answer_wait()
        c.on_speech_start()
        c.on_transcript('đón tôi ở', False, 'synthetic-partial')
        c.on_speech_end()
        await asyncio.sleep(.12)
        active = lambda task: task is not None and not task.done()
        assert c.partial and not active(c.answer_task) and not c.processing and not active(c.recovery_task)
        save('partial_without_final_stalls', {'partial_retained':bool(c.partial), 'answer_timer_armed':active(c.answer_task), 'recovery_timer_armed':active(c.recovery_task), 'core_calls':runner.prepare_voice_turn.call_count, 'audio_count':len(session.speeches), 'wait_multiple_of_answer_timeout':3})
        await c.aclose()

    with patch.object(settings, 'VOICE_ADDRESS_ENDPOINT_SECONDS', .005):
        c, runner, session = controller()
        c.preparing = True
        c.current_input = 'đón tôi ở Ga Hà Nội'
        c._interrupt()
        c.final_parts = ['đến Lăng Bác']
        captured = []
        c.launch_process = lambda text, *args: captured.append(text)
        await c._endpoint()
        assert captured == ['đến Lăng Bác']
        save('split_natural_request_drops_preparing_prefix', {'continuation_recognized':continuation('đến Lăng Bác'), 'submitted_text':captured[0], 'retained_prefix_submitted':c.carry_input in captured[0]})
        await c.aclose()

    c, runner, session = controller()
    baseline = time.perf_counter()
    tick = []
    async def timer():
        await asyncio.sleep(.01)
        tick.append((time.perf_counter()-baseline)*1000)
    def commit(_):
        time.sleep(.12)
        return 'Mình đi đâu ạ?'
    runner.commit_voice_turn.side_effect = commit
    c.current_turn = 1
    c.launch_process('dữ liệu tổng hợp', 1)
    timer_task = asyncio.create_task(timer())
    await timer_task
    assert tick[0] > 100
    save('synchronous_commit_blocks_audio_loop', {'timer_due_ms':10,'timer_actual_ms':round(tick[0],2),'simulated_commit_delay_ms':120})
    await c.aclose()

    c, runner, session = controller()
    c.playback = 'response'
    c.remaining_parts = [{'kind':'answer','text':'Thông tin mới cần đọc.'}]
    c.on_playback_finished(True, 'Thông tin mới')
    assert c.remaining_parts[0]['text'] == 'cần đọc.'
    save('playback_callback_has_no_response_guard', {'current_response_tail':c.remaining_parts[0]['text'],'old_event_identity_check':False,'note':'Injected late event; actual network occurrence rate unmeasured.'})
    await c.aclose()

    c, runner, session = controller()
    runner.is_session_terminal.return_value = True
    c.arm_answer_wait()
    assert not c.closed and not c.answer_task
    save('terminal_controller_does_not_close_session', {'controller_closed':c.closed, 'answer_timer_armed':bool(c.answer_task), 'room_shutdown_in_controller':False})
    await c.aclose()


@contextmanager
def fake_provider(*args):
    yield sdk


text = 'Tôi đi 5 người, xe nào phù hợp?'
raw = {'intents':['provide_info','ask_question'], 'extracted_slots':[{'slot_name':'passengers','value':5,'source_text':'5 người','metadata':{'operation':'replace'}}], 'addressed_slots':['passengers'], 'questions':['xe nào phù hợp?'], 'confidence':.99}
sdk = Mock()
sdk.chat.completions.create.return_value = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(raw,ensure_ascii=False)))])
with patch.object(settings,'LLM_MODE','groq'), patch.object(settings,'GROQ_API_KEY','offline-test-only'), patch('src.services.provider_clients.provider_client',fake_provider):
    result=run_llm_extractor({'user_text':text})
assert sdk.chat.completions.create.call_count == 1 and result['extracted_slots'] == []
save('live_postfilter_removes_factual_passengers', {'provider_calls_stubbed':1,'provider_passengers':5,'result_slots':result['extracted_slots'],'questions':result['questions']})

with patch.object(settings,'GEO_DATA_PATH',str(TMP/'synthetic-places.json')):
    first=SessionRunner('0000000000','Synthetic',db_path=str(TMP/'redial.sqlite3'))
    token=first.begin_voice_turn()
    prepared=first.prepare_voice_turn('Hồ Tây',token,'',False)
    assert prepared.state['address_role_needed'] == 'Hồ Tây'
    save('first_answer_has_no_greeting_focus', {'address_role_needed':prepared.state['address_role_needed'],'pickup_raw':prepared.state['booking_slots']['pickup']['raw'],'action':prepared.state['last_bot_action']})
    first.commit_voice_turn(prepared)
    second=SessionRunner('0000000000','Synthetic',db_path=str(TMP/'redial.sqlite3'))
    second.begin_voice_turn()
    assert first.session_id != second.session_id and second.voice_snapshot() == {}
    save('redial_same_customer_starts_empty_checkpoint', {'new_session_id':first.session_id != second.session_id,'resumed_state':bool(second.voice_snapshot()),'old_state_still_exists_in_old_runner':bool(first.voice_snapshot())})
    repeated=SessionRunner('0000000000','Synthetic',db_path=str(TMP/'silence.sqlite3'))
    repeated.handle_turn('alo')
    for _ in range(5): repeated.handle_turn(TIMEOUT_MESSAGE)
    state=repeated.voice_snapshot()
    assert not state['is_terminal'] and state['fallback_count'] == 0
    save('repeated_silence_has_no_escalation_budget', {'timeouts':5,'fallback_count':state['fallback_count'],'is_terminal':state['is_terminal'],'action':state['last_bot_action']})

local=GeoCache()
local.upsert_dataset({'places':[{'place_id':'synthetic-unverified','canonical_name':'Điểm kiểm thử','formatted_address':'Điểm kiểm thử, Phường Kiểm Thử, Hà Nội','city':'Hà Nội','lat':21.02,'lng':105.84,'components':{'ward':'Phường Kiểm Thử','province_city':'Hà Nội'},'verified':False,'source':'audit-synthetic'}], 'aliases':[{'alias_key':'Điểm kiểm thử','place_id':'synthetic-unverified'}]})
with patch('src.services.map_resolver.geo_cache',local), patch('src.services.map_resolver.vietmap_client.resolve_address') as remote:
    resolved=resolve_address_update({'slot_name':'pickup','value':'Điểm kiểm thử','source_text':'Điểm kiểm thử','metadata':{}},'pickup',None,get_initial_booking_slots())
assert resolved['tool_status'] == 'SUCCESS' and remote.call_count == 0
save('unverified_catalog_bypasses_live_map', {'catalog_verified':False,'tool_status':resolved['tool_status'],'provider_calls':remote.call_count,'still_requires_confirmation':resolved['slot']['requires_confirmation']})

result=validate_extractor_output({'intents':['provide_info'],'extracted_slots':[{'slot_name':'vehicle_type','value':'oto_7_cho','source_text':'4 chỗ','metadata':{}}],'confidence':0}, {'user_text':'4 chỗ'})
assert result['extracted_slots'][0]['value'] == 'oto_7_cho'
save('validator_does_not_ground_value_or_gate_confidence', {'source':'4 chỗ','accepted_value':result['extracted_slots'][0]['value'],'confidence':result['confidence'],'note':'Malformed provider output probe, not proof provider emits this on real audio.'})

asyncio.run(main())
OUT.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(results,ensure_ascii=False,indent=2))
