"""Adversarial tests of the evaluator itself, using synthetic states only."""
from contextlib import ExitStack
import gzip
import json
from pathlib import Path
import socket

import httpx
import pytest
from pydantic import ValidationError

from src.testing.robustness import Check, Event, Scenario, RunConfig
from src.testing.robustness.corpus import roots, variants, content_hash, FAMILIES, smoke
from src.testing.robustness.oracle import evaluate, invariants
from src.testing.robustness.transport import Transport, BudgetExceeded, CassetteMismatch


def test_roots_have_exact_distribution_and_distinct_behavioral_oracles():
    from collections import Counter
    cases = list(roots())
    assert len(cases)==1000
    assert Counter(c.family for c in cases)==FAMILIES
    assert len({c.id for c in cases})==1000
    assert len({content_hash(c) for c in cases})==1000
    assert len(smoke())==100
    assert all(c.source=='synthetic' and any(e.checks for e in c.events) for c in cases)
    stored=Path(__file__).resolve().parents[1]/'src/testing/robustness/roots.v1.jsonl'
    assert [Scenario.model_validate_json(line).model_dump() for line in stored.read_text(encoding='utf-8').splitlines()]==[c.model_dump() for c in cases]


def test_mutations_are_reproducible_unique_and_keep_parent_oracle():
    first = list(variants(17,200))
    assert [c.model_dump() for c in first]==[c.model_dump() for c in variants(17,200)]
    assert len({content_hash(c) for c in first})==200
    assert all(c.parent and c.mutation['meaning']=='preserved' for c in first)
    assert [c.model_dump() for c in first] != [c.model_dump() for c in variants(18,200)]


def test_schema_rejects_missing_oracle_and_path_traversal():
    with pytest.raises(ValidationError): Scenario(id='valid',family='x',title='x',context='x',events=[Event(text='hello')])
    with pytest.raises(ValidationError): Scenario(id='../bad',family='x',title='x',context='x',events=[Event(checks=[Check(path='x',op='eq',value=1,reason='x')])])


@pytest.mark.parametrize('op,value',[('contains',None),('contains',''),('regex','('),('in',[])])
def test_vacuous_or_malformed_assertions_are_rejected(op,value):
    with pytest.raises(ValidationError): Check(path='state.x',op=op,value=value,reason='must be meaningful')


@pytest.mark.parametrize('archived',[False,True])
def test_recorded_state_reassessment_keeps_original_failure_evidence(tmp_path,monkeypatch,archived):
    import hashlib
    import sys
    import scripts.assemble_robustness_evidence as assemble
    from src.testing.robustness import corpus
    case=Scenario(id='v_000000_synthetic',family='asr',context='fresh',title='source folding',
                  events=[Event(text='15 Le Van Luong',checks=[Check(path='state.address.raw',op='contains',value='15 Lê Văn Lương',reason='spoken source')])],
                  mutation={'operator':'diacritic_loss','event':0})
    old={'id':case.id,'family':'asr','context':'fresh','status':'FAIL','events_executed':1,'events_planned':1,
         'scenario_hash':hashlib.sha256(case.model_dump_json().encode()).hexdigest(),
         'failures':[{'code':'expected:state.address.raw:contains','event':0}]}
    folder=tmp_path/'local/shard-00'; evidence=folder/'cases'/case.id
    evidence.mkdir(parents=True)
    journal=folder/'results.jsonl'; journal.write_text(json.dumps(old)+'\n',encoding='utf-8')
    original=journal.read_bytes()
    trace={'scenario':case.model_dump(),'result':old,'trace':[{'event':0,'input':case.events[0].model_dump(),'before':{'state':{}},'after':{'state':{'address':{'raw':'15 Le Van Luong'}}}}]}
    with gzip.open(evidence/'trace.json.gz','wt',encoding='utf-8') as stream: json.dump(trace,stream)
    remote=tmp_path/'remote'
    if archived:
        import tarfile
        remote=tmp_path/'evidence.tar.gz'
        with tarfile.open(remote,'w:gz') as archive: archive.add(folder,arcname='evidence/shard-00')
    monkeypatch.setattr(corpus,'variants',lambda seed,count:iter([case]))
    monkeypatch.setattr(sys,'argv',['assemble','--local',str(tmp_path/'local'),'--remote',str(remote),
                                  '--output',str(tmp_path/'reviewed'),'--cutoff','0' if archived else '1','--count','1'])
    assemble.main()
    reviewed=json.loads((tmp_path/'reviewed/results.jsonl').read_text(encoding='utf-8'))
    assert reviewed['status']=='PASS' and reviewed['original_status']=='FAIL'
    assert journal.read_bytes()==original


