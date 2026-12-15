"""Audit probes asserting current gaps. Synthetic inputs; no live providers."""
import ast
import copy
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from src.config import settings
from src.core.state import create_initial_state
from src.services.address_inputs import short_address
from src.services.nlu.extractor import run_llm_extractor
from src.services.qa_dispatcher import dispatch_questions
from src.services.voice_controller import VoiceController, classify, likely_echo

EVIDENCE = {}


def record(key, result):
    EVIDENCE[key] = result
    Path('reports/agent-followup-20261015/probes.json').write_text(
        json.dumps(EVIDENCE, ensure_ascii=False, indent=2), encoding='utf-8')


def context(text, *, action=None, pending=None):
    state = create_initial_state('synthetic', '0', 'Test', '2026-10-15T16:00:00+07:00')
    return {'user_text':text, 'input_source':'voice', 'booking_slots':state['booking_slots'],
            'last_bot_action':action or {'action_type':'confirm_booking','target_slots':['pickup','destination','vehicle_type','pickup_time'],'metadata':{}},
            'pending_address_phrase':pending}


@pytest.mark.parametrize('mode',['mock','groq'])
@pytest.mark.parametrize('text',['ý tôi là Lăng Bác','Lăng Bác ở Ba Đình'])
def test_known_place_rule_keeps_full_correction_and_bypasses_llm(monkeypatch,mode,text):
    monkeypatch.setattr(settings,'LLM_MODE',mode)
    with patch('src.services.nlu.extractor.extract_live',side_effect=AssertionError('No live call allowed')) as remote:
        result=run_llm_extractor(context(text))
    assert result['address_role_needed'] == text
    assert not result['extracted_slots'] and not result.get('questions') and not remote.called
    record(mode+'_'+text, {'stored_role_phrase':result['address_role_needed'], 'updates':result['extracted_slots'], 'qa_questions':result.get('questions',[]),'live_nlu_called':remote.called})


@pytest.mark.parametrize('text,accepted',[
    ('điểm đến',True),('Đi đến đó',True),('Đi đến đó.',False),
    ('Đi đến đấy.',False),('đón tại đó',False),('đón ở đó.',True),
])
def test_role_reply_whitelist_is_narrow(text,accepted):
    action={'action_type':'general_reply','target_slots':[],'metadata':{'type':'address_role','phrase':'Lăng Bác'}}
    result=short_address(context(text,action=action,pending='Lăng Bác'))
    assert bool(result and result.get('extracted_slots')) == accepted
    record('role_'+text, {'recognized_locally':bool(result and result.get('extracted_slots')),'result':result})


def test_location_question_can_reach_lookup_and_answer_with_healthy_map():
    ctx=context('Hồ Tây ở đâu?')
    result=run_llm_extractor(ctx)
    assert result['intents'] == ['ask_question'] and result['extracted_slots'] == []
    provider={'tool_status':'SUCCESS','name':'Hồ Tây','formatted':'Hồ Tây, Phường Mẫu, Hà Nội',
              'components':{'ward':'Phường Mẫu','province_city':'Hà Nội'},'coords':{'lat':21.03,'lng':105.84},'place_id':'synthetic'}
    with patch('src.db.in_memory_cache.geo_cache.lookup_poi_alias',return_value=[]),patch('src.services.maps.client.vietmap_client.resolve_address',return_value=provider) as lookup:
        answer=dispatch_questions(ctx['user_text'],ctx['booking_slots'],questions=result['questions'])
    assert lookup.call_args.args[0] == 'Hồ Tây' and answer['success']
    record('location_query',{'query_to_map':lookup.call_args.args[0],'success_with_stub':answer['success'],'source':answer['source'],'note':'Provider failure in the actual call is not established.'})


def test_discourse_prefix_survives_into_actual_map_query():
    from src.services.map_resolver import resolve_address_update
    ctx=context('ý tôi là Lăng Bác',action={'action_type':'ask_slot','target_slots':['destination'],'metadata':{}})
    extracted=run_llm_extractor(ctx)
    update=extracted['extracted_slots'][0]
    with patch('src.services.map_resolver.geo_cache.lookup_address',return_value=[]),patch('src.services.map_resolver.vietmap_client.resolve_address',return_value={'tool_status':'NOT_FOUND'}) as lookup:
        resolve_address_update(update,'destination',None,ctx['booking_slots'])
    assert lookup.call_args.args[0]=='ý tôi là Lăng Bác'
    record('discourse_in_map_query',{'query':lookup.call_args.args[0],'provider_stubbed':True})


@pytest.mark.parametrize('punctuation,is_update',[('.',True),('?',False)])
def test_indirect_rejection_question_depends_on_asr_punctuation(punctuation,is_update):
    ctx=context('Hà Nội không có AEON Mall à'+punctuation,action={'action_type':'confirm_slots','target_slots':['destination'],'metadata':{'type':'proposed_address'}})
    result=run_llm_extractor(ctx)
    assert bool(result['extracted_slots']) == is_update
    record('indirect_rejection_'+punctuation,{'treated_as_slot_update':bool(result['extracted_slots']),'intents':result['intents'],'updates':result['extracted_slots'],'questions':result.get('questions',[])})


