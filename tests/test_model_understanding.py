"""Model-first routing/integration, using declared SDK proposals, never live IO."""
import asyncio
from copy import deepcopy
import json
from types import SimpleNamespace
from unittest.mock import Mock, AsyncMock, patch

import pytest

from src.config import settings
from src.core.state import create_initial_state
from src.services.nlu.errors import ExtractorServiceError
from src.services.nlu.extractor import run_llm_extractor
from src.services.nlu.model import Meaning, validate


def proposal(text, intents=('provide_info',), updates=(), **extra):
    return {'intents': list(intents), 'intent_sources': {i: text for i in intents},
            'extracted_slots': list(updates), **extra}


def update(slot, value, source, **meta):
    return {'slot_name': slot, 'value': value, 'source_text': source,
            'metadata': {'operation': 'replace', **meta}}


def context(text):
    state = create_initial_state('synthetic', '0', 'Synthetic', '2026-10-16T10:00:00+07:00')
    return {'nlu_engine': 'model_v2', 'user_text': text, 'booking_slots': state['booking_slots'],
            'booking_revision': 0, 'turn_received_at': state['turn_received_at'],
            'last_bot_action': {'action_type': 'ask_slot', 'target_slots': ['pickup'], 'metadata': {}}}


@pytest.mark.parametrize('text,intents,updates,extra', [
    ('Tôi muốn hủy yêu cầu đặt xe.', ['cancel'], [], {}),
    ('Nói lại giúp tôi, đổi sang xe 7 chỗ.', ['change_info','provide_info','repeat_request'],
     [update('vehicle_type','oto_7_cho','xe 7 chỗ')], {'conversation_control':{'command':'repeat','source_text':'Nói lại giúp tôi'}}),
    ('Xe bốn chỗ chở mấy người, cho tôi xe 7 chỗ.', ['ask_question','provide_info'],
     [update('vehicle_type','oto_7_cho','xe 7 chỗ')],
     {'question_tasks':[{'kind':'capacity','source_text':'Xe bốn chỗ chở mấy người','vehicles':['oto_4_cho']}]}),
    ('Cho tôi nghe lại thông tin.', ['repeat_request'], [], {'conversation_control':{'command':'repeat','source_text':'Cho tôi nghe lại thông tin.'}}),
    ('Hôm nay trời đẹp nhỉ.', ['chit_chat'], [], {}),
    ('Đổi giờ đón sang ngay bây giờ.', ['change_info','provide_info'], [update('pickup_time','now','ngay bây giờ')], {}),
    ('ờ à xờ rờ', ['unclear'], [], {}),
    ('7', ['provide_info'], [update('vehicle_type','oto_7_cho','7')], {}),
    ('4', ['provide_info'], [update('vehicle_type','oto_4_cho','4')], {}),
    ('Cho tôi gặp tổng đài viên.', ['request_operator'], [], {}),
    ('Đặt xe máy giúp tôi.', ['provide_info'], [], {'unsupported_vehicle':'xe máy'}),
])
def test_every_utterance_uses_one_model_with_complete_original(text, intents, updates, extra, monkeypatch):
    raw = proposal(text,intents,updates,**extra)
    infer = Mock(return_value=raw)
    monkeypatch.setattr('src.services.nlu.model.infer',infer)
    monkeypatch.setattr('src.services.nlu.mock.mock_extract',Mock(side_effect=AssertionError('legacy parser forbidden')))
    result = run_llm_extractor(context(text))
    assert infer.call_count == 1
    assert infer.call_args.args[0]['user_text'] == text
    assert result['intents'] == intents
    assert [(u['slot_name'],u['value']) for u in result['extracted_slots']] == [(u['slot_name'],u['value']) for u in updates]