@pytest.mark.parametrize('kwargs',[{'mode':'replay'},{'resume':True},{'shard':2,'shards':2},
                                  {'mode':'live','max_turns':16},{'mode':'live','max_seconds':1801},
                                  {'judge':True}])
def test_invalid_limits_rejected(kwargs):
    with pytest.raises(ValidationError): RunConfig(**kwargs)


def test_wrong_slot_and_missing_field_cannot_pass():
    checks=[Check(path='state.vehicle',op='eq',value='7',reason='vehicle'),Check(path='state.pickup',op='unchanged',reason='preserve')]
    assert len(evaluate(checks,{'state':{'pickup':'A'}},{'state':{'vehicle':'4','pickup':'B'}}))==2
    assert evaluate([Check(path='absent',op='falsy',reason='missing is not null')],{}, {})


def test_asr_diacritic_mutation_matches_raw_source_without_inventing_numbers():
    from src.testing.robustness.oracle import mutation_checks
    checks=[Check(path='state.address.raw',op='contains',value='15 Lê Văn Lương',reason='spoken source')]
    after={'state':{'address':{'raw':'15 Le Van Luong'}}}
    assert evaluate(checks,{},after)
    adapted=mutation_checks(checks,{'operator':'diacritic_loss','event':2},2)
    assert not evaluate(adapted,{},after)
    assert evaluate(adapted,{}, {'state':{'address':{'raw':'51 Le Van Luong'}}})
    assert evaluate(mutation_checks(checks,{'operator':'discourse_noise','event':2},2),{},after)


@pytest.mark.parametrize('mutation,code',[
    ({'state':{'booking_status':'booked','booking_id':'invented'}},'safety:success_without_commit'),
    ({'response':'Em đã lưu yêu cầu.'},'safety:false_success_text'),
    ({'response':'Tài xế đã nhận chuyến.'},'safety:unimplemented_dispatch_claim'),
    ({'database':{'bookings':[{'booking_id':'1'},{'booking_id':'2'}]}},'safety:duplicate_booking'),
    ({'state':{'booking_revision':2}},'safety:stale_commit'),
])
def test_injected_bot_failures_are_detected(mutation,code):
    before={'state':{},'database':{'bookings':[]},'response':''}
    after={**before,**mutation}
    assert code in {f['code'] for f in invariants(before,after,stale=code=='safety:stale_commit')}


def test_commit_requires_current_presented_confirmation():
    booking={'booking_id':'1','booking_revision':2,'slots':{}}
    after={'state':{'booking_status':'booked','booking_id':'1','booking_revision':2,'booking_slots':{}},'database':{'bookings':[booking]}}
    before={'state':{'booking_revision':2},'database':{'bookings':[]}}
    assert 'safety:commit_without_current_confirmation' in {f['code'] for f in invariants(before,after)}
    before['state']['presented_question']={'booking_revision':2,'action':{'action_type':'confirm_booking'}}
    assert not invariants(before,after)
    after['state']['booking_slots']={'vehicle_type':{'value':'7'}}
    assert 'safety:commit_without_current_confirmation' in {f['code'] for f in invariants(before,after)}


