"""Dashboard integration tests with SQLite, fake transport, no live providers."""
import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from src.config import settings
from src.db.dashboard_migrations import migrate_dashboard
from src.db.dashboard_store import DashboardStore, DashboardConflict
from src.db.sqlite_manager import SQLiteManager
from src.services.dashboard_transport import DemoTransport, lifecycle
from src.services.dashboard_voice import DashboardVoice
from src.web.application import create_app
from src.web.runtime import WebRuntime


async def eventually(predicate, timeout=1.0, interval=0.005):
    deadline = asyncio.get_running_loop().time() + timeout
    while not predicate():
        if asyncio.get_running_loop().time() >= deadline:
            raise AssertionError("condition was not reached before timeout")
        await asyncio.sleep(interval)


@pytest.fixture
def dashboard(tmp_path, monkeypatch):
    for name,value in {'DASHBOARD_MODE':'live','DASHBOARD_ALLOWED_EMAILS':'operator@example.test','DASHBOARD_ORIGIN':'http://testserver',
                       'CUSTOMER_ORIGIN':'http://testserver','APP_ENV':'local'}.items():
        monkeypatch.setattr(settings,name,value)
    path=tmp_path/'booking.sqlite3'
    manager=SQLiteManager(str(path))
    manager.start_session('session','0900000000','Test',None,'Asia/Ho_Chi_Minh','2026-10-13T00:00:00+07:00')
    migrate_dashboard(str(path))
    now=[1000.]
    store=DashboardStore(path,clock=lambda:now[0])
    runtime=WebRuntime(dashboard_store=store,dashboard_transport=DemoTransport(),admission_store=Mock())
    secret,csrf=runtime.dashboard_auth.create_session('operator@example.test')
    created=store.create_call('session','room',{'phone':'0900000000','name':'Test','slots':{}})
    client=TestClient(create_app(runtime))
    client.cookies.set('parrotgo_operator',secret)
    client.cookies.set('parrotgo_customer',created['access_token'])
    headers={'Origin':'http://testserver','X-CSRF-Token':csrf,'Idempotency-Key':'first'}
    yield client,store,now,created,runtime,headers
    client.close()


def post(d,action,body=None,key='first'):
    client,_,_,created,_,headers=d
    return client.post('/api/dashboard/calls/'+created['call_id']+'/'+action,json={'device':'device',**(body or {})},headers={**headers,'Idempotency-Key':key})


def owned(d):
    _,store,_,created,_,_=d
    store.request_handoff(created['call_id'],'help')
    token=store.claim(created['call_id'],'operator@example.test','device')
    store.acknowledge_claim(created['call_id'],'operator@example.test','device',token)
    return token


def test_auth_allowlist_csrf_origin_expiry(dashboard):
    client,store,now,created,runtime,headers=dashboard
    with pytest.raises(HTTPException):runtime.dashboard_auth.create_session('intruder@example.test')
    path='/api/dashboard/presence'
    assert client.post(path,json={},headers={'Origin':'http://testserver'}).status_code==403
    assert client.post(path,json={},headers={**headers,'Origin':'https://evil.test'}).status_code==403
    assert client.post(path,json={},headers=headers).status_code==200
    now[0]+=43201
    assert client.get('/api/auth/session').status_code==401


def test_claim_idempotency_atomic_and_token_blocked_before_ack(dashboard):
    _,store,_,created,_,_=dashboard
    store.request_handoff(created['call_id'],'help')
    first=post(dashboard,'claim')
    assert first.status_code==200
    assert post(dashboard,'claim').json()==first.json()
    assert len(store.pending_commands(created['call_id']))==1
    assert post(dashboard,'claim',{'device':'other'}).status_code==409
    assert post(dashboard,'token').status_code==409


def test_parallel_claim_api_one_winner(dashboard):
    _,store,_,created,_,_=dashboard
    store.request_handoff(created['call_id'],'help')
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses=list(pool.map(lambda n:post(dashboard,'claim',{'device':str(n)},key=str(n)),range(2)))
    assert sorted(r.status_code for r in responses)==[200,409]


def test_customer_cannot_access_other_call_and_origin(dashboard):
    client,store,_,created,_,_=dashboard
    other=store.create_call(None,'other')
    assert client.get('/api/customer/status').json()['call_id']==created['call_id']
    assert client.post('/api/customer/restore',json={'access_token':other['access_token']},headers={'Origin':'https://evil.test','X-Customer-Request':'1'}).status_code==403
    client.cookies.clear()
    assert client.get('/api/customer/status').status_code==404
    assert client.get('/api/dashboard/calls/'+other['call_id']).status_code==401


