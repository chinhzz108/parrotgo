"""Regression contracts for seven-province, speech recovery and bounded maps."""

import copy
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from src.config import settings
from src.core.state import create_initial_state, empty_address_slot
from src.services.nlu.extractor import run_llm_extractor
from src.services.service_area import in_service_area


@pytest.mark.parametrize('province', ['Hà Nội','Bắc Ninh','Phú Thọ','Ninh Bình','Hưng Yên','Hải Phòng','Quảng Ninh',
                                     'Bắc Giang','Vĩnh Phúc','Hòa Bình','Hà Nam','Nam Định','Thái Bình','Hải Dương'])
def test_service_province_and_former_names_without_radius(province):
    assert in_service_area({'lat':22,'lng':105.84}, province)


@pytest.mark.parametrize('province', ['Thái Nguyên','Lào Cai','Thanh Hóa','TP. Hồ Chí Minh'])
def test_nationwide_provinces_are_supported(province):
    assert in_service_area({'lat':21.03,'lng':105.84}, province)


@pytest.mark.parametrize('province', [None, '', 'Singapore'])
def test_unknown_locality_is_not_a_verified_address(province):
    assert not in_service_area({'lat':21.03,'lng':105.84}, province)
    assert not in_service_area(None, 'Hà Nội')


def test_short_scope_and_specific_province_answers():
    from src.services.service_area import coverage_answer, SERVICE_PROVINCES
    assert 'toàn quốc' in coverage_answer('Phạm vi phục vụ ở đâu?')
    assert all(p in coverage_answer('Hỗ trợ những tỉnh nào?') for p in SERVICE_PROVINCES)
    assert 'có hỗ trợ tại Phú Thọ' in coverage_answer('Có hỗ trợ Vĩnh Phúc không?')
    assert 'có hỗ trợ tại Thái Nguyên' in coverage_answer('Thái Nguyên có hỗ trợ không?')
    assert run_llm_extractor(context('Hỗ trợ những tỉnh nào?'))['intents']==['ask_question']


def test_scope_question_does_not_discard_adjacent_pickup(monkeypatch):
    monkeypatch.setattr(settings,'LLM_MODE','mock')
    result=run_llm_extractor(context('đón tôi tại Lăng Bác, hỗ trợ những tỉnh nào?'))
    assert 'ask_question' in result['intents']
    assert any(u['slot_name']=='pickup' and u['value']=='Lăng Bác' for u in result['extracted_slots'])


def context(text, target='destination', kind='ask_slot'):
    return {'user_text':text,'booking_slots':create_initial_state('s','0','T','2026-10-15T10:00:00+07:00')['booking_slots'],
            'last_bot_action':{'action_type':kind,'target_slots':[target] if target else [],'metadata':{}}}


@pytest.mark.parametrize('text', ['xe máy','đặt máy bay','cho tôi đi tàu hỏa','đổi sang xe máy','tôi muốn đi máy bay'])
def test_unsupported_vehicle_never_becomes_car(text, monkeypatch):
    monkeypatch.setattr(settings,'LLM_MODE','mock')
    result = run_llm_extractor(context(text,'vehicle_type'))
    assert result['unsupported_vehicle']
    assert not [u for u in result['extracted_slots'] if u['slot_name']=='vehicle_type']
    assert not result['extracted_slots']


@pytest.mark.parametrize('text', ['đón tôi ở ga tàu hỏa Hà Nội','mang xe máy theo được không?', 'không đi xe máy'])
def test_station_cargo_and_negation_are_not_unsupported_requests(text, monkeypatch):
    monkeypatch.setattr(settings,'LLM_MODE','mock')
    assert not run_llm_extractor(context(text))['unsupported_vehicle']


def test_unsupported_vehicle_keeps_address(monkeypatch):
    monkeypatch.setattr(settings,'LLM_MODE','mock')
    result = run_llm_extractor(context('đón tôi ở Lăng Bác, đặt máy bay'))
    assert result['unsupported_vehicle'] == 'máy bay'
    assert result['extracted_slots'][0]['value'] == 'Lăng Bác'