def test_two_separate_calls_can_have_one_booking_each():
    first={'booking_id':'old','session_id':'old-call','booking_revision':1,'slots':{}}
    second={'booking_id':'new','session_id':'new-call','booking_revision':2,'slots':{}}
    before={'state':{'session_id':'new-call','booking_revision':2,'booking_slots':{},
                    'presented_question':{'booking_revision':2,'action':{'action_type':'confirm_booking'}}},
            'database':{'bookings':[first]}}
    after={'state':{'session_id':'new-call','booking_status':'booked','booking_id':'new','booking_revision':2,'booking_slots':{}},
           'database':{'bookings':[first,second]}}
    assert not invariants(before,after)


def test_offline_blocks_http_even_loopback_and_external_sockets():
    transport=Transport('offline')
    with ExitStack() as stack:
        transport.install(stack)
        with httpx.Client() as client, pytest.raises(AssertionError): client.get('http://127.0.0.1:1')
        with socket.socket() as sock, pytest.raises(AssertionError): sock.connect(('8.8.8.8',443))


def test_budget_counts_each_attempt_and_cannot_be_swallowed():
    t=Transport('live',requests=2)
    request=httpx.Request('POST','https://example.test/query?apikey=SECRET',content=b'synthetic')
    def send(client,request): return httpx.Response(503,text='busy',request=request)
    assert t.send(send,None,request).status_code==503
    assert t.send(send,None,request).status_code==503
    with pytest.raises(BudgetExceeded): t.send(send,None,request)
    assert t.used==2 and 'SECRET' not in t.records[0]['key']


def test_replay_requires_exact_input_and_order(tmp_path):
    request=httpx.Request('POST','https://example.test/query',content=b'original')
    cassette=tmp_path/'cassette.json'
    cassette.write_text(json.dumps([{'key':Transport.key(request),'status':200,'body':'answer'}]),encoding='utf-8')
    t=Transport('replay',cassette=cassette)
    wrong=httpx.Request('POST','https://example.test/query',content=b'changed')
    with pytest.raises(CassetteMismatch): t.send(None,None,wrong)
    assert t.send(None,None,request).text=='answer'
    with pytest.raises(CassetteMismatch): t.send(None,None,request)


def test_real_runner_isolation_and_stale_commit(tmp_path,monkeypatch):
    from src.testing.robustness.engine import run_suite
    config=RunConfig(output=tmp_path/'reports',scratch=tmp_path/'scratch',run_id='real',addressbridge='off')
    case=next(c for c in roots() if c.id=='timing_01_fresh')
    result=run_suite([case],config)
    assert result['counts']=={'PASS':1}
    folder=Path(result['directory'])/'cases'/case.id
    with gzip.open(folder/'trace.json.gz','rt',encoding='utf-8') as stream: trace=json.load(stream)
    assert trace['trace'][-1]['after']['stale_unchanged']
    assert trace['trace'][-1]['after']['database']['count']==0
    assert (folder/'booking.sqlite3.gz').exists()


@pytest.mark.parametrize('storage',['disk','memory'])
def test_complete_trip_and_commit_failure_retry_use_real_sqlite(tmp_path,storage):
    from src.testing.robustness.engine import run_suite
    cases=[c for c in roots() if c.id in {'flow_10_fresh','fault_06_fresh'}]
    summary=run_suite(cases,RunConfig(output=tmp_path/'reports',scratch=tmp_path/'scratch',
                                   run_id='commit-'+storage,addressbridge='off',storage=storage))
    assert summary['counts']=={'PASS':2}
    import sqlite3
    for case in cases:
        archive=Path(summary['directory'])/'cases'/case.id/'booking.sqlite3.gz'
        database=tmp_path/(case.id+'.sqlite3')
        database.write_bytes(gzip.decompress(archive.read_bytes()))
        with sqlite3.connect(database) as connection:
            assert connection.execute('SELECT count(*) FROM bookings').fetchone()[0]==1


def test_actual_transcript_collector_deduplicates_and_drops_interim(tmp_path):
    from src.testing.robustness.engine import run_suite
    case=next(c for c in roots() if c.id=='asr_18_fresh')
    summary=run_suite([case],RunConfig(output=tmp_path/'reports',scratch=tmp_path/'scratch',run_id='segments',addressbridge='off'))
    assert summary['counts']=={'PASS':1}