def test_sdk_preserves_model_roles_and_mixed_information(monkeypatch):
    monkeypatch.setattr(settings,'LLM_MODE','groq')
    monkeypatch.setattr(settings,'GROQ_API_KEY','synthetic-key')
    text = 'Ở Ga Hà Nội, có 3 người, xe nào phù hợp?'
    raw = proposal(text, ['provide_info','ask_question'], [update('destination','Ga Hà Nội','Ga Hà Nội'),update('passengers',3,'có 3 người')],
                    question_tasks=[{'kind':'capacity','source_text':'xe nào phù hợp?','party_size':3}])
    client = Mock()
    client.chat.completions.create.return_value.choices = [SimpleNamespace(message=SimpleNamespace(content=json.dumps(raw)))]
    ctx = context(text)
    ctx['last_bot_action'] = {'action_type':'clarify_address','target_slots':['pickup'],'metadata':{}}
    with patch('src.services.provider_clients.provider_client') as pool:
        pool.return_value.__enter__.return_value = client
        result = run_llm_extractor(ctx)
    assert client.chat.completions.create.call_count == 1
    assert client.chat.completions.create.call_args.kwargs['messages'][1]['content'] == text
    assert [u['slot_name'] for u in result['extracted_slots']] == ['destination','passengers']


@pytest.mark.parametrize('mutate', [
    lambda r:r.update(intents=['execute_sql']),
    lambda r:r['extracted_slots'][0].update(source_text='invented'),
    lambda r:r['extracted_slots'][0]['metadata'].update(coords={'lat':1,'lng':1}),
    lambda r:r['extracted_slots'][0].update(value=True),
    lambda r:r.update(session_choice='new'),
])
def test_invalid_proposals_fail_explicitly_without_guessing(mutate):
    text='Có 3 người.'
    raw=proposal(text,updates=[update('passengers',3,text)])
    mutate(raw)
    with pytest.raises(ExtractorServiceError,match='invalid_response'):
        validate(raw,context(text))


def test_mock_requires_explicit_structured_fixture_and_never_parses(monkeypatch):
    monkeypatch.setattr(settings,'LLM_MODE','mock')
    with pytest.raises(ExtractorServiceError,match='model_fixture_missing'):
        run_llm_extractor(context('7'))


def test_short_confirmation_still_calls_model_and_binds_presented_revision(monkeypatch):
    text='Ừm đúng rồi.'
    ctx=context(text)
    ctx['presented_question']={'response_id':'heard','booking_revision':0,'action':{'action_type':'confirm_slots','target_slots':['pickup']}}
    raw=proposal(text,['confirm'],references=[{'kind':'question','response_id':'heard','revision':0}])
    infer=Mock(return_value=raw)
    monkeypatch.setattr('src.services.nlu.model.infer',infer)
    assert run_llm_extractor(ctx)['intents']==['confirm']
    assert infer.call_count==1
    ctx['booking_revision']=1
    with pytest.raises(ExtractorServiceError):run_llm_extractor(ctx)


def test_internal_events_are_explicit_not_magic_customer_strings(monkeypatch):
    infer=Mock(return_value=proposal('[Không có phản hồi trong 10 giây]',['unclear']))
    monkeypatch.setattr('src.services.nlu.model.infer',infer)
    ctx=context('[Không có phản hồi trong 10 giây]')
    run_llm_extractor(ctx)
    assert infer.call_count==1
    ctx['input_event']='timeout'
    result=run_llm_extractor(ctx)
    assert infer.call_count==1 and result['clarification_response']=='unknown'


def test_engine_pinned_for_started_sessions_and_old_checkpoints(monkeypatch,tmp_path):
    from src.cli.runner import SessionRunner
    from src.core.nodes.session_init import session_init_node
    monkeypatch.setattr(settings,'NLU_ENGINE','model_v2')
    runner=SessionRunner('0','Synthetic',db_path=str(tmp_path/'one.sqlite3'))
    runner.start_new_session()
    monkeypatch.setattr(settings,'NLU_ENGINE','legacy')
    runner.initialize_greeting('Xe đón mình ở đâu ạ?')
    assert runner.voice_snapshot()['nlu_engine']=='model_v2'
    old=create_initial_state('old','0','Synthetic','2026-10-16T10:00:00+07:00')
    old.pop('nlu_engine')
    assert session_init_node(old,runner.db)['nlu_engine']=='legacy'