@pytest.mark.parametrize('phrase', ['Hồ Tây','Vincom','Lăng Bác','Vincom ở Ocean Park','bảo tàng ở đường Trường Chinh','bệnh viện ở phường Bạch Đằng'])
@pytest.mark.parametrize('target', ['pickup','destination','stopovers:0'])
def test_bare_and_descriptive_address_follows_focus(phrase,target):
    result = run_llm_extractor(context(phrase,target))
    update = result['extracted_slots'][0]
    assert update['slot_name']==target
    assert update['value']==phrase
    assert update['source_text']==phrase


def test_known_edge_noise_and_ambiguous_roles():
    result = run_llm_extractor(context('ờ abc Hồ Tây xyz ạ'))
    assert result['extracted_slots'][0]['value']=='Hồ Tây'
    result = run_llm_extractor(context('Hồ Tây',None))
    assert result['address_role_needed']=='Hồ Tây'
    result = run_llm_extractor(context('Hồ Tây hay Lăng Bác'))
    assert result['intents']==['unclear'] and not result['extracted_slots']


def test_short_address_rule_does_not_consume_other_booking_information():
    from src.services.address_inputs import short_address
    assert short_address(context('Hồ Tây, xe bảy chỗ')) is None
    assert short_address(context('Vincom, 5 người, ngày mai 9 giờ')) is None


def outcome(name='Keangnam',status='SUCCESS',pid='k'):
    slot=empty_address_slot()
    slot.update(address_name=name,formatted=name+', phường A, Hà Nội',place_id=pid,raw=name,
                status='extracted',requires_confirmation=True,coords={'lat':21.03,'lng':105.84},
                components={'ward':'phường A','province_city':'Hà Nội'},service_area_allowed=True)
    return {'tool_status':status,'slot':slot}


def test_alias_qualifiers_limits_and_conflict_arbitration(monkeypatch):
    from src.services.stt_aliases import variants, combine
    assert variants('cang nam, Hà Nội')==['Keangnam, Hà Nội']
    assert variants('tòa nhà cang nam, Hà Nội')==['tòa nhà Keangnam, Hà Nội']
    assert not variants('cang nam, Hải Phòng')
    assert variants('e ông mo số 12, Hà Nội')==['AEON Mall số 12, Hà Nội']
    monkeypatch.setattr('src.services.map_resolver.geo_cache.lookup_address',lambda q:[])
    result=combine('cang nam',[('cang nam',outcome('Cảng miền Nam',pid='a')),('Keangnam',outcome())])
    assert result['tool_status']=='AMBIGUOUS'
    result=combine('cang nam',[('cang nam',outcome('Cảng Nam',pid='a')),('Keangnam',outcome())])
    assert result['slot']['place_id']=='a'  # A real original name wins.
    result=combine('Vinh Quang',[('Vinh Quang',outcome('Vinh Quang',pid='a')),('Vincom',outcome('Vincom',pid='b'))])
    assert result['slot']['address_name']=='Vinh Quang'
    result=combine('cang nam',[('cang nam',outcome(status='NOT_FOUND')),('Keangnam',outcome())])
    assert result['slot']['address_name']=='Keangnam' and result['slot']['requires_confirmation']
    assert len(result['slot']['resolution_provenance'])==2
    result=combine('cang nam',[('cang nam',outcome(status='API_ERROR')),('Keangnam',outcome())])
    assert result['tool_status']=='API_ERROR'


def test_alias_same_place_and_unidentified_results_do_not_merge(monkeypatch):
    from src.services.stt_aliases import combine
    monkeypatch.setattr('src.services.map_resolver.geo_cache.lookup_address',lambda q:[])
    result=combine('cang nam',[('cang nam',outcome()),('Keangnam',outcome())])
    assert result['tool_status']=='SUCCESS'
    a,b=outcome('A',pid=None),outcome('B',pid=None)
    assert combine('cang nam',[('cang nam',a),('Keangnam',b)])['tool_status']=='AMBIGUOUS'