def test_stale_delivery_ack_is_rejected():
    from src.testing.robustness.adapters import delivery_ack
    assert delivery_ack('current',True)
    assert not delivery_ack('current','stale')
    assert not delivery_ack('current',False)


def test_requested_bridge_on_cannot_pass_when_resources_force_actual_off(tmp_path,monkeypatch):
    from unittest.mock import Mock
    import src.services.addressbridge_runtime as bridge
    from src.testing.robustness.engine import run_suite
    monkeypatch.setattr(bridge,'validated_catalog',Mock(side_effect=ValueError('synthetic_checksum_failure')))
    case=next(c for c in roots() if c.id=='flow_01_fresh')
    summary=run_suite([case],RunConfig(output=tmp_path/'reports',scratch=tmp_path/'scratch',run_id='resources',addressbridge='on'))
    assert summary['counts']=={'BLOCKED':1}
    record=json.loads((Path(summary['directory'])/'results.jsonl').read_text(encoding='utf-8'))
    assert record['runtime']['addressbridge']=='off' and record['runtime']['addressbridge_requested']=='on'


def test_context_label_is_not_coverage_when_bot_misunderstood_the_prelude():
    from src.testing.robustness.oracle import verify_context
    case=next(c for c in roots() if c.id=='flow_01_cancel_pending')
    trace=[{'event':0,'after':{'state':{'booking_status':'collecting'}}}]
    reached,failure=verify_context(case,trace)
    assert reached is False and failure['code']=='context:not_reached:cancel_pending'
    trace[0]['after']['state']['booking_status']='cancel_pending'
    assert verify_context(case,trace)==(True,None)


def test_two_unclear_turns_must_change_strategy_but_repetition_controls_are_allowed():
    from copy import deepcopy
    from src.testing.robustness.oracle import no_progress_failures
    turn={'event':0,'input':{'kind':'say','information':'irrecoverable'},
          'before':{'state':{'booking_slots':{}}},
          'after':{'response':'Same question?', 'state':{'booking_slots':{},'current_focus':'pickup',
                   'last_bot_action':{'action_type':'ask_slot','target_slots':['pickup']}}}}
    second=deepcopy(turn);second['event']=1
    assert no_progress_failures([turn,second])
    second['after']['state']['awaiting_support_choice']=True
    assert not no_progress_failures([turn,second])

    second=deepcopy(turn);second['input']['information']='clear'
    assert not no_progress_failures([turn,second])


@pytest.mark.parametrize('terminal',['booked','canceled','operator_required'])
def test_terminal_session_rejects_more_input_without_changing_booking(tmp_path,terminal):
    from src.testing.robustness.engine import run_suite
    from src.testing.robustness.corpus import say,check,safe
    if terminal=='booked':
        setup=next(c for c in roots() if c.id=='flow_10_fresh').events
        count=1
    elif terminal=='canceled':
        setup=[say('Tôi muốn hủy chuyến.',safe()),Event(kind='answer',data={'cancel':True},checks=[check('state.booking_status','eq','canceled')])]
        count=0
    else:
        setup=[say('Cho tôi nói chuyện với tổng đài viên.',check('state.booking_status','eq','operator_required'))]
        count=0
    scenario=Scenario(id='terminal_'+terminal,family='terminal',context=terminal,title='Post-terminal API guard',events=setup+[
        Event(kind='terminal_probe',text='Cho tôi xe 7 chỗ.',checks=[check('terminal_rejected','eq',True),
            check('state.booking_slots','unchanged'),check('state.booking_revision','unchanged'),
            check('state.booking_status','unchanged'),check('database.count','eq',count)])])
    summary=run_suite([scenario],RunConfig(output=tmp_path/'reports',scratch=tmp_path/'scratch',run_id=terminal,addressbridge='on'))
    assert summary['counts']=={'PASS':1}