def test_real_graph_mixed_question_and_vehicle_only_updates_vehicle(monkeypatch,tmp_path):
    from src.cli.runner import SessionRunner
    monkeypatch.setattr(settings,'NLU_ENGINE','model_v2')
    runner=SessionRunner('0','Synthetic',db_path=str(tmp_path/'graph.sqlite3'))
    text='Xe bốn chỗ chở mấy người, cho tôi xe 7 chỗ.'
    raw=proposal(text,['ask_question','provide_info'],[update('vehicle_type','oto_7_cho','xe 7 chỗ')],
                 question_tasks=[{'kind':'capacity','source_text':'Xe bốn chỗ chở mấy người','vehicles':['oto_4_cho']}])
    model=Mock(return_value=raw)
    monkeypatch.setattr('src.services.nlu.model.infer',model)
    response=runner.handle_turn(text)
    state=runner.voice_snapshot()
    assert state['booking_slots']['vehicle_type']['value']=='oto_7_cho'
    assert state['booking_slots']['pickup']['raw'] is None
    assert state['booking_slots']['passengers']['value'] is None
    assert '4 hành khách' in response and model.call_count==1
    assert not state['booking_id']


def test_pending_change_comes_from_model_not_regex(monkeypatch,tmp_path):
    from src.cli.runner import SessionRunner
    monkeypatch.setattr(settings,'NLU_ENGINE','model_v2')
    text='Chỗ đến vừa rồi không ổn, lát nữa tôi nói chỗ khác.'
    monkeypatch.setattr('src.services.nlu.model.infer',Mock(return_value=proposal(text,['change_info'],pending_changes=['destination'])))
    runner=SessionRunner('0','Synthetic',db_path=str(tmp_path/'pending.sqlite3'))
    runner.handle_turn(text)
    assert runner.voice_snapshot()['pending_address_edits']==['destination']
    assert not runner.voice_snapshot()['ready_to_book']


def test_question_tasks_never_reparse_whole_customer_request(monkeypatch):
    from src.services.qa_dispatcher import dispatch_model_questions
    monkeypatch.setattr('src.services.utterance.question_clauses',Mock(side_effect=AssertionError('no reparse')))
    result=dispatch_model_questions([{'kind':'capacity','source_text':'bốn chỗ','vehicles':['oto_4_cho']}],context('')['booking_slots'])
    assert '4 hành khách' in result['answer_text'] and '7 hành khách' not in result['answer_text']


def test_voice_final_approval_and_echo_like_text_reach_model_path(monkeypatch):
    from src.services.voice_controller import VoiceController
    runner=Mock()
    runner.understanding_engine.return_value='model_v2'
    session=SimpleNamespace(clear_user_turn=Mock())
    async def exercise():
        c=VoiceController(session,runner,lambda e:None)
        c._schedule_endpoint=Mock()
        c.playback=object()
        c.active_text='Dạ em đã ghi nhận điểm đón của mình'
        monkeypatch.setattr(c,'busy',lambda:False)
        c.on_transcript('Ừm đúng rồi.',True,'a')
        c.on_transcript(c.active_text,True,'b')
        assert c.final_parts==['Ừm đúng rồi.',c.active_text]
        assert c._schedule_endpoint.call_count==2
    asyncio.run(exercise())


def test_resume_new_with_details_is_extracted_once_and_applied_once(monkeypatch,tmp_path):
    from src.cli.runner import SessionRunner
    from src.services.voice_controller import VoiceController
    monkeypatch.setattr(settings,'NLU_ENGINE','model_v2')
    runner=SessionRunner('0','Synthetic',db_path=str(tmp_path/'resume-new.sqlite3'))
    runner.initialize_greeting('Mình muốn tiếp tục hay đặt mới ạ?')
    text='Tôi muốn đặt mới, đón tại Ga Hà Nội.'
    model=Mock(return_value=proposal(text,updates=[update('pickup','Ga Hà Nội','Ga Hà Nội')],session_choice='new'))
    monkeypatch.setattr('src.services.nlu.model.infer',model)
    async def exercise():
        c=VoiceController(SimpleNamespace(clear_user_turn=Mock()),runner,lambda e:None)
        c.resume_offer={'request_id':'synthetic-old'}
        c.speak=AsyncMock()
        launched=[]
        def process(text,turn,**kwargs):launched.append((text,turn,kwargs))
        c.launch_process=process
        await c._model_resume(text)
        assert model.call_count==1 and len(launched)==1 and c.resume_offer is None
        original,turn,kwargs=launched[0]
        assert original==text
        prepared=runner.prepare_voice_turn(original,turn,preunderstood=kwargs['understanding'])
        assert prepared.state['turn_extracted_slots'][0]['slot_name']=='pickup'
        assert prepared.state['booking_slots']['pickup']['raw']=='Ga Hà Nội'
        runner.commit_voice_turn(prepared)
        assert model.call_count==1 and not runner.voice_snapshot()['booking_id']
    asyncio.run(exercise())


