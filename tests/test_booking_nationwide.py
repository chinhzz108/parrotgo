"""Committed outcome delivery and original-address geographic regression tests."""
import asyncio
import copy
import json
import sqlite3
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from src.config import settings
from src.core.state import create_initial_state
from src.services import vietmap_v4
from src.services.driver_address import result_to_driver_address
from src.services.map_resolver import resolve_address_update
from test_voice_controller import controller, eventually, real_runner


def row(name='Cầu Giấy', city='Hà Nội', street='Cầu Giấy', ref='street'):
    return {'ref_id':ref,'name':name,'display':f'{name}, {city}',
            'street':street,'ward':'Phường Cầu Giấy','city':city,'hs_num':None}


def provider(monkeypatch, rows, detail=None):
    calls=[]
    def get(client, endpoint, params):
        calls.append((endpoint,params))
        return rows if 'autocomplete' in endpoint else detail or {**rows[-1], 'lat':21.03,'lng':105.8}
    monkeypatch.setattr(vietmap_v4,'_get_json',get)
    return calls


@pytest.mark.parametrize('bridge',['off','on'])
def test_original_address_before_fallback_and_no_ward_pin(monkeypatch,bridge):
    state=create_initial_state('s','0','Synthetic','2026-10-16T10:00:00+07:00')
    monkeypatch.setattr('src.services.map_resolver.geo_cache.lookup_address',lambda q:[])
    ward=row('Phường Cầu Giấy',street=None,ref='ward')
    calls=provider(monkeypatch,[ward])
    monkeypatch.setattr('src.services.map_resolver.vietmap_client.resolve_address',
                        lambda q,**kw:vietmap_v4.resolve(SimpleNamespace(api_key='synthetic'),q,kw.get('metadata',{})))
    result=resolve_address_update({'value':'12 Cầu Giấy, Hà Nội','metadata':{'_bridge_mode':bridge}},
                                  'destination',None,state['booking_slots'])
    assert result['tool_status']=='AMBIGUOUS'
    assert result['slot']['raw']=='12 Cầu Giấy, Hà Nội'
    assert result['slot']['clarification_kind']=='need_place'
    assert result['slot']['coords'] is None
    assert [params['text'] for _,params in calls]==['12 Cầu Giấy, Hà Nội','Cầu Giấy, Hà Nội']
    assert all('autocomplete' in endpoint for endpoint,_ in calls)


def test_street_after_administrative_first_candidate(monkeypatch):
    calls=provider(monkeypatch,[row('Phường Cầu Giấy',street=None,ref='ward'),row()])
    result=vietmap_v4.resolve(SimpleNamespace(api_key='synthetic'),'12 Cầu Giấy, Hà Nội',{})
    assert result['tool_status']=='SUCCESS'
    assert calls[-1][1]['refid']=='street'
    final=result_to_driver_address(result,'12 Cầu Giấy, Hà Nội','destination')
    assert final['address_name']=='12 Cầu Giấy'
    assert final['requires_confirmation']


def test_exact_street_name_beats_extra_provider_qualifiers(monkeypatch):
    calls=provider(monkeypatch,[row('12 Đường Cầu Giấy 228 Tổ Dân Phố Số 24',street=None,ref='other'),
                               row('12 Đường Cầu Giấy',street=None,ref='exact')])
    result=vietmap_v4.resolve(SimpleNamespace(api_key='synthetic'),'12 Cầu Giấy, Hà Nội',{})
    assert calls[-1][1]['refid']=='exact'
    final=result_to_driver_address(result,'12 Cầu Giấy, Hà Nội','destination')
    assert final['address_name']=='12 Cầu Giấy'
    assert '228' not in final['formatted']


@pytest.mark.parametrize('raw',['Phường Cầu Giấy, Hà Nội','Cầu Giấy, Hà Nội'])
def test_ward_only_does_not_fetch_place(monkeypatch,raw):
    calls=provider(monkeypatch,[row('Phường Cầu Giấy',street=None)])
    result=vietmap_v4.resolve(SimpleNamespace(api_key='synthetic'),raw,{})
    assert result['clarification_kind']=='need_place'
    assert len(calls)==1


@pytest.mark.parametrize('cities,expected', [(['Hà Nội'],'SUCCESS'),(['Hồ Chí Minh'],'SUCCESS'),
                                          (['Hà Nội','Hồ Chí Minh'],'AMBIGUOUS'),([None],'AMBIGUOUS')])
def test_no_province_is_not_out_of_area(monkeypatch,cities,expected):
    provider(monkeypatch,[row('54 Nguyễn Chí Thanh',city,'Nguyễn Chí Thanh',str(i)) for i,city in enumerate(cities)])
    result=vietmap_v4.resolve(SimpleNamespace(api_key='synthetic'),'54 Nguyễn Chí Thanh',{})
    assert result['tool_status']==expected
    assert result.get('clarification_kind')!='out_of_area'
    if expected=='AMBIGUOUS': assert result['clarification_kind']=='city'