def test_unresolved_role_can_return_to_old_confirmation_if_nlu_only_confirms(monkeypatch):
    from src.core.nodes.state_reducer import state_reducer_node
    from src.core.nodes.action_policy import action_policy_node
    state=create_initial_state('synthetic','0','Test','2026-10-15T16:00:00+07:00')
    for role in ('pickup','destination'):
        state['booking_slots'][role].update(address_name='Synthetic '+role,raw='Synthetic '+role,
            formatted='Synthetic '+role+', Phường Mẫu, Hà Nội',components={'ward':'Phường Mẫu','province_city':'Hà Nội'},
            coords={'lat':21.03,'lng':105.84},service_area_allowed=True,requires_confirmation=False,status='confirmed',location_precision='anchor')
    state['booking_slots']['vehicle_type']={'value':'oto_4_cho','status':'extracted'}
    state['booking_slots']['pickup_time']={'value':'now','raw':None,'anchored_at':None,'status':'extracted'}
    action={'action_type':'general_reply','target_slots':[],'metadata':{'type':'address_role','phrase':'Lăng Bác'}}
    state.update(booking_status='ready_to_book',last_bot_action=action,pending_address_phrase='Lăng Bác')
    monkeypatch.setattr(settings,'LLM_MODE','groq')
    monkeypatch.setattr(settings,'GROQ_API_KEY','offline-test-only')
    output={'intents':['confirm'],'primary_intent':'confirm','extracted_slots':[], 'addressed_slots':[], 'clarification_response':None,'confidence':1}
    with patch('src.services.nlu.extractor.extract_live',return_value=output):
        result=run_llm_extractor(context('Đi đến đấy.',action=action,pending='Lăng Bác'))
    state.update(intents=result['intents'],primary_intent=result['primary_intent'],turn_extracted_slots=result['extracted_slots'])
    old=copy.deepcopy(state['booking_slots'])
    state.update(state_reducer_node(state))
    policy=action_policy_node(state)
    assert state['booking_slots'] == old and policy['last_bot_action']['action_type']=='confirm_booking'
    record('old_confirmation_conditional',{'pending_new_phrase':state['pending_address_phrase'],'slots_unchanged':True,'next_action':policy['last_bot_action'],'condition':'Injected provider confirm with no slot update; not proof this provider output occurred in the screenshot.'})


def actual_worker_transcript_handler(store,call_id,room,controller):
    tree=ast.parse(Path('src/livekit_agent.py').read_text(encoding='utf-8'))
    handler=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='on_user_transcript')
    handler.decorator_list=[]
    namespace={'dashboard_store':store,'dashboard_voice':None,'dashboard_room':{'call_id':call_id},'room_name':room,'controller':controller}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[handler],type_ignores=[])),'actual_worker_callback','exec'),namespace)
    return namespace['on_user_transcript']


def make_store(tmp_path):
    from src.db.sqlite_manager import SQLiteManager
    from src.db.dashboard_migrations import migrate_dashboard
    from src.db.dashboard_store import DashboardStore
    db=tmp_path/'synthetic.sqlite3'
    SQLiteManager(str(db))
    migrate_dashboard(str(db))
    store=DashboardStore(str(db))
    call=store.create_call(None,'synthetic-room',{})
    return store,call['call_id'],'synthetic-room'


@pytest.mark.parametrize('stable_id',[False,True])
def test_worker_callback_stores_each_idless_partial_as_separate_row(tmp_path,stable_id):
    from livekit.agents.voice.events import UserInputTranscribedEvent
    store,call_id,room=make_store(tmp_path)
    controller=Mock()
    handler=actual_worker_transcript_handler(store,call_id,room,controller)
    phrases=['Địa','Địa điểm','Địa điểm thử','Địa điểm thử nghiệm']
    for i,text in enumerate(phrases):
        event=UserInputTranscribedEvent(transcript=text,is_final=i==3)
        assert event.item_id is None
        if stable_id: event.item_id='one-utterance'
        handler(event)
    rows=store.transcripts(call_id,include_interim=True)
    assert len(rows)==(1 if stable_id else 4)
    assert sum(not r['is_final'] for r in rows)==(0 if stable_id else 3)
    record('transcript_stable_id_'+str(stable_id),{'events':4,'rows':len(rows),'interim_rows':sum(not r['is_final'] for r in rows),'final_rows':sum(bool(r['is_final']) for r in rows)})


def test_dashboard_transcript_precedes_controller_acceptance(tmp_path):
    from livekit.agents.voice.events import UserInputTranscribedEvent
    store,call_id,room=make_store(tmp_path)
    runner=Mock()
    controller=VoiceController(Mock(),runner,lambda _:None)
    controller.closed=True
    handler=actual_worker_transcript_handler(store,call_id,room,controller)
    handler(UserInputTranscribedEvent(transcript='Dữ liệu thử nghiệm',is_final=True))
    assert len(store.transcripts(call_id))==1
    runner.prepare_voice_turn.assert_not_called()
    record('logged_does_not_mean_accepted',{'dashboard_rows':1,'controller_closed':True,'prepare_calls':runner.prepare_voice_turn.call_count})


def test_known_noise_filter_is_not_semantic_filter_for_every_sentence():
    focused={'action_type':'ask_slot','target_slots':['pickup'],'metadata':{}}
    result=run_llm_extractor(context('ờ abc Lăng Bác xyz ạ',action=focused))
    assert result['extracted_slots'][0]['value']=='Lăng Bác'
    assert classify('ừm',overlapping=True)=='backchannel'
    bot='Dạ em đang kiểm tra thông tin chuyến đi ạ.'
    assert likely_echo(bot,bot)
    record('limited_filtering',{'known_edge_noise_removed':True,'overlap_ack_class':'backchannel','long_verbatim_bot_echo_discarded':True})