def test_late_resume_model_cannot_apply_to_new_epoch(monkeypatch,tmp_path):
    from src.cli.runner import SessionRunner
    monkeypatch.setattr(settings,'NLU_ENGINE','model_v2')
    runner=SessionRunner('0','Synthetic',db_path=str(tmp_path/'resume-stale.sqlite3'))
    runner.initialize_greeting('Chọn tiếp tục hoặc đặt mới?')
    text='Đặt mới.'
    def inferred(ctx):
        runner.invalidate_voice_turn()
        return proposal(text,['chit_chat'],session_choice='new')
    monkeypatch.setattr('src.services.nlu.model.infer',inferred)
    before=runner.voice_snapshot()
    assert runner.understand_resume(text,runner.begin_voice_turn(),{'available':True}) is None
    assert runner.voice_snapshot()==before


def test_model_failure_keeps_slots_and_never_calls_legacy(monkeypatch,tmp_path):
    from src.cli.runner import SessionRunner
    monkeypatch.setattr(settings,'NLU_ENGINE','model_v2')
    runner=SessionRunner('0','Synthetic',db_path=str(tmp_path/'failure.sqlite3'))
    runner.initialize_greeting('Xe đón ở đâu?')
    before=runner.voice_snapshot()['booking_slots']
    monkeypatch.setattr('src.services.nlu.model.infer',Mock(side_effect=ExtractorServiceError('synthetic','timeout')))
    monkeypatch.setattr('src.services.nlu.mock.mock_extract',Mock(side_effect=AssertionError('no fallback')))
    response=runner.handle_turn('Đổi điểm đến giúp tôi.')
    state=runner.voice_snapshot()
    assert state['booking_slots']==before and state['nlu_error']['code']=='timeout'
    assert 'chưa xử lý được' in response and not state['booking_id']


def test_bundled_repeat_reads_updated_vehicle_and_does_not_request_address_edit(monkeypatch,tmp_path):
    from src.cli.runner import SessionRunner
    monkeypatch.setattr(settings,'NLU_ENGINE','model_v2')
    runner=SessionRunner('0','Synthetic',db_path=str(tmp_path/'repeat-vehicle.sqlite3'))
    text='Nói lại giúp tôi, đổi sang xe 7 chỗ.'
    monkeypatch.setattr('src.services.nlu.model.infer',Mock(return_value=proposal(text,['repeat_request','change_info','provide_info'],
        [update('vehicle_type','oto_7_cho','xe 7 chỗ')],conversation_control={'command':'repeat','source_text':'Nói lại giúp tôi'})))
    response=runner.handle_turn(text)
    state=runner.voice_snapshot()
    assert state['booking_slots']['pickup']['raw'] is None and not state['pending_address_edits']
    assert 'bảy chỗ' in response


def test_hidden_candidate_never_becomes_an_offered_choice():
    ctx=context('1')
    ctx['booking_slots']['pickup']['candidates']=[{'id':'synthetic','revision':0}]
    ctx['presented_question']={'response_id':'current','booking_revision':0,
        'action':{'action_type':'clarify_address','target_slots':['pickup'],'metadata':{'type':'bridge_candidates'}}}
    raw=proposal('1',updates=[update('pickup','1','1',bridge_selection=0)],
                  references=[{'kind':'candidate','response_id':'current','revision':0,'target':'pickup','index':0}])
    with pytest.raises(ExtractorServiceError):validate(raw,ctx)
    ctx['presented_question']['candidate_choices']=[{'target':'pickup','index':0}]
    assert validate(raw,ctx)['extracted_slots'][0]['metadata']['bridge_selection']==0