def test_selected_ward_cannot_bypass_guard(monkeypatch):
    ward=row('Phường Cầu Giấy',street=None)
    provider(monkeypatch,[ward])
    selected=vietmap_v4.candidate(ward)
    result=vietmap_v4.resolve(SimpleNamespace(api_key='synthetic'),'12 Cầu Giấy, Hà Nội',{'selected_candidate':selected})
    assert result['tool_status']=='AMBIGUOUS'
    assert result['coords'] is None
    final=result_to_driver_address({**selected,'coords':{'lat':21,'lng':105},'tool_status':'SUCCESS'},'12 Cầu Giấy, Hà Nội','pickup')
    assert final['tool_status']=='AMBIGUOUS' and final['coords'] is None


def test_provider_failure_does_not_trigger_simplified_search(monkeypatch):
    monkeypatch.setattr('src.services.map_resolver.geo_cache.lookup_address',lambda q:[])
    lookup=Mock(return_value={'tool_status':'API_ERROR'})
    monkeypatch.setattr('src.services.map_resolver.vietmap_client.resolve_address',lookup)
    state=create_initial_state('s','0','Synthetic','2026-10-16T10:00:00+07:00')
    result=resolve_address_update({'value':'12 Cầu Giấy, Hà Nội'},'destination',None,state['booking_slots'])
    assert result['tool_status']=='API_ERROR' and lookup.call_count==1


def test_booking_result_is_atomic_idempotent_and_restorable(real_runner):
    from test_booking_suggestions import ready_trip
    runner=real_runner
    from src.db.dashboard_migrations import migrate_dashboard
    migrate_dashboard(runner.db.db_path)
    runner.handle_turn('Xin chào')
    state=runner.voice_snapshot()
    ready_trip(SimpleNamespace(state=state))
    state.update(presented_question={'text':'Thông tin chuyến đúng chưa ạ?', 'action':state['last_bot_action'],
                                    'booking_revision':state['booking_revision'],'response_id':'current'})
    runner.graph.update_state({'configurable':{'thread_id':runner.session_id}},state)
    reply=runner.handle_turn('Đúng rồi')
    final=runner.voice_snapshot()
    assert final['booking_status']=='booked'
    assert final['booking_id'] not in reply
    assert final['booking_reference'] in reply
    assert final['response_plan'][0]['text']==reply
    with sqlite3.connect(runner.db.db_path) as db:
        assert db.execute('SELECT count(*) FROM bookings').fetchone()[0]==1
        assert db.execute('SELECT bot_response FROM session_messages ORDER BY turn_index DESC LIMIT 1').fetchone()[0]==reply
    assert runner.db.persist_turn(final)['booking_id']==final['booking_id']
    restored=runner.resume_request(runner.db.request_id,authorized_session_id=runner.session_id)
    assert restored['booking_id']==final['booking_id']
    assert restored['final_response_text']==reply


def test_terminal_waits_for_own_playout_and_result_ack(monkeypatch):
    async def exercise():
        c,runner,session,events=controller()
        c.delivery.required=True
        c.terminal=True
        state={'booking_status':'booked','booking_id':'synthetic-id','final_response_text':'Đã lưu. Mã đơn synthetic-id.'}
        c.notify_terminal(state)
        result=next(e for e in events if e['type']=='booking_result')
        waiter=asyncio.create_task(c.wait_for_terminal_playout())
        await asyncio.sleep(.06)
        assert not waiter.done()  # no active processing/handle yet
        speech=c.spawn(c.speak(state['final_response_text'],'response'))
        await eventually(lambda:bool(session.speeches))
        c.on_booking_result_ack({'result_id':'old','booking_id':'synthetic-id'})
        c.on_playback_finished(False,'old','old-playback')
        assert not waiter.done()
        session.speeches[-1][2].finish()
        await speech
        await asyncio.sleep(.06)
        assert not waiter.done()  # playout alone does not acknowledge UI result
        c.on_booking_result_ack(result)
        assert await asyncio.wait_for(waiter,.2)=='delivered'
        await c.aclose()
    asyncio.run(exercise())


def test_terminal_stall_and_tts_failure_preserve_committed_result(monkeypatch):
    async def exercise():
        c,runner,session,events=controller()
        monkeypatch.setattr(settings,'VOICE_CLOSE_TIMEOUT_SECONDS',.03)
        c.delivery.required=True
        c.notify_terminal({'booking_status':'booked','booking_id':'id','final_response_text':'Saved id.'})
        assert await c.wait_for_terminal_playout()=='delivery_timeout'
        event=next(e for e in events if e['type']=='booking_result')
        session.say=Mock(side_effect=RuntimeError('synthetic TTS failure'))
        with pytest.raises(RuntimeError): await c.speak('Saved id.','response')
        c.on_booking_result_ack(event)
        assert await c.wait_for_terminal_playout()=='output_failed'
        assert c.terminal_delivery['booking_id']=='id'
        await c.aclose()
    asyncio.run(exercise())