def test_map_pool_bounds_all_slots_and_aliases(monkeypatch):
    from src.core.nodes.map_service import map_service_node
    monkeypatch.setattr(settings,'MAP_PARALLEL_ENABLED',True)
    monkeypatch.setattr(settings,'STT_ALIAS_ENABLED',True)
    state=create_initial_state('s','0','T','2026-10-15T10:00:00+07:00')
    state['input_source']='voice'
    state['turn_extracted_slots']=[{'slot_name':s,'value':'cang nam','metadata':{}} for s in ['pickup','destination']]
    lock=threading.Lock()
    active=peak=0
    def resolve(**kwargs):
        nonlocal active,peak
        with lock:
            active+=1
            peak=max(peak,active)
        time.sleep(.02)
        with lock:
            active-=1
        return outcome()
    monkeypatch.setattr('src.core.nodes.map_service.resolve_address_update',resolve)
    result=map_service_node(state)
    assert 1<peak<=3
    assert list(result['map_service_result']['addresses'])==['pickup','destination']
    assert len(result['map_service_result']['addresses']['pickup']['resolution_provenance'])==2
    state['input_source']='text'
    assert not map_service_node(state)['map_service_result']['addresses']['pickup']['resolution_provenance']


def test_singleflight_waiters_get_independent_copies(monkeypatch):
    from src.services.vietmap_v4 import _get_json
    from src.services.ttl_cache import TTLCache
    monkeypatch.setattr(settings,'MAP_SINGLEFLIGHT_ENABLED',True)
    started,release=threading.Event(),threading.Event()
    calls=[]
    def get(*args,**kwargs):
        calls.append(1)
        started.set()
        assert release.wait(2)
        return SimpleNamespace(status_code=200,json=lambda:[{'ref_id':'x'}])
    client=SimpleNamespace(api_key='test',_v4_cache=TTLCache(),_get_http_client=lambda:SimpleNamespace(get=get))
    with ThreadPoolExecutor(max_workers=2) as pool:
        first=pool.submit(_get_json,client,'autocomplete',{'text':'x'})
        assert started.wait(1)
        second=pool.submit(_get_json,client,'autocomplete',{'text':'x'})
        cancelled=pool.submit(_get_json,client,'autocomplete',{'text':'x'})
        assert cancelled.cancel()  # Queued consumer cancellation cannot cancel the owner.
        release.set()
        a,b=first.result(2),second.result(2)
    assert len(calls)==1
    a[0]['ref_id']='changed'
    assert b[0]['ref_id']=='x'


def test_outing_catalog_coverage_and_provenance():
    from src.services.outing import places
    entries=places()
    assert len(entries)==21 and len({p['id'] for p in entries})==21
    assert set(Counter(p['province'] for p in entries).values())=={3}
    for province in {p['province'] for p in entries}:
        assert {p['activity'] for p in entries if p['province']==province}=={'shopping','dining','sightseeing'}
    assert all(p['sources'] and p['address'] for p in entries)


def test_outing_negation_and_question_never_accept_named_place(monkeypatch):
    from src.services.outing import interpret_outing, places
    monkeypatch.setattr(settings,'OUTING_ENABLED',True)
    place=places()[0]
    ctx={**context(''), 'outing_state':{'options':[place]},
         'presented_question':{'action':{'metadata':{'type':'outing'}}}}
    result=interpret_outing({**ctx,'user_text':'không đi '+place['name']})
    assert result is None or not result.get('extracted_slots')
    assert interpret_outing({**ctx,'user_text':place['name']+' có xa không?'}) is None