def test_unbound_denial_of_cancellation_cannot_reject_pending_address(monkeypatch,tmp_path):
    from src.cli.runner import SessionRunner
    from src.testing.robustness.model_fixtures import scripted_proposal
    monkeypatch.setattr(settings,'NLU_ENGINE','model_v2')
    runner=SessionRunner('0','Synthetic',db_path=str(tmp_path/'deny-scope.sqlite3'))
    text='Không hủy, đổi sang xe 7 chỗ.'
    runner.initialize_greeting('Xe đón ở đâu?')
    config={'configurable':{'thread_id':runner.session_id}}
    state=runner.voice_snapshot()
    slot=state['booking_slots']['pickup']
    slot.update(raw='Synthetic POI',address_name='Synthetic POI',formatted='Synthetic POI, Hà Nội',
                status='extracted',requires_confirmation=True,coords={'lat':21.04,'lng':105.8},
                components={'ward':'Nghĩa Đô','province_city':'Hà Nội'},service_area_allowed=True)
    action={'action_type':'confirm_slots','target_slots':['pickup'],'metadata':{'type':'proposed_address'}}
    question={'action':action,'response_id':'address-question','booking_revision':0,'text':'Điểm đón này đúng chưa?'}
    runner.graph.update_state(config,{'booking_slots':state['booking_slots'],'last_bot_action':action,'presented_question':question,'response_plan':[{'kind':'question','text':question['text']}]})
    monkeypatch.setattr('src.services.nlu.model.infer',scripted_proposal)
    runner.handle_turn(text)
    after=runner.voice_snapshot()
    assert after['booking_slots']['pickup']['coords']==slot['coords']
    assert after['booking_slots']['pickup']['requires_confirmation']
    assert after['booking_slots']['vehicle_type']['value']=='oto_7_cho'


def test_contextual_cancel_denial_with_bound_reference_clears_pending_cancel(monkeypatch,tmp_path):
    from src.cli.runner import SessionRunner
    from src.testing.robustness.model_fixtures import scripted_proposal
    monkeypatch.setattr(settings,'NLU_ENGINE','model_v2')
    monkeypatch.setattr('src.services.nlu.model.infer',scripted_proposal)
    runner=SessionRunner('0','Synthetic',db_path=str(tmp_path/'deny-cancel.sqlite3'))
    runner.handle_turn('Tôi muốn hủy yêu cầu đặt xe.')
    assert runner.voice_snapshot()['booking_status']=='cancel_pending'
    runner.handle_turn('Không hủy, tôi vẫn muốn tiếp tục.')
    assert runner.voice_snapshot()['booking_status']=='collecting'


def test_live_cassette_ids_are_deterministic_only_in_sandbox(tmp_path):
    from src.testing.robustness import RunConfig, run_case
    from src.testing.robustness.corpus import roots
    import gzip
    case=next(c for c in roots() if c.id=='flow_01_pickup_confirmed')
    ids=[]
    for i in range(2):
        config=RunConfig(nlu_engine='model_v2',model_fixtures=True,addressbridge='off',
                         output=tmp_path/'evidence',scratch=tmp_path/'scratch',run_id='determinism-'+str(i))
        result=run_case(case,config)
        assert result['status']=='PASS'
        with gzip.open(tmp_path/'evidence'/config.run_id/'cases'/case.id/'trace.json.gz','rt',encoding='utf-8') as f:
            trace=json.load(f)
        ids.append([(t['after']['state'].get('presented_question') or {}).get('response_id') for t in trace['trace']])
    assert ids[0]==ids[1]


def test_explicitly_clear_vehicle_does_not_leave_previous_selection(monkeypatch,tmp_path):
    from src.cli.runner import SessionRunner
    monkeypatch.setattr(settings,'NLU_ENGINE','model_v2')
    choose, clear='Cho tôi xe 4 chỗ.','Xóa lựa chọn loại xe giúp tôi.'
    monkeypatch.setattr('src.services.nlu.model.infer',Mock(side_effect=[
        proposal(choose,updates=[update('vehicle_type','oto_4_cho','xe 4 chỗ')]),
        proposal(clear,['change_info'],[update('vehicle_type',None,clear,operation='clear')]),
    ]))
    runner=SessionRunner('0','Synthetic',db_path=str(tmp_path/'clear.sqlite3'))
    runner.handle_turn(choose)
    assert runner.voice_snapshot()['booking_slots']['vehicle_type']['value']=='oto_4_cho'
    runner.handle_turn(clear)
    state=runner.voice_snapshot()
    assert state['booking_slots']['vehicle_type']['value'] is None
    assert state['nlu_error'] is None and not state['ready_to_book']
