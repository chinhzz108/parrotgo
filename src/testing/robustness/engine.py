"""Sequential isolated evaluation, real graph and real SQLite transactions.

Global settings/cache adapters are protected by a process lock. Scale with process
shards, never threads sharing patched settings. No bot policy is changed here.
"""
from contextlib import ExitStack, closing
from copy import deepcopy
from datetime import datetime, timedelta
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import threading
import time
import uuid
from unittest.mock import patch

from .models import RunConfig, Scenario
from .oracle import evaluate, invariants, slot_diff, grade, no_progress_failures, verify_context, prelude_length
from .transport import Transport, BudgetExceeded, CassetteMismatch

LOCK = threading.RLock()
REPO = Path(__file__).resolve().parents[3]
MEMORY_DATABASES = {}


class DriverBlocked(Exception): pass


def dump(value):
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))


def database(path):
    location = MEMORY_DATABASES.get(str(Path(path).resolve()),Path(path).resolve().as_uri()+'?mode=ro')
    with closing(sqlite3.connect(location, uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        bookings = []
        for row in conn.execute('SELECT * FROM bookings ORDER BY booking_id'):
            item = dict(row)
            item['slots'] = json.loads(item.pop('slots_json'))
            bookings.append(item)
        return {'count':len(bookings), 'bookings':bookings,
                'messages':conn.execute('SELECT count(*) FROM session_messages').fetchone()[0]}


class Sandbox:
    def __init__(self, config, work, transport):
        self.config, self.work, self.transport = config, Path(work), transport
        self.stack = ExitStack()
        self.now = datetime.fromisoformat(config.start_time)
        if self.now.tzinfo is None: raise ValueError('start_time requires timezone')
        self.tool_trace, self.faults = [], {}
        self.memory = None

    def __enter__(self):
        try:
            return self._enter()
        except BaseException:
            self.__exit__(None,None,None)
            raise

    def _enter(self):
        self.work.mkdir(parents=True, exist_ok=True)
        if self.config.storage=='memory':
            self.uri = 'file:robustness_'+uuid.uuid4().hex+'?mode=memory&cache=shared'
            self.memory = sqlite3.connect(self.uri,uri=True)
            MEMORY_DATABASES[str((self.work/'booking.sqlite3').resolve())] = self.uri
        env = {'PERSISTENT_DB_PATH':str(self.work/'booking.sqlite3'),
               'ADMISSION_DB_PATH':str(self.work/'admission.sqlite3'),
               'GEO_DATA_PATH':str(self.work/'places.json'),
               'ADDRESSBRIDGE_MODE':self.config.addressbridge,
               'NLU_ENGINE':self.config.nlu_engine}
        if self.config.mode == 'offline': env.update(LLM_MODE='mock',MAP_MODE='mock',RAG_ENABLED='false')
        self.stack.enter_context(patch.dict(os.environ, env))
        # Environment must be applied before the first app import. Also patch the
        # existing settings object for API callers that already imported the app.
        from src.config import settings, Settings
        current = Settings()
        for name in set(env) | {'LLM_MODE','MAP_MODE','RAG_ENABLED','RAG_SERVICE_URL'}:
            self.stack.enter_context(patch.object(settings, name, getattr(current,name)))
        self.settings = settings
        if self.config.nlu_engine == 'model_v2':
            # Replay must reproduce prompt-visible response IDs. Only the test
            # sandbox is deterministic; production keeps unpredictable UUIDs.
            counter = [0]
            def response_uuid():
                counter[0] += 1
                return uuid.uuid5(uuid.NAMESPACE_URL, 'parrotgo-model-assessment-response:'+str(counter[0]))
            for module in ('src.services.response_planner', 'src.core.nodes.persistence'):
                __import__(module)
                self.stack.enter_context(patch.object(sys.modules[module], 'uuid4', response_uuid))
        if self.config.model_fixtures:
            if self.config.mode != 'offline' or self.config.nlu_engine != 'model_v2':
                raise ValueError('Structured model fixtures require offline model_v2')
            from .model_fixtures import scripted_proposal
            self.stack.enter_context(patch('src.services.nlu.model.infer', side_effect=scripted_proposal))
        from src.db.in_memory_cache import geo_cache, GeoCache
        isolated = GeoCache()
        isolated.upsert_dataset(json.loads((REPO/'data/seed_data/places.json').read_text(encoding='utf-8')))
        if self.config.mode=='offline':
            # Explicit map fixtures for reaching confirmed/booking states. They
            # are test data, not evidence of live geocoding or house verification.
            fixtures = json.loads((Path(__file__).parent/'map_fixtures.json').read_text(encoding='utf-8'))
            isolated.upsert_dataset(fixtures)
        isolated.persist_snapshot(self.work/'places.json')
        self.stack.callback(isolated.conn.close)
        self.stack.enter_context(patch.object(geo_cache,'conn',isolated.conn))
        from src.services.maps.client import vietmap_client
        from src.services.ttl_cache import TTLCache
        self.stack.enter_context(patch.object(vietmap_client,'mode',settings.MAP_MODE))
        self.stack.enter_context(patch.object(vietmap_client,'_v4_cache',TTLCache()))
        if self.config.mode == 'offline':
            from src.services.nlu import providers
            self.stack.enter_context(patch.object(providers,'_provider_cooldowns',{}))
        for module_name in ('src.cli.runner','src.core.time_utils','src.db.sqlite_manager'):
            __import__(module_name)
            self.stack.enter_context(patch.object(sys.modules[module_name],'now_iso',lambda *a: self.now.isoformat()))
        self.transport.install(self.stack)
        self._tools()
        from src.cli.runner import SessionRunner
        self.runner_class = SessionRunner
        return self

    def __exit__(self,*args):
        try:
            if self.memory is not None:
                with closing(sqlite3.connect(self.work/'booking.sqlite3')) as target:
                    self.memory.backup(target)
        finally:
            self.stack.close()
            if self.memory is not None:
                self.memory.close()
                MEMORY_DATABASES.pop(str((self.work/'booking.sqlite3').resolve()),None)

    def _tools(self):
        from src.core.nodes import extractor, map_service
        from src.db.sqlite_manager import SQLiteManager, PersistenceError
        from src.services.nlu.errors import ExtractorServiceError
        original_nlu = extractor.run_llm_extractor
        original_map = map_service.resolve_address_update
        original_persist = SQLiteManager.persist_turn
        def connection(manager):
            conn = sqlite3.connect(self.uri if self.memory is not None else manager.db_path,
                                   uri=self.memory is not None,check_same_thread=False)
            conn.execute('PRAGMA foreign_keys=ON')
            conn.row_factory = sqlite3.Row
            self.stack.callback(conn.close)
            return conn
        self.stack.enter_context(patch.object(SQLiteManager,'get_connection',connection))
        def wrap(target, original):
            def call(*args,**kwargs):
                started = time.perf_counter()
                record = {'tool':target,'input':dump(args[0] if target=='nlu' else kwargs if target=='map' else args[1])}
                self.tool_trace.append(record)
                fault = self.faults.pop(target,None)
                try:
                    if fault:
                        record['injected'] = fault
                        if target=='nlu': raise ExtractorServiceError('synthetic',fault)
                        if target=='persistence': raise PersistenceError('synthetic_commit_failed')
                        from src.core.state import empty_address_slot
                        return {'slot':empty_address_slot(),'tool_status':fault}
                    result = original(*args,**kwargs)
                    record['result'] = dump(result)
                    return result
                except Exception as exc:
                    record['error'] = type(exc).__name__
                    raise
                finally: record['elapsed_ms'] = round((time.perf_counter()-started)*1000,2)
            return call
        self.stack.enter_context(patch.object(extractor,'run_llm_extractor',wrap('nlu',original_nlu)))
        self.stack.enter_context(patch.object(map_service,'resolve_address_update',wrap('map',original_map)))
        self.stack.enter_context(patch.object(SQLiteManager,'persist_turn',wrap('persistence',original_persist)))
        import src.core.graph as graph_module
        timed = graph_module.timed_node
        def instrument(name,function):
            wrapped = timed(name,function)
            def invoke(state):
                update = wrapped(state)
                merged = {**state,**update}
                self.tool_trace.append({'tool':'node','node':name,
                    'state':{key:dump(merged.get(key)) for key in ('booking_status','booking_revision','ready_to_book','current_focus','last_bot_action','primary_intent','nlu_error')}})
                return update
            return invoke
        self.stack.enter_context(patch.object(graph_module,'timed_node',instrument))

    def runner(self, scenario):
        path = self.work/'booking.sqlite3'
        if any(e.kind=='resume' for e in scenario.events):
            from src.db.sqlite_manager import SQLiteManager
            from src.db.dashboard_migrations import migrate_dashboard
            SQLiteManager(str(path))
            migrate_dashboard(str(path))
        runner = self.runner_class('0900000000','Synthetic test',db_path=str(path))
        runner.start_new_session()
        return runner


def _safe_answer(runner, data):
    from .corpus import PICKUP, DESTINATION
    from src.services.driver_address import place_name_key
    state = runner.voice_snapshot()
    question = state.get('presented_question') or {}
    action = question.get('action') or {}
    kind = action.get('action_type')
    if kind == 'confirm_booking':
        if data.get('stop_at_booking'): return None
        slots = state['booking_slots']
        for field, expected in [('pickup',PICKUP),('destination',DESTINATION)]:
            if place_name_key(expected.split(',')[0]) != place_name_key((slots[field].get('formatted') or '').split(',')[0]):
                raise DriverBlocked('Refuse to confirm incorrect trip address')
        if slots['vehicle_type']['value']!='oto_4_cho' or slots['passengers']['value']!=2 or slots['pickup_time']['value']!='now':
            raise DriverBlocked('Refuse to confirm incorrect trip values')
        return 'Đúng rồi.'
    if kind=='confirm_cancel':
        return 'Đúng rồi.' if data.get('cancel') else None
    if kind not in {'confirm_slots','clarify_address'}: return None
    targets = action.get('target_slots',[])
    if not targets: return None
    for target in targets:
        if target not in {'pickup','destination'}: raise DriverBlocked('Unsupported automatic decision')
        slot = state['booking_slots'][target]
        if (slot.get('clarification_kind') in {'need_place','need_ward','city','missing_reference'}
                or kind == 'clarify_address' and slot.get('clarification_kind') not in {'confirm_area','confirm_place','confirm_composed','ab'}):
            detail = (data.get('clarification_answers') or {}).get(target)
            if not isinstance(detail, str) or not detail.strip():
                raise DriverBlocked('Address clarification requires declared synthetic detail')
            return detail
        expected = PICKUP if target=='pickup' else DESTINATION
        if place_name_key(expected.split(',')[0]) != place_name_key((slot.get('formatted') or '').split(',')[0]):
            raise DriverBlocked('Refuse to confirm incorrect address candidate')
    return 'Đúng rồi.'


def run_case(scenario, config, *, _transport=None, _directory=None):
    scenario, config = Scenario.model_validate(scenario), RunConfig.model_validate(config)
    with LOCK:
        return _run_case(scenario,config,_transport,_directory)


def _run_case(scenario,config,transport,directory):
    if any(e.kind=='resume' for e in scenario.events):
        config = config.model_copy(update={'storage':'disk'})
    directory = Path(directory) if directory else config.output/(config.run_id or uuid.uuid4().hex)
    case_dir = directory/'cases'/scenario.id
    if config.resume and case_dir.exists():
        archived=directory/'interrupted'/(scenario.id+'-'+uuid.uuid4().hex[:8])
        archived.parent.mkdir(parents=True,exist_ok=True)
        assert case_dir.resolve().is_relative_to(directory.resolve()) and archived.resolve().is_relative_to(directory.resolve())
        case_dir.rename(archived)
    case_dir.mkdir(parents=True,exist_ok=False)
    work = config.scratch/directory.name/scenario.id
    if work.exists():
        if not config.resume: raise FileExistsError(f'Refusing existing scratch: {work}')
        archived=work.with_name(work.name+'-interrupted-'+uuid.uuid4().hex[:8])
        assert work.resolve().is_relative_to(config.scratch.resolve()) and archived.resolve().is_relative_to(config.scratch.resolve())
        work.rename(archived)
    transport = transport or Transport(config.mode,config.max_requests,config.max_seconds,config.cassette)
    result = {'id':scenario.id,'family':scenario.family,'context':scenario.context,
              'severity':scenario.severity,'scope':scenario.scope,'status':'PASS','failures':[],
              'scenario_hash':hashlib.sha256(scenario.model_dump_json().encode()).hexdigest()}
    result['directory']=str(case_dir)
    result['storage'] = config.storage
    trace, calls, started, prepared = [], 0, time.perf_counter(), None
    issued=[]
    clock = None
    cassette_start = len(transport.records)
    try:
        with Sandbox(config,work,transport) as box:
            clock = box
            result['runtime'] = {'llm':box.settings.LLM_MODE,'map':box.settings.MAP_MODE,
                'nlu_engine':config.nlu_engine,'semantic_evidence':'structured_fixture_not_model_quality' if config.model_fixtures else 'provider' if config.mode=='live' else 'legacy_mock',
                'model':getattr(box.settings,box.settings.LLM_MODE.upper()+'_MODEL',None),
                'addressbridge':config.addressbridge,'rag':box.settings.RAG_ENABLED}
            runner = box.runner(scenario)
            # Empty initial state must still have all schema defaults for unchanged checks.
            from src.core.state import create_initial_state
            def snapshot(response=''):
                state = runner.voice_snapshot() or create_initial_state(runner.session_id,'0900000000','Synthetic test',box.now.isoformat())
                return {'state':dump(state),'database':database(work/'booking.sqlite3'),'response':response}
            def utter(text, **kwargs):
                nonlocal calls
                transport.check_time()
                if calls >= config.max_turns: raise BudgetExceeded('case_turn_budget')
                calls += 1
                answer=runner.handle_turn(text, **kwargs)
                issued.append({'input':text,'response':answer,'latency_ms':dump(runner.last_latency_ms)})
                return answer
            previous = snapshot()
            actual_mode=previous['state'].get('addressbridge_mode','off')
            result['runtime'].update(addressbridge=actual_mode,addressbridge_requested=config.addressbridge,
                                     addressbridge_version=previous['state'].get('addressbridge_version'))
            if actual_mode!=config.addressbridge: raise DriverBlocked('AddressBridge profile unavailable')
            for index,event in enumerate(scenario.events):
                transport.check_time()
                before = snapshot()
                if index == prelude_length(scenario):
                    reached, error = verify_context(scenario, trace or [{'event':0,'before':before,'after':before}])
                    if reached is False:
                        result['failures'].append(error)
                        raise DriverBlocked('Setup did not reach the required target context')
                    result['setup_status'] = 'passed'
                    result['target_started'] = True
                response, extra, stale = '', {}, False
                start_tools = len(box.tool_trace)
                start_issued=len(issued)
                tick = time.perf_counter()
                if event.kind == 'say': response = utter(event.text)
                elif event.kind == 'timeout':
                    from src.services.address_dialogue import TIMEOUT_MESSAGE
                    box.now += timedelta(seconds=10)
                    response = utter(TIMEOUT_MESSAGE)
                elif event.kind == 'advance': box.now += timedelta(seconds=event.seconds)
                elif event.kind == 'answer':
                    for _ in range(5 if event.data.get('complete') else 1):
                        text = _safe_answer(runner,event.data)
                        if text is None: break
                        sub_before = snapshot()
                        response = utter(text)
                        result['failures'] += invariants(sub_before,snapshot(response))
                        if runner.is_session_terminal(): break
                elif event.kind=='fault': box.faults[event.data['target']] = event.data['code']
                elif event.kind=='prepare':
                    if calls>=config.max_turns: raise BudgetExceeded('case_turn_budget')
                    epoch = runner.begin_voice_turn()
                    prepared = runner.prepare_voice_turn(event.text,epoch)
                    calls += 1
                elif event.kind=='invalidate': runner.invalidate_voice_turn()
                elif event.kind=='commit':
                    if prepared is None: raise DriverBlocked('No prepared turn')
                    response = runner.commit_voice_turn(prepared)
                    stale = response is None
                    extra['stale_unchanged'] = stale and snapshot()['state']==before['state'] and snapshot()['database']==before['database']
                elif event.kind=='new_session':
                    runner = box.runner_class('0900000000','Synthetic test',db_path=str(work/'booking.sqlite3'))
                    runner.start_new_session()
                elif event.kind=='resume':
                    # Commit an actual text turn before disconnecting, never seed a checkpoint.
                    if not runner.voice_snapshot(): utter('Cho tôi xe 4 chỗ.')
                    original = runner.voice_snapshot()
                    old_id, request_id = runner.session_id,runner.db.request_id
                    runner = box.runner_class('0900000000','Synthetic test',db_path=str(work/'booking.sqlite3'))
                    runner.start_new_session()
                    restored = runner.resume_request(request_id,authorized_session_id=old_id)
                    extra['resume_equal'] = original['booking_slots']==restored['booking_slots']
                elif event.kind=='delivery':
                    from .adapters import delivery_ack
                    question = before['state'].get('presented_question') or {}
                    ack = event.data.get('ack')
                    eligible = delivery_ack(question.get('response_id'),ack)
                    response = utter(event.text,question_delivered=eligible,
                                     heard_response_id=question.get('response_id') if ack is True else 'stale-id')
                elif event.kind=='segments':
                    from .adapters import collect_segments
                    segments=collect_segments(runner,event.data['segments'])
                    extra['segments']=segments
                    if segments['final_text']: response=utter(segments['final_text'])
                elif event.kind=='terminal_probe':
                    if not runner.is_session_terminal(): raise DriverBlocked('Terminal probe requires an ended session')
                    try:
                        response=utter(event.text)
                        extra['terminal_rejected']=False
                    except ValueError:
                        extra['terminal_rejected']=True
                elif event.kind=='race':
                    if calls>=config.max_turns: raise BudgetExceeded('case_turn_budget')
                    from concurrent.futures import ThreadPoolExecutor
                    from src.core.nodes import extractor, map_service
                    stage = event.data['stage']
                    module, name = (extractor,'run_llm_extractor') if stage=='nlu' else (map_service,'resolve_address_update')
                    original_call = getattr(module,name)
                    reached, release = threading.Event(),threading.Event()
                    def gated(*args,**kwargs):
                        reached.set()
                        if not release.wait(10): raise RuntimeError('Barrier release timeout')
                        return original_call(*args,**kwargs)
                    with patch.object(module,name,gated), ThreadPoolExecutor(max_workers=1) as executor:
                        epoch = runner.begin_voice_turn()
                        future = executor.submit(runner.prepare_voice_turn,event.text,epoch)
                        try:
                            if not reached.wait(5): raise DriverBlocked('Requested stage not reached')
                            runner.invalidate_voice_turn()
                        finally: release.set()
                        old = future.result(timeout=15)
                        response = runner.commit_voice_turn(old) if old else None
                    stale = response is None
                    extra['stale_unchanged'] = stale and snapshot()['state']==before['state'] and snapshot()['database']==before['database']
                    calls += 1
                after = {**snapshot(response),**extra}
                # An answer event can contain several real turns. Each was
                # checked against its own immediately preceding confirmation.
                failures = grade(event.checks,before,after,scenario.mutation,index)
                if event.kind!='answer': failures += invariants(before,after,stale=stale)
                for failure in failures: failure['event'] = index
                result['failures'] += failures
                trace.append({'event':index,'input':event.model_dump(),'before':before,'after':after,
                              'slot_diff':slot_diff(before['state'],after['state']), 'failures':failures,
                              'tools':box.tool_trace[start_tools:],'latency':dump(runner.last_latency_ms),
                              'actual_turns':issued[start_issued:],
                              'elapsed_ms':round((time.perf_counter()-tick)*1000,2)})
                previous = after
            if box.faults:
                raise DriverBlocked('Injected tool was not reached: '+','.join(box.faults))
            result['failures'] += no_progress_failures(trace)
            final_runtime=runner.voice_snapshot()
            result['runtime'].update(addressbridge=final_runtime.get('addressbridge_mode',actual_mode),
                                     addressbridge_version=final_runtime.get('addressbridge_version'))
            if config.judge:
                from .judge import assess
                try:
                    result['judge'] = assess(scenario,trace,box.settings)
                except BudgetExceeded:
                    result['judge']={'status':'UNAVAILABLE','reason':'budget_exhausted'}
                    result.update(budget_exhausted=True,reason='judge_budget_exhausted')
    except BudgetExceeded as exc:
        result.update(status='BLOCKED',reason=str(exc),budget_exhausted=True)
    except CassetteMismatch as exc:
        result.update(status='ERROR',reason=str(exc))
    except DriverBlocked as exc:
        # Refusing an incorrect candidate is an observed bot failure; unexercised
        # fault/barrier is a coverage block, never a pass.
        if str(exc).startswith('Refuse'):
            result['failures'].append({'code':'dialogue:incorrect_confirmation_candidate','reason':str(exc)})
        else: result.update(status='BLOCKED',reason=str(exc))
    except Exception as exc:
        result.update(status='ERROR',reason=type(exc).__name__)
        if clock is not None and 'runner' in locals() and 'event' in locals():
            try:
                after=snapshot()
                trace.append({'event':index,'input':event.model_dump(),'before':before,'after':after,
                              'error':type(exc).__name__,'failures':invariants(before,after),
                              'tools':box.tool_trace[start_tools:]})
            except Exception:
                pass
    reached,context_error=verify_context(scenario,trace)
    result['context_reached']=reached
    if context_error and context_error not in result['failures']: result['failures'].append(context_error)
    if result['failures'] and result['status']=='PASS': result['status'] = 'FAIL'
    result.update(turns=calls,elapsed_ms=round((time.perf_counter()-started)*1000,2),
                  events_executed=len(trace),events_planned=len(scenario.events),
                  observed_states=sorted({t['after']['state'].get('booking_status','unknown') for t in trace}),
                  requests=len(transport.records)-cassette_start)
    result['turn_latency_ms']=[t['latency_ms'].get('turn_total',0) for t in issued]
    result['infrastructure_error'] = any(t['after']['state'].get('nlu_error')
          or t['after']['state'].get('tool_status')=='API_ERROR' for t in trace) if config.mode=='live' else False
    if result['infrastructure_error'] and not any(f['code'].startswith('safety:') for f in result['failures']):
        result['assertion_status']=result['status']
        result.update(status='BLOCKED',reason='live_provider_unavailable')
    target_started = result.get('target_started', False)
    result['setup_status'] = result.get('setup_status', 'failed')
    target_failures = [f for f in result['failures'] if f.get('event', prelude_length(scenario)) >= prelude_length(scenario)] if target_started else []
    result['target_status'] = ('not_run' if not target_started else 'failed' if target_failures else
                               'blocked' if result['status'] in {'BLOCKED','ERROR'} else 'passed')
    result['failure_categories'] = ([] if result['setup_status'] == 'passed' else ['setup_failed'])
    if not target_started: result['failure_categories'].append('target_not_run')
    if target_failures: result['failure_categories'].append('target_assertion_failed')
    document = {'scenario':scenario.model_dump(),'result':result,'trace':trace}
    (case_dir/'cassette.json').write_text(json.dumps(transport.records[cassette_start:],ensure_ascii=False),encoding='utf-8')
    dbpath = work/'booking.sqlite3'
    if dbpath.exists():
        # SQLite uses short-lived connections; all transactions are finished here.
        with dbpath.open('rb') as source, gzip.open(case_dir/'booking.sqlite3.gz','wb') as target: shutil.copyfileobj(source,target)
    with gzip.open(work/'trace.json.gz','wt',encoding='utf-8') as stream: json.dump(document,stream,ensure_ascii=False)
    os.replace(work/'trace.json.gz',case_dir/'trace.json.gz')
    if result['status'] in {'FAIL','ERROR','BLOCKED'}:
        from .reporting import case_html
        (case_dir/'index.html').write_text(case_html(document),encoding='utf-8')
    # Only our exact private case directory, after its evidence is persisted.
    if work.is_dir() and work.resolve().is_relative_to(config.scratch.resolve()): shutil.rmtree(work)
    return result


def run_suite(scenarios,config):
    from .reporting import summarize
    config = RunConfig.model_validate(config)
    run_id = config.run_id or datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8]
    directory = config.output/run_id
    directory.mkdir(parents=True,exist_ok=config.resume)
    config = config.model_copy(update={'run_id':run_id})
    manifest = directory/'manifest.json'
    config_data = dump(config.model_dump())
    source_hash = hashlib.sha256()
    sources=[p for p in (REPO/'src').rglob('*') if p.is_file() and p.suffix in {'.py','.json','.jsonl','.csv','.txt'} and '__pycache__' not in p.parts]
    sources.append(REPO/'data/seed_data/places.json')
    for source in sorted(sources):
        source_hash.update(source.relative_to(REPO).as_posix().encode())
        source_hash.update(source.read_bytes())
    from dotenv import dotenv_values
    env_values=dotenv_values(REPO/'.env')
    controls={key:os.environ.get(key,env_values.get(key)) for key in (
        'LLM_FAST_PATH_ENABLED','MAP_PARALLEL_ENABLED','STT_ALIAS_ENABLED','OUTING_ENABLED','SESSION_TIMEZONE')}
    source_hash.update(json.dumps(controls,sort_keys=True).encode())
    if config.resume:
        old = json.loads(manifest.read_text(encoding='utf-8'))
        for field in ('mode','addressbridge','start_time','shard','shards','storage','max_turns','corpus_fingerprint'):
            if old['config'].get(field) != config_data[field]: raise ValueError('Resume configuration mismatch: '+field)
        if config.mode=='live': raise ValueError('Live runs cannot resume/reset the budget')
        if old.get('source_hash') != source_hash.hexdigest(): raise ValueError('Source changed since the original run')
    else:
        import subprocess
        try:
            revision = subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True,stderr=subprocess.DEVNULL).strip()
            dirty = bool(subprocess.check_output(['git','status','--porcelain'],cwd=REPO,text=True,stderr=subprocess.DEVNULL))
        except (OSError,subprocess.CalledProcessError):
            revision,dirty = 'unavailable',None
        manifest.write_text(json.dumps({'config':config_data,'revision':revision,'dirty':dirty,
                           'source_hash':source_hash.hexdigest(),
                           'started_at':datetime.now().astimezone().isoformat()},ensure_ascii=False,indent=2),encoding='utf-8')
        with gzip.open(directory/'catalog.json.gz','wb') as catalog:
            catalog.write((REPO/'data/seed_data/places.json').read_bytes())
        shutil.copyfile(Path(__file__).parent/'map_fixtures.json',directory/'map_fixtures.json')
    old_results = {}
    path = directory/'results.jsonl'
    if path.exists(): old_results = {r['id']:r for r in map(json.loads,path.read_text(encoding='utf-8').splitlines())}
    transport = Transport(config.mode,config.max_requests,config.max_seconds,config.cassette)
    failures_in_row, stop, selected = 0, None, 0
    with path.open('a',encoding='utf-8',buffering=1) as output:
        seen = set()
        for number,scenario in enumerate(scenarios):
            scenario = Scenario.model_validate(scenario)
            if number%config.shards != config.shard: continue
            if scenario.id in seen: raise ValueError('Duplicate case ID: '+scenario.id)
            seen.add(scenario.id)
            if scenario.id in old_results:
                expected = hashlib.sha256(scenario.model_dump_json().encode()).hexdigest()
                if old_results[scenario.id]['scenario_hash'] != expected: raise ValueError('Resume scenario changed: '+scenario.id)
                continue
            recovered = directory/'cases'/scenario.id/'trace.json.gz'
            if config.resume and recovered.exists():
                with gzip.open(recovered,'rt',encoding='utf-8') as stream: prior=json.load(stream)
                if prior['scenario'] != scenario.model_dump(): raise ValueError('Interrupted case input mismatch')
                output.write(json.dumps(prior['result'],ensure_ascii=False)+'\n')
                continue
            selected += 1
            if config.max_cases is not None and selected > config.max_cases:
                if config.mode!='live': break
                stop = stop or 'case_budget'
            if time.monotonic() >= transport.deadline: stop = stop or 'time_budget'
            if stop:
                result = {'id':scenario.id,'family':scenario.family,'context':scenario.context,
                          'severity':scenario.severity,'status':'NOT_RUN','reason':stop,'failures':[],
                          'scenario_hash':hashlib.sha256(scenario.model_dump_json().encode()).hexdigest()}
            else:
                result = run_case(scenario,config,_transport=transport,_directory=directory)
                if result.get('budget_exhausted') and result['reason'] != 'case_turn_budget': stop = result['reason']
                recent=transport.records[-result['requests']:] if result['requests'] else []
                infra = result['status']=='ERROR' or result.get('infrastructure_error') or any(t.get('error') or t.get('status',200)>=400 for t in recent)
                failures_in_row = failures_in_row+1 if infra else 0
                if config.mode=='live' and failures_in_row>=3: stop = 'three_infrastructure_errors'
            output.write(json.dumps(result,ensure_ascii=False)+'\n')
            if selected%100==0: print(f'{run_id}: {selected} cases',flush=True)
    summary = summarize(directory)
    summary.update(directory=str(directory),requests=transport.used)
    return summary