def test_role_and_outing_roundtrip_use_reducer_and_confirmation(tmp_path,monkeypatch):
    from src.cli.runner import SessionRunner
    monkeypatch.setattr(settings,'LLM_MODE','mock')
    monkeypatch.setattr(settings,'MAP_MODE','mock')
    monkeypatch.setattr(settings,'RAG_ENABLED',False)
    monkeypatch.setattr(settings,'OUTING_ENABLED',True)
    monkeypatch.setattr(settings,'GEO_DATA_PATH',str(tmp_path/'places.json'))
    runner=SessionRunner(phone='0900000000',name='Test',db_path=str(tmp_path/'b.db'))
    runner.handle_turn('Hồ Tây')
    assert runner.voice_snapshot()['booking_slots']['pickup']['raw']=='Hồ Tây'
    runner.handle_turn('đi đến Hồ Tây')
    assert runner.voice_snapshot()['booking_slots']['destination']['raw']=='Hồ Tây'
    runner.handle_turn('cho tôi đi chơi')
    assert not runner.voice_snapshot()['outing_state'].get('activity')
    runner.handle_turn('mua sắm')
    assert runner.voice_snapshot()['outing_state']['activity']=='shopping'
    runner.handle_turn('Hải Phòng')
    state=runner.voice_snapshot()
    assert state['outing_state']['options'][0]['name']=='AEON MALL Hải Phòng Lê Chân'
    before=copy.deepcopy(state['booking_slots'])
    runner.handle_turn('vâng')
    assert runner.voice_snapshot()['booking_slots']==before
    runner.handle_turn('chọn một')
    state=runner.voice_snapshot()
    assert state['outing_state'] is None
    assert 'AEON MALL Hải Phòng' in state['booking_slots']['destination']['raw']
    assert state['booking_slots']['destination']['status']!='confirmed'


def test_legacy_motorcycle_cannot_confirm_booking():
    from src.core.nodes.state_reducer import state_reducer_node
    from src.core.nodes.action_policy import action_policy_node
    state=create_initial_state('s','0','T','2026-10-15T10:00:00+07:00')
    state['booking_slots']['vehicle_type']={'value':'xe_may','status':'confirmed'}
    state.update(intents=['confirm'],last_bot_action={'action_type':'confirm_booking','target_slots':[], 'metadata':{'booking_revision':0}})
    state.update(state_reducer_node(state))
    assert not state['ready_to_book'] and state['booking_status']!='booking_pending'
    assert action_policy_node(state)['last_bot_action']['metadata']['type']=='unsupported_vehicle'


def test_unsupported_vehicle_advice_does_not_use_historical_faq():
    from src.services.vehicle_advice import answer_vehicle_question
    faq=Mock()
    result=answer_vehicle_question('Giá xe máy bao nhiêu?',context('')['booking_slots'],faq)
    assert result['source']=='vehicle_policy'
    assert 'bốn chỗ và bảy chỗ' in result['answer_text']
    faq.search_faq_policy.assert_not_called()


@pytest.mark.parametrize('phrase,expected', [('Không, ở đường Trường Chinh','augment'),
                                          ('Không, Vincom ở Ocean Park','augment'),
                                          ('Không, đổi sang Lăng Bác','replace')])
def test_corrections_preserve_description_without_rejected_components(phrase,expected,monkeypatch):
    from src.services.address_refinement import merge_address_detail
    monkeypatch.setattr(settings,'LLM_MODE','mock')
    result=run_llm_extractor(context(phrase,'destination','confirm_slots'))
    update=result['extracted_slots'][0]
    assert update['slot_name']=='destination' and update['metadata']['operation']==expected
    if expected=='replace':
        assert update['value']=='Lăng Bác'
    else:
        merged=merge_address_detail('bảo tàng, đường A, Hà Nội',update['value'])
        assert 'không' not in merged.lower()
        if 'Trường Chinh' in phrase:
            assert 'đường A' not in merged


def test_alias_parallel_slot_error_keeps_other_result(monkeypatch):
    from src.core.nodes.map_service import map_service_node
    monkeypatch.setattr(settings,'MAP_PARALLEL_ENABLED',True)
    state=create_initial_state('s','0','T','2026-10-15T10:00:00+07:00')
    original=copy.deepcopy(state['booking_slots'])
    state['turn_extracted_slots']=[{'slot_name':s,'value':'X','metadata':{}} for s in ['pickup','destination']]
    def resolve(**kwargs):
        if kwargs['target']=='pickup':
            raise RuntimeError('simulated provider error')
        return outcome()
    monkeypatch.setattr('src.core.nodes.map_service.resolve_address_update',resolve)
    result=map_service_node(state)
    assert result['tool_status']=='API_ERROR'
    assert result['map_service_result']['addresses']['destination']['place_id']=='k'
    assert state['booking_slots']==original