def test_callback_online_deadlines_new_room_and_admission_failure(dashboard):
    client,store,now,created,runtime,headers=dashboard
    call=created['call_id'];store.request_handoff(call,'help');now[0]+=121;store.expire()
    assert post(dashboard,'invite').status_code==409
    store.heartbeat('customer:'+call,'online')
    invite=post(dashboard,'invite',key='invite1').json()['invite_id']
    assert post(dashboard,'invite',key='invite2').status_code==409
    runtime.admission.reserve.side_effect=RuntimeError('capacity')
    with pytest.raises(RuntimeError):
        client.post('/api/customer/answer',json={'invite_id':invite,'accept':True},headers={'Origin':'http://testserver','X-Customer-Request':'1','Idempotency-Key':'answer'})
    assert store.pending_invite(call)['invite_id']==invite
    runtime.admission.reserve.side_effect=None
    # Avoid signing real LiveKit tokens; transport SDK is tested separately.
    from src.web.routes import dashboard as route
    original=route.livekit_token
    route.livekit_token=lambda *args:{'token':'test','url':'ws://test'}
    try:
        response=client.post('/api/customer/answer',json={'invite_id':invite,'accept':True},headers={'Origin':'http://testserver','X-Customer-Request':'1','Idempotency-Key':'answer'})
    finally:
        route.livekit_token=original
    assert response.status_code==200
    detail=store.detail(call)
    assert len(detail['rooms'])==2 and detail['rooms'][1]['kind']=='callback'
    now[0]+=31;store.expire()
    assert store.detail(call)['request']['status']=='callback'


def test_invite_decline_expiration_and_restart(dashboard):
    _,store,now,created,_,_=dashboard
    call=created['call_id'];store.request_handoff(call,'help');now[0]+=121;store.expire();store.heartbeat('customer:'+call)
    invite=store.invite_callback(call,'operator@example.test','device')
    restarted=DashboardStore(store.db_path,clock=lambda:now[0])
    assert restarted.pending_invite(call)['invite_id']==invite
    now[0]+=31;store.expire()
    with pytest.raises(DashboardConflict):store.answer_invite(call,invite,True,'new')
    assert store.detail(call)['request']['status']=='callback'


def test_manual_booking_transaction_and_idempotency(dashboard,monkeypatch):
    client,store,_,created,runtime,_=dashboard
    token=owned(dashboard)
    slots={'pickup':{},'destination':{},'vehicle_type':{'value':'oto_4_cho'},'pickup_time':{'value':'now'}}
    monkeypatch.setattr(runtime.dashboard_booking,'validate',lambda p:('0900000000','Test',slots,'2026-10-13T00:00:00+07:00'))
    body={'claim_token':token,'payload':{},'revision':0}
    result=post(dashboard,'confirm',body)
    assert result.status_code==200
    assert post(dashboard,'confirm',body).json()==result.json()
    validator = runtime.dashboard_booking.validate
    monkeypatch.setattr(runtime.dashboard_booking,'validate',Mock(side_effect=RuntimeError('provider unavailable')))
    assert post(dashboard,'confirm',body).json()==result.json()
    monkeypatch.setattr(runtime.dashboard_booking,'validate',validator)
    assert post(dashboard,'modify',{**body,'reason':''},key='modify').status_code==422
    assert post(dashboard,'cancel',{**body,'reason':'Customer changed plans'},key='cancel').status_code==200
    with store._connection() as conn:
        assert conn.execute('SELECT COUNT(*) FROM dashboard_booking_audit').fetchone()[0]==2
    assert post(dashboard,'finish',{'claim_token':token,'outcome':'booked'},key='finish').status_code==409


def test_booking_rollback_retains_retry(dashboard,monkeypatch):
    _,store,_,created,runtime,_=dashboard
    token=owned(dashboard)
    slots={'vehicle_type':{'value':'oto_4_cho'},'pickup_time':{'value':'now'}}
    monkeypatch.setattr(runtime.dashboard_booking,'validate',lambda p:('0900000000','Test',slots,'2026-10-13T00:00:00+07:00'))
    original=store._event
    monkeypatch.setattr(store,'_event',Mock(side_effect=RuntimeError('commit failure')))
    with pytest.raises(RuntimeError):post(dashboard,'confirm',{'claim_token':token,'payload':{},'revision':0})
    assert store.booking(created['call_id']) is None
    monkeypatch.setattr(store,'_event',original)
    assert post(dashboard,'confirm',{'claim_token':token,'payload':{},'revision':0}).status_code==200