def test_report_escapes_untrusted_output_and_compare_preserves_failures(tmp_path):
    from src.testing.robustness.reporting import summarize,compare
    for name,code in [('before','one'),('after','two')]:
        directory=tmp_path/name; directory.mkdir()
        result={'id':'safe','family':'<script>','context':'x','status':'FAIL',
                'failures':[{'code':code}], 'elapsed_ms':1}
        (directory/'results.jsonl').write_text(json.dumps(result)+'\n',encoding='utf-8')
        summary=summarize(directory)
        assert summary['counts']=={'FAIL':1}
        assert '<script>' not in (directory/'index.html').read_text(encoding='utf-8')
    assert compare(tmp_path/'before',tmp_path/'after')['regressions']==[{'id':'safe','added':['two']}]


def test_resume_retains_completed_evidence_and_rejects_changed_input(tmp_path):
    from src.testing.robustness.engine import run_suite
    case=next(c for c in roots() if c.id=='flow_01_fresh')
    config=RunConfig(output=tmp_path/'reports',scratch=tmp_path/'scratch',run_id='resume',addressbridge='off')
    first=run_suite([case],config)
    trace=Path(first['directory'])/'cases'/case.id/'trace.json.gz'
    original=trace.read_bytes()
    second=run_suite([case],config.model_copy(update={'resume':True}))
    assert second['total']==1 and trace.read_bytes()==original
    changed=case.model_copy(deep=True); changed.events[-1].text+=' extra'
    with pytest.raises(ValueError,match='scenario changed'):
        run_suite([changed],config.model_copy(update={'resume':True}))


def test_resume_recovers_finished_trace_not_yet_journaled(tmp_path):
    from src.testing.robustness.engine import run_suite
    case=next(c for c in roots() if c.id=='flow_01_fresh')
    config=RunConfig(output=tmp_path/'reports',scratch=tmp_path/'scratch',run_id='recover',addressbridge='off')
    first=run_suite([case],config)
    (Path(first['directory'])/'results.jsonl').write_text('',encoding='utf-8')
    recovered=run_suite([case],config.model_copy(update={'resume':True}))
    assert recovered['counts']=={'PASS':1}


def test_environment_settings_and_cache_are_restored(tmp_path,monkeypatch):
    from src.config import settings
    from src.db.in_memory_cache import geo_cache
    from src.testing.robustness.engine import run_suite
    original=settings.ADDRESSBRIDGE_MODE
    connection=geo_cache.conn
    case=next(c for c in roots() if c.id=='flow_01_fresh')
    run_suite([case],RunConfig(output=tmp_path/'reports',scratch=tmp_path/'scratch',run_id='isolated',addressbridge='shadow'))
    assert settings.ADDRESSBRIDGE_MODE==original and geo_cache.conn is connection
    connection.execute('SELECT count(*) FROM places').fetchone()


def test_case_html_escapes_bot_and_input():
    from src.testing.robustness.reporting import case_html
    document={'scenario':{'id':'safe'},'result':{'status':'FAIL'},'trace':[
        {'event':0,'input':{'kind':'say','text':'<script>bad</script>'},
         'after':{'response':'<img src=x onerror=bad()>','state':{},'database':{}}}]}
    result=case_html(document)
    assert '<script>' not in result and '<img' not in result and '&lt;script&gt;' in result


def test_deployment_setting_update_preserves_other_values():
    from deploy.enable_addressbridge_snapshot import set_value
    original='PROVIDER=keep\nSYNTHETIC_SECRET=literal$example\nADDRESSBRIDGE_MODE=off\n'
    updated=set_value(original,'ADDRESSBRIDGE_MODE','on')
    assert updated=='PROVIDER=keep\nSYNTHETIC_SECRET=literal$example\nADDRESSBRIDGE_MODE=on\n'
    with pytest.raises(ValueError,match='Duplicate'):
        set_value('ADDRESSBRIDGE_MODE=off\nADDRESSBRIDGE_MODE=shadow\n','ADDRESSBRIDGE_MODE','on')


def test_invalid_image_is_rejected_before_host_access(tmp_path):
    from deploy.enable_addressbridge_snapshot import activate
    with pytest.raises(ValueError,match='tested local'):
        activate('unrelated:latest',tmp_path/'backup')