def test_terminal_audio_progress_extends_idle_budget(monkeypatch):
    async def exercise():
        c,runner,session,events=controller()
        monkeypatch.setattr(settings,'VOICE_CLOSE_TIMEOUT_SECONDS',.03)
        c.notify_terminal({'booking_status':'booked','booking_id':'id','final_response_text':'Saved id.'})
        speech=c.spawn(c.speak('Saved id.','response'))
        await eventually(lambda:bool(session.speeches))
        waiter=asyncio.create_task(c.wait_for_terminal_playout())
        for index in range(6):
            await asyncio.sleep(.01)
            c.on_playback_progress(index,10,c.delivery.current['playback_id'])
        assert not waiter.done()
        session.speeches[-1][2].finish()
        await speech
        assert await asyncio.wait_for(waiter,.2)=='delivered'
        await c.aclose()
    asyncio.run(exercise())


@pytest.mark.parametrize('clarification',['need_place','need_ward','city','missing_reference','pickup_detail','narrow'])
def test_harness_never_approves_a_request_for_more_address_detail(clarification):
    from src.testing.robustness.engine import _safe_answer, DriverBlocked
    runner=Mock()
    runner.voice_snapshot.return_value={'last_bot_action':{'action_type':'clarify_address','target_slots':['destination']},
                                      'presented_question':{'action':{'action_type':'clarify_address','target_slots':['destination']}},
                                      'booking_slots':{'destination':{'clarification_kind':clarification}}}
    with pytest.raises(DriverBlocked,match='declared synthetic detail'):
        _safe_answer(runner,{})
    assert _safe_answer(runner,{'clarification_answers':{'destination':'Đường Cầu Giấy, Hà Nội'}})=='Đường Cầu Giấy, Hà Nội'


def test_terminal_retires_late_input_that_could_pause_goodbye():
    async def exercise():
        c,runner,session,events=controller()
        c.user_speaking=c.awaiting_stt_final=True
        c.partial='synthetic late partial'
        c.final_parts=['synthetic duplicate final']
        c.paused=c.ducked=True
        c.overlap_task=c.spawn(asyncio.sleep(10))
        c.notify_terminal({'booking_status':'booked','booking_id':'id','final_response_text':'Saved id.'})
        await asyncio.sleep(0)
        assert not c.user_speaking and not c.awaiting_stt_final
        assert not c.partial and not c.final_parts
        assert c.overlap_task.cancelled()
        assert not c.paused and not c.ducked
        session.output.audio.resume.assert_called_once()
        await c.aclose()
    asyncio.run(exercise())


def test_harness_blocks_target_before_wrong_context(tmp_path,monkeypatch):
    from src.testing.robustness.corpus import roots
    from src.testing.robustness.engine import run_suite
    from src.testing.robustness.models import RunConfig
    from src.core.state import empty_address_slot
    def unresolved(**kwargs):
        slot=empty_address_slot()
        slot.update(raw=str(kwargs['update']['value']),status='needs_clarification',clarification_kind='need_place')
        return {'slot':slot,'tool_status':'AMBIGUOUS'}
    monkeypatch.setattr('src.core.nodes.map_service.resolve_address_update',unresolved)
    case=next(c for c in roots() if c.id=='correction_09_destination_pending')
    summary=run_suite([case],RunConfig(output=tmp_path/'reports',scratch=tmp_path/'scratch',run_id='setup',addressbridge='off'))
    result=json.loads((__import__('pathlib').Path(summary['directory'])/'results.jsonl').read_text(encoding='utf-8'))
    assert result['setup_status']=='failed' and result['target_status']=='not_run'
    assert result['failure_categories']==['setup_failed','target_not_run']
    assert result['events_executed']==1 and result['status']!='PASS'


def test_harness_separates_target_assertion_failure(tmp_path):
    from src.testing.robustness.engine import run_suite
    from src.testing.robustness.models import RunConfig, Scenario, Event, Check
    case=Scenario(id='target_failure',family='regression',title='Synthetic target assertion',context='fresh',
                  events=[Event(text='Cho tôi xe 4 chỗ.',checks=[Check(path='state.booking_slots.vehicle_type.value',op='eq',value='oto_7_cho',reason='injected target failure')])])
    summary=run_suite([case],RunConfig(output=tmp_path/'reports',scratch=tmp_path/'scratch',run_id='target',addressbridge='off'))
    result=json.loads((__import__('pathlib').Path(summary['directory'])/'results.jsonl').read_text(encoding='utf-8'))
    assert result['setup_status']=='passed' and result['target_status']=='failed'
    assert result['failure_categories']==['target_assertion_failed']