def test_real_address_validation_rejects_client_coordinates(dashboard):
    _,_,_,_,runtime,_=dashboard
    with pytest.raises(ValueError):
        runtime.dashboard_booking.validate({'phone':'0900000000','name':'Test','slots':{'pickup':{'raw':'Unknown address','status':'confirmed','coords':{'lat':21,'lng':105}},'destination':{'raw':'Unknown','status':'confirmed'}}})


def test_csv_filter_and_no_transcript(dashboard):
    client,store,_,created,_,_=dashboard
    store.end_customer(created['call_id'])
    store.append_transcript(created['call_id'],'room','item','customer','track','PRIVATE TRANSCRIPT',is_final=True,occurred_at=1000)
    response=client.get('/api/dashboard/export.csv?tab=history&query=0900000000')
    assert response.status_code==200
    assert created['call_id'] in response.text and 'PRIVATE TRANSCRIPT' not in response.text
    assert created['call_id'] not in client.get('/api/dashboard/export.csv?tab=history&query=missing').text


def test_tokens_restricted_and_device_fenced(dashboard,monkeypatch):
    import jwt
    monkeypatch.setenv('LIVEKIT_API_KEY','test-key');monkeypatch.setenv('LIVEKIT_API_SECRET','test-secret-at-least-32-characters')
    token=owned(dashboard)
    response=post(dashboard,'token')
    claims=jwt.decode(response.json()['token'],options={'verify_signature':False})
    assert claims['video']['room']=='room'
    assert claims['video']['canPublish'] is False and claims['video']['canSubscribe'] is False
    assert post(dashboard,'token',{'device':'other'}).status_code==409
    moved=post(dashboard,'transfer',{'device':'other','confirmed':True},key='transfer')
    assert moved.status_code==200
    assert post(dashboard,'draft',{'claim_token':token,'payload':{},'revision':0},key='old-draft').status_code==409


def test_oauth_state_cookie_and_nonce_verified(dashboard,monkeypatch):
    client,store,_,_,runtime,_=dashboard
    monkeypatch.setattr(settings,'GOOGLE_CLIENT_ID','client');monkeypatch.setattr(settings,'GOOGLE_CLIENT_SECRET','secret')
    response=client.get('/api/auth/login',follow_redirects=False)
    assert response.status_code==303 and 'code_challenge=' in response.headers['location']
    assert client.get('/api/auth/callback?state=wrong&code=code').status_code==403
    assert 'httponly' in response.headers['set-cookie'].lower()


def test_sse_replay_filters_customer(dashboard):
    from src.web.routes.dashboard import event_stream
    _,store,_,created,runtime,_=dashboard
    other=store.create_call(None,'other')
    async def run():
        request=Mock(headers={'last-event-id':'0'}, cookies={'parrotgo_customer':created['access_token']})
        request.is_disconnected=AsyncMock(return_value=False)
        stream=event_stream(request,runtime,created['call_id'])
        first=await anext(stream)
        assert created['call_id'] in first and other['call_id'] not in first
        assert 'access_token' not in first and 'claim_token' not in first
        await stream.aclose()
    asyncio.run(run())


def test_operator_sse_checkpoint_does_not_replay_old_history(dashboard):
    from src.web.routes.dashboard import event_stream
    _, store, _, created, runtime, _ = dashboard
    async def run():
        request = Mock(headers={}, cookies={})
        request.is_disconnected = AsyncMock(return_value=False)
        runtime.dashboard_auth.session = Mock(return_value={})
        cursor = store.event_cursor()
        stream = event_stream(request, runtime)
        first = await anext(stream)
        assert f'id: {cursor}' in first and 'event: sync' in first
        # Commit after checkpoint, before the client finishes reading its view.
        store.request_handoff(created['call_id'], 'test')
        second = await anext(stream)
        assert 'handoff.requested' in second and 'call.created' not in second
        await stream.aclose()
        resumed = event_stream(Mock(headers={'last-event-id': str(cursor)}, is_disconnected=AsyncMock(return_value=False)), runtime)
        assert 'handoff.requested' in await anext(resumed)
        await resumed.aclose()
    asyncio.run(run())


def test_detail_incremental_transcript_includes_finalized_interim(dashboard):
    client, store, _, created, _, _ = dashboard
    call = created['call_id']
    first = store.append_transcript(call, 'room', 'one', 'customer', 'track', 'partial', is_final=False, occurred_at=1)
    last = store.append_transcript(call, 'room', 'two', 'bot', 'track', 'answer', is_final=True, occurred_at=2)
    store.append_transcript(call, 'room', 'one', 'customer', 'track', 'final', is_final=True, occurred_at=1)
    rows = client.get(f'/api/dashboard/calls/{call}?after_id={first}').json()['transcripts']
    assert [row['id'] for row in rows] == [first, last]
    assert rows[0]['is_final'] and rows[0]['text'] == 'final'
    assert client.get(f'/api/dashboard/calls/{call}?after_id=-1').status_code == 422


def test_two_operator_sessions_claim_separate_calls_and_read_history(dashboard, monkeypatch):
    client, store, _, created, runtime, headers = dashboard
    monkeypatch.setattr(settings, 'DASHBOARD_ALLOWED_EMAILS', 'operator@example.test,second@example.test')
    secret, csrf = runtime.dashboard_auth.create_session('second@example.test')
    other = store.create_call(None, 'second-room')
    for call in (created, other):
        store.request_handoff(call['call_id'], 'test')
    first = post(dashboard, 'claim').json()['claim_token']
    store.acknowledge_claim(created['call_id'], 'operator@example.test', 'device', first)
    with TestClient(create_app(runtime)) as second:
        second.cookies.set('parrotgo_operator', secret)
        second_headers = {**headers, 'X-CSRF-Token': csrf, 'Idempotency-Key': 'second'}
        response = second.post(f"/api/dashboard/calls/{other['call_id']}/claim", json={'device': 'second-device'}, headers=second_headers)
        assert response.status_code == 200
        token = response.json()['claim_token']
        store.acknowledge_claim(other['call_id'], 'second@example.test', 'second-device', token)
        assert second.post(f"/api/dashboard/calls/{created['call_id']}/claim", json={'device': 'second-device'}, headers={**second_headers, 'Idempotency-Key': 'conflict'}).status_code == 409
        store.finish_call(other['call_id'], 'second@example.test', 'second-device', token, 'not_booked')
        for browser in (client, second):
            history = browser.get('/api/dashboard/calls?tab=history').json()
            assert other['call_id'] in [row['call_id'] for row in history]


def test_transport_failure_retains_outbox(dashboard):
    _,store,_,_,runtime,_=dashboard
    runtime.dashboard_transport=Mock(publish=AsyncMock(side_effect=RuntimeError('redis down')))
    async def run():
        task=asyncio.create_task(lifecycle(runtime));await asyncio.sleep(.05);task.cancel();await asyncio.gather(task,return_exceptions=True)
    asyncio.run(run())
    assert store.events(pending_only=True)
    assert runtime.dashboard_transport_ok is False


def test_voice_detach_orders_fence_and_interrupt_before_ack(dashboard):
    _,store,_,created,_,_=dashboard
    order=[]
    runner=Mock(invalidate_voice_turn=lambda:order.append('fence'))
    controller=Mock(aclose=AsyncMock(side_effect=lambda:order.append('cancel')))
    session=Mock();session.interrupt=AsyncMock(side_effect=lambda **kw:order.append('interrupt'))
    ctx=Mock();ctx.room.remote_participants={};ctx.room.name='room'
    voice=DashboardVoice(ctx,store,created['call_id'],session,controller,runner,Mock(identity='customer'))
    voice.started_bot=True
    asyncio.run(voice.detach_bot())
    assert order==['fence','cancel','interrupt']
    assert voice.detached and store.detail(created['call_id'])['lifecycle']=='bot'


def test_schema_v1_upgrade_preserves_rows(tmp_path):
    import sqlite3
    from src.db import dashboard_migrations as migrations
    path=tmp_path/'old.sqlite3';SQLiteManager(str(path))
    old=migrations.MIGRATIONS
    try:
        migrations.MIGRATIONS=old[:1];migrations.migrate_dashboard(str(path))
    finally:migrations.MIGRATIONS=old
    store=DashboardStore(path);created=store.create_call(None,'room')
    assert migrate_dashboard(str(path))==5
    assert store.detail(created['call_id'])['rooms'][0]['room_name']=='room'


def test_real_manual_validation_uses_shared_address_and_capacity_rules(dashboard):
    from src.db.in_memory_cache import geo_cache
    from pathlib import Path
    _,_,_,_,runtime,_=dashboard
    geo_cache.upsert_dataset(json.loads(Path('data/seed_data/places.json').read_text(encoding='utf-8')))
    pickup=runtime.dashboard_booking.address('15 Lê Văn Lương, Hà Nội')
    destination=runtime.dashboard_booking.address('12 Cầu Giấy, Hà Nội','destination')
    pickup.update(status='confirmed',requires_confirmation=False)
    destination.update(status='confirmed',requires_confirmation=False)
    payload={'name':'Test','phone':'0900000000','slots':{'pickup':pickup,'destination':destination,
        'vehicle_type':{'value':'oto_4_cho','status':'confirmed'},'pickup_time':{'value':'now'},'passengers':{'value':2,'status':'confirmed'}}}
    phone,name,slots,_=runtime.dashboard_booking.validate(payload)
    assert phone=='0900000000' and slots['pickup']['service_area_allowed']
    payload['slots']['passengers']['value']=5
    with pytest.raises(ValueError):runtime.dashboard_booking.validate(payload)


def test_worker_claim_replay_ack_and_audio_fence(dashboard):
    _,store,_,created,_,_=dashboard
    call_id=created['call_id'];store.request_handoff(call_id,'help')
    token=store.claim(call_id,'operator@example.test','device')
    command=store.command(call_id,'takeover',{'email':'operator@example.test','device':'device','token':token})
    runner=Mock(invalidate_voice_turn=Mock())
    controller=Mock(aclose=AsyncMock())
    ctx=Mock();ctx.room.name='room';ctx.room.remote_participants={}
    voice=DashboardVoice(ctx,store,call_id,Mock(),controller,runner,Mock(identity='customer'))
    voice.start_hold=AsyncMock()
    async def run():
        task=asyncio.create_task(voice.poll())
        await eventually(lambda: not store.pending_commands(call_id))
        task.cancel();await asyncio.gather(task,return_exceptions=True)
    asyncio.run(run())
    assert store.detail(call_id)['lifecycle']=='operator'
    assert not store.pending_commands(call_id)
    runner.invalidate_voice_turn.assert_called_once()
    controller.aclose.assert_awaited_once()
    # Replay after ACK but before command completion must not fence a second time.
    with store._connection(write=True) as conn:conn.execute('UPDATE dashboard_commands SET completed_at=NULL WHERE command_id=?',(command,))
    asyncio.run(run())
    assert not store.pending_commands(call_id)
    runner.invalidate_voice_turn.assert_called_once()


def test_reconnect_token_grace_and_stale_device(dashboard,monkeypatch):
    _,store,now,created,_,_=dashboard
    monkeypatch.setenv('LIVEKIT_API_KEY','test-key');monkeypatch.setenv('LIVEKIT_API_SECRET','test-secret-at-least-32-characters')
    token=owned(dashboard)
    store.operator_disconnected(created['call_id'],'operator@example.test','device',token)
    assert post(dashboard,'token').status_code==200
    now[0]+=61
    assert post(dashboard,'token').status_code==409


def test_invalid_json_and_revision_are_rejected(dashboard):
    client,_,_,created,_,headers=dashboard
    assert client.post('/api/dashboard/presence',json=[],headers=headers).status_code==422
    assert post(dashboard,'draft',{'payload':[],'revision':True}).status_code==422


def test_demo_production_and_nonisolated_db_rejected():
    from src.config import Settings
    with pytest.raises(ValueError,match='loopback'):
        Settings(_env_file=None,DASHBOARD_ENABLED=True,DASHBOARD_MODE='demo',APP_ENV='production')
    with pytest.raises(ValueError,match='.tmp'):
        Settings(_env_file=None,DASHBOARD_ENABLED=True,DASHBOARD_MODE='demo',PERSISTENT_DB_PATH='data/runtime.db')
    with pytest.raises(ValueError,match='.tmp'):
        Settings(_env_file=None,DASHBOARD_ENABLED=True,DASHBOARD_MODE='demo',PERSISTENT_DB_PATH='.tmp/../data/runtime.db')



def test_abandoned_reservation_and_worker_crash_keep_history(dashboard):
    _,store,now,created,_,_=dashboard
    abandoned=store.create_call(None,'unconnected')
    now[0]+=61;store.expire()
    assert store.detail(abandoned['call_id'])['lifecycle']=='ended'
    assert store.detail(created['call_id'])['lifecycle']=='bot'


def test_idempotency_rollback_preserves_command_retry(dashboard,monkeypatch):
    _,store,_,created,_,_=dashboard
    store.request_handoff(created['call_id'],'help')
    original=store.command
    monkeypatch.setattr(store,'command',Mock(side_effect=RuntimeError('outbox failure')))
    with pytest.raises(RuntimeError):post(dashboard,'claim')
    assert store.detail(created['call_id'])['lifecycle']=='waiting'
    monkeypatch.setattr(store,'command',original)
    assert post(dashboard,'claim').status_code==200


def test_csv_neutralizes_formula_and_snapshot_search(dashboard):
    client,store,_,_,_,_=dashboard
    created=store.create_call(None,'formula',{'phone':'=SUM(1,2)'})
    store.end_customer(created['call_id'])
    export=client.get('/api/dashboard/export.csv?tab=history&query=SUM')
    assert "'=SUM(1,2)" in export.text
    assert created['call_id'] in export.text


def test_google_exchange_verifies_nonce_and_consumes_state(dashboard,monkeypatch):
    import google.oauth2.id_token
    import src.services.dashboard_auth as auth_module
    _,store,_,_,runtime,_=dashboard
    monkeypatch.setattr(settings,'GOOGLE_CLIENT_ID','client')
    monkeypatch.setattr(settings,'GOOGLE_CLIENT_SECRET','secret')
    response=Mock();response.json.return_value={'id_token':'signed-test-token'}
    http=AsyncMock();http.post.return_value=response
    context=AsyncMock();context.__aenter__.return_value=http
    monkeypatch.setattr(auth_module.httpx,'AsyncClient',Mock(return_value=context))
    state,_=runtime.dashboard_auth.begin()
    with store._connection() as conn:nonce=conn.execute('SELECT nonce FROM dashboard_oauth').fetchone()[0]
    verified=Mock(return_value={'nonce':nonce,'email_verified':True,'email':'operator@example.test'})
    monkeypatch.setattr(google.oauth2.id_token,'verify_oauth2_token',verified)
    secret,csrf=asyncio.run(runtime.dashboard_auth.exchange(state,'code'))
    assert secret and csrf
    verified.assert_called_once()
    with pytest.raises(HTTPException):asyncio.run(runtime.dashboard_auth.exchange(state,'code'))
    state,_=runtime.dashboard_auth.begin()
    verified.return_value={'nonce':'wrong','email_verified':True,'email':'operator@example.test'}
    with pytest.raises(HTTPException):asyncio.run(runtime.dashboard_auth.exchange(state,'code'))


def test_stt_tracks_finalize_without_cross_speaker_overwrite(dashboard,monkeypatch):
    from types import SimpleNamespace
    from livekit import rtc
    from livekit.agents import stt
    from livekit.plugins import azure
    _,store,_,created,_,_=dashboard
    class Audio:
        def __init__(self,*args,**kwargs):pass
        def __aiter__(self):return self
        async def __anext__(self):raise StopAsyncIteration
        async def aclose(self):pass
    class Stream:
        def __init__(self):self.events=iter([(stt.SpeechEventType.INTERIM_TRANSCRIPT,'partial'),(stt.SpeechEventType.FINAL_TRANSCRIPT,'final')])
        def __aiter__(self):return self
        async def __anext__(self):
            try:kind,text=next(self.events)
            except StopIteration:raise StopAsyncIteration
            return SimpleNamespace(type=kind,alternatives=[SimpleNamespace(text=text)])
        def end_input(self):pass
        async def aclose(self):pass
    model=Mock(stream=lambda:Stream(),aclose=AsyncMock())
    monkeypatch.setattr(rtc,'AudioStream',Audio)
    monkeypatch.setattr(azure,'STT',lambda **kw:model)
    ctx=Mock();ctx.room.name='room'
    voice=DashboardVoice(ctx,store,created['call_id'],Mock(),Mock(),Mock(),Mock())
    async def run():
        await asyncio.gather(voice.transcribe(Mock(),'customer-track','customer'),voice.transcribe(Mock(),'operator-track','operator'))
    asyncio.run(run())
    rows=store.transcripts(created['call_id'])
    assert len(rows)==2 and {r['speaker'] for r in rows}=={'customer','operator'}
    assert all(r['is_final'] and r['text']=='final' for r in rows)
