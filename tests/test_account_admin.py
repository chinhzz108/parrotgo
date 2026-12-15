"""Offline account/concurrency/diagnostics/monitor acceptance; no live providers."""
import asyncio
import base64
import json
import sqlite3
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request

from src.config import settings
from src.db.dashboard_migrations import MIGRATIONS, migrate_dashboard
from src.db.dashboard_store import DashboardStore
from src.db.sqlite_manager import SQLiteManager
from src.services.admission import Admission, AccountCallActive, CapacityFull, migrate_admission
from src.services.customer_auth import CustomerAuth
from src.services.dashboard_admin import AdminService
from src.services.dashboard_auth import digest
from src.services.dashboard_transport import DemoTransport
from src.services.request_metadata import connection_metadata
from src.web.application import create_app
from src.web.runtime import WebRuntime


@pytest.fixture
def env(tmp_path, monkeypatch):
    for key,value in {'APP_ENV':'local','CUSTOMER_AUTH_ENABLED':True,'DASHBOARD_MODE':'live','CUSTOMER_ORIGIN':'http://testserver','DASHBOARD_ORIGIN':'http://testserver','DASHBOARD_ALLOWED_EMAILS':'operator@example.test','TRUSTED_PROXY_NETWORKS':''}.items():
        monkeypatch.setattr(settings,key,value)
    monkeypatch.setenv('LIVEKIT_API_KEY','offline-test')
    monkeypatch.setenv('LIVEKIT_API_SECRET','offline-test-secret-at-least-32-characters')
    path=tmp_path/'booking.sqlite3'
    SQLiteManager(str(path)); migrate_dashboard(str(path))
    now=[1800000000.0]
    store=DashboardStore(path,clock=lambda:now[0])
    admission=Admission(tmp_path/'admission.sqlite3',clock=lambda:now[0])
    runtime=WebRuntime(dashboard_store=store,admission_store=admission,dashboard_transport=DemoTransport())
    client=TestClient(create_app(runtime))
    yield store,admission,runtime,client,now
    client.close()


def login(client,name='Khách Thử',phone='0900000000'):
    result=client.post('/api/customer-auth/contact',json={'name':name,'phone':phone},headers={'Origin':'http://testserver','X-Customer-Request':'1'})
    assert result.status_code==200,result.text
    account=client.get('/api/customer-auth/session').json()
    return account, {'Origin':'http://testserver','X-CSRF-Token':account['csrf']}


def operator(runtime,client):
    secret,csrf=runtime.dashboard_auth.create_session('operator@example.test')
    client.cookies.set('parrotgo_operator',secret)
    session=runtime.dashboard_auth.session(Request({'type':'http','headers':[(b'cookie',('parrotgo_operator='+secret).encode())]}))
    return session, {'Origin':'http://testserver','X-CSRF-Token':csrf,'Idempotency-Key':'admin-test'}


def test_normalized_identity_atomic_and_diacritics(env):
    store,_,_,client,_=env
    first,_=login(client)
    second,_=login(client,unicodedata.normalize('NFD','  KHÁCH   THỬ  '),'+84 (900) 000-000')
    assert first['account_id']==second['account_id']
    third,_=login(client,'Khach Thu')
    assert third['account_id']!=first['account_id']
    def concurrent(i):
        return CustomerAuth(store).contact_session('Đồng Thời','0911111111',ip=str(i))
    with ThreadPoolExecutor(max_workers=8) as pool:
        secrets=list(pool.map(concurrent,range(8)))
    assert len(set(secrets))==8
    with store._connection() as conn:
        assert conn.execute('SELECT COUNT(*) FROM customer_accounts').fetchone()[0]==3


def test_login_limit_commits_and_recovers(env):
    store,_,_,_,now=env
    auth=CustomerAuth(store)
    for _ in range(20):auth.contact_session('Rate','0900000000')
    for _ in range(2):
        with pytest.raises(HTTPException) as error:auth.contact_session('rate','0900000000')
        assert error.value.status_code==429 and error.value.headers['Retry-After']=='300'
    now[0]+=301
    assert auth.contact_session('Rate','0900000000')


def test_shared_account_parallel_admission_expiry_and_fencing(env):
    _,admission,_,_,now=env
    def reserve(i):
        try:return admission.reserve('pending_voice',60,'room-'+str(i),account_id='same')
        except AccountCallActive:return None
    with ThreadPoolExecutor(max_workers=12) as pool:results=list(pool.map(reserve,range(12)))
    room=next(r for r in results if r)
    assert sum(r is not None for r in results)==1
    assert admission.claim_voice(room) and admission.owns_account(room,'same')
    admission.release(room,'pending_voice')
    with pytest.raises(AccountCallActive):admission.reserve('web',60,account_id='same')
    now[0]+=121
    new=admission.reserve('pending_voice',60,account_id='same')
    assert not admission.renew(room,'voice',120)
    admission.release(room,'voice')
    assert admission.owns_account(new,'same')
    for i in range(3):admission.reserve('web',60,account_id=str(i))
    with pytest.raises(CapacityFull):admission.reserve('web',60,account_id='other')


def test_existing_admission_requires_explicit_migration(tmp_path):
    path=tmp_path/'old.db'
    with sqlite3.connect(path) as conn:conn.execute('CREATE TABLE admission(id TEXT PRIMARY KEY,kind TEXT NOT NULL,expires REAL NOT NULL)')
    store=Admission(path)
    with pytest.raises(RuntimeError,match='explicit'):store.reserve('web',60,account_id='a')
    migrate_admission(path)
    assert store.reserve('web',60,account_id='a')


def test_two_browsers_ownership_block_and_release(env):
    store,admission,runtime,client,_=env
    account,headers=login(client)
    created=client.post('/api/livekit/token',json={},headers=headers)
    assert created.status_code==200,created.text
    call=created.json()
    second=TestClient(create_app(runtime))
    try:
        other,other_headers=login(second)
        assert other['account_id']==account['account_id']
        conflict=second.post('/api/livekit/token',json={},headers=other_headers)
        assert conflict.status_code==409 and conflict.json()['detail']['code']=='account_call_active'
        assert second.delete('/api/livekit/reservations/'+call['room_name'],headers=other_headers).status_code==404
        assert second.post('/api/customer/restore',json={'access_token':call['access_token']},headers={'Origin':'http://testserver','X-Customer-Request':'1'}).status_code==404
        AdminService(store).block(account['account_id'],True,'operator@example.test')
        assert client.get('/api/customer/status').status_code==200  # active call survives lock
        assert second.post('/api/livekit/token',json={},headers=other_headers).status_code==403
        assert second.post('/api/customer-auth/contact',json={'name':'Khách Thử','phone':'0900000000'},headers={'Origin':'http://testserver','X-Customer-Request':'1'}).status_code==403
        assert client.delete('/api/livekit/reservations/'+call['room_name'],headers=headers).status_code==200
        AdminService(store).block(account['account_id'],False,'operator@example.test')
        assert second.post('/api/livekit/token',json={},headers=other_headers).status_code==200
    finally:second.close()


def test_cancel_immediately_after_worker_claim(env):
    store, admission, _, client, _ = env
    account, headers = login(client)
    created = client.post('/api/livekit/token', json={}, headers=headers).json()
    room = created['room_name']
    assert admission.claim_voice(room)
    cancelled = client.delete('/api/livekit/reservations/' + room, headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()['released'] is False
    assert store.detail(created['call_id'])['lifecycle'] == 'ended'
    assert admission.owns_account(room, account['account_id'])
    # A worker still processing the old room must continue to fence a new call.
    assert client.post('/api/livekit/token', json={}, headers=headers).status_code == 409
    admission.release(room, 'voice')  # worker shutdown has finished
    cancelled = client.delete('/api/livekit/reservations/' + room, headers=headers)
    assert cancelled.json()['released'] is True
    assert client.post('/api/livekit/token', json={}, headers=headers).status_code == 200


def test_cancel_before_worker_claim(env):
    store, admission, _, client, _ = env
    _, headers = login(client)
    created = client.post('/api/livekit/token', json={}, headers=headers).json()
    response = client.delete('/api/livekit/reservations/' + created['room_name'], headers=headers)
    assert response.json()['released'] is True
    assert not admission.claim_voice(created['room_name'])
    assert store.detail(created['call_id'])['lifecycle'] == 'ended'
    assert client.post('/api/livekit/token', json={}, headers=headers).status_code == 200


def test_token_signing_failure_releases_identity(env,monkeypatch):
    from livekit import api
    _,admission,_,client,_=env
    _,headers=login(client)
    monkeypatch.setattr(api.AccessToken,'to_jwt',Mock(side_effect=RuntimeError('test signing failure')))
    with pytest.raises(RuntimeError,match='signing'):client.post('/api/livekit/token',json={},headers=headers)
    assert admission.snapshot()['used']==0


@pytest.mark.parametrize('peer,forwarded,trusted,expected',[
    ('198.51.100.5','1.2.3.4','','198.51.100.5'),
    ('198.51.100.5','1.2.3.4','127.0.0.1/32','198.51.100.5'),
    ('127.0.0.1','1.2.3.4, 198.51.100.9','127.0.0.1/32','198.51.100.9'),
    ('127.0.0.1','198.51.100.9, 10.0.0.2','127.0.0.1/32,10.0.0.0/24','198.51.100.9'),
    ('127.0.0.1','malformed','127.0.0.1/32','127.0.0.1'),
])
def test_proxy_ip(peer,forwarded,trusted,expected,monkeypatch):
    monkeypatch.setattr(settings,'TRUSTED_PROXY_NETWORKS',trusted)
    request=Request({'type':'http','client':(peer,1234),'headers':[(b'x-forwarded-for',forwarded.encode())]})
    assert connection_metadata(request)[0]==expected


def test_admin_authorization_idempotency_metrics_retention(env):
    store,_,runtime,client,now=env
    account,_=login(client)
    assert client.get('/api/dashboard/accounts').status_code==401
    _,headers=operator(runtime,client)
    path='/api/dashboard/accounts/'+account['account_id']+'/block'
    assert client.post(path,json={'blocked':True}).status_code==403
    assert client.post(path,json={'blocked':'true'},headers=headers).status_code==422
    assert client.post(path,json={'blocked':True},headers=headers).status_code==200
    assert client.post(path,json={'blocked':True},headers=headers).status_code==200
    assert client.post(path,json={'blocked':False},headers=headers).status_code==409
    rows=client.get('/api/dashboard/accounts?query=0900000000').json()
    assert rows['total']==1 and rows['items'][0]['blocked']==1
    assert client.get('/api/dashboard/accounts',params={'query':unicodedata.normalize('NFD','KHÁCH THỬ')}).json()['total']==1
    data=client.get('/api/dashboard/accounts/'+account['account_id']).json()
    assert len(data['audit'])==1 and data['connections']
    metrics=client.get('/api/dashboard/metrics')
    assert metrics.status_code==200,metrics.text
    assert metrics.json()['latency']['p95_ms'] is None
    assert client.get('/api/dashboard/metrics?since=nan').status_code==422
    now[0]+=31*86400
    AdminService(store).cleanup()
    with store._connection() as conn:
        assert conn.execute('SELECT COUNT(*) FROM customer_connections').fetchone()[0]==0
        assert conn.execute('SELECT COUNT(*) FROM customer_accounts').fetchone()[0]==1


def test_metrics_known_fixture_and_monitor_lifecycle(env):
    store,_,runtime,client,now=env
    account,_=login(client)
    db=SQLiteManager(store.db_path)
    db.start_session('metrics-session','0900000000','Fixture',None,'Asia/Ho_Chi_Minh','2027-01-15T08:00:00+07:00')
    call=store.create_call('metrics-session','room')['call_id']
    with store._connection(write=True) as conn:conn.execute('UPDATE dashboard_calls SET account_id=? WHERE call_id=?',(account['account_id'],call))
    from datetime import datetime,timezone
    with store._connection(write=True) as conn:
        for turn,latency in enumerate([100,200,900],1):
            conn.execute('INSERT INTO audit_trail(session_id,turn_index,rule_triggered,action_selected,decision_json,latency_ms,created_at) VALUES (?,?,?,?,?,?,?)', ('metrics-session',turn,'fixture','ask','{"nlu_error":null}',latency,datetime.fromtimestamp(now[0],timezone.utc).isoformat()))
    service=AdminService(store)
    service.observe('account_call_active')
    session,headers=operator(runtime,client)
    metrics=service.metrics(now[0]-10,now[0]+10)
    assert metrics['calls']==1 and metrics['unique_accounts']==1 and metrics['active']['bot']==1
    assert metrics['observations']['account_call_active']==1
    assert metrics['latency']=={'source':'committed audit_trail.latency_ms','samples':3,'p50_ms':200,'p95_ms':900}
    assert client.post('/api/dashboard/monitor/start/'+call,json={},headers=headers).status_code==409
    store.heartbeat('worker:room','online')
    grant=client.post('/api/dashboard/monitor/start/'+call,json={},headers=headers).json()
    token=client.post('/api/dashboard/monitor/'+grant['monitor_id']+'/token',json={},headers=headers)
    assert token.status_code==200,token.text
    claims=json.loads(base64.urlsafe_b64decode(token.json()['token'].split('.')[1]+'=='))
    assert claims['video']['canPublish'] is False and claims['video']['canSubscribe'] is False and claims['video']['canPublishData'] is False
    active,_=service.reconcile_monitors(call)
    assert len(active)==1
    other={**session,'secret_hash':'different-auth-session'}
    with pytest.raises(HTTPException) as error:service.monitor(grant['monitor_id'],other)
    assert error.value.status_code==404
    now[0]+=31
    active,revoked=service.reconcile_monitors(call)
    assert not active and len(revoked)==1
    assert client.post('/api/dashboard/monitor/'+grant['monitor_id']+'/renew',json={},headers=headers).status_code==410
    with store._connection() as conn:
        actions=[r[0] for r in conn.execute('SELECT action FROM dashboard_admin_audit')]
    assert actions==['monitor.start','monitor.stop']


def test_callback_uses_same_account_admission_and_keeps_invite_on_failure(env):
    store,admission,runtime,client,now=env
    account,headers=login(client)
    first=client.post('/api/livekit/token',json={},headers=headers).json()
    call=first['call_id']
    store.request_handoff(call,'fixture')
    now[0]+=121;store.expire()
    store.end_customer(call)
    store.heartbeat('customer:'+call,'online')
    invite=store.invite_callback(call,'operator@example.test','device')
    competing=admission.reserve('pending_voice',60,account_id=account['account_id'])
    answer_headers={'Origin':'http://testserver','X-Customer-Request':'1','Idempotency-Key':'callback-answer'}
    body={'invite_id':invite,'accept':True}
    assert client.post('/api/customer/answer',json=body,headers=answer_headers).status_code==409
    assert AdminService(store).metrics(now[0]-1,now[0]+1)['observations']['account_call_active']==1
    assert store.pending_invite(call)['invite_id']==invite
    admission.release(competing,'pending_voice')
    response=client.post('/api/customer/answer',json=body,headers=answer_headers)
    assert response.status_code==200,response.text
    assert admission.owns_account(response.json()['room_name'],account['account_id'])
    assert client.post('/api/customer/answer',json=body,headers=answer_headers).json()==response.json()
    assert admission.snapshot()['used']==1


def test_worker_grants_subscribe_only_and_revokes_on_logout(env,monkeypatch):
    from src.services.dashboard_voice import DashboardVoice
    import livekit.api
    store,_,runtime,client,_=env
    call=store.create_call(None,'room')['call_id']
    session,_=operator(runtime,client)
    store.heartbeat('worker:room','online')
    grant=AdminService(store).start_monitor(call,session)
    peer=SimpleNamespace(identity='monitor-'+grant['monitor_id'])
    ctx=SimpleNamespace(room=SimpleNamespace(name='room',remote_participants={'p':peer}))
    voice=DashboardVoice(ctx,store,call,None,None,None,None)
    remote=AsyncMock()
    manager=AsyncMock();manager.__aenter__.return_value=remote
    monkeypatch.setattr(livekit.api,'LiveKitAPI',Mock(return_value=manager))
    asyncio.run(voice.reconcile_monitors())
    permission=remote.room.update_participant.call_args.args[0].permission
    assert permission.can_subscribe and not permission.can_publish and not permission.can_publish_data
    assert store.detail(call)['lifecycle']=='bot'
    with store._connection(write=True) as conn:conn.execute('DELETE FROM dashboard_auth')
    asyncio.run(voice.reconcile_monitors())
    remote.room.remove_participant.assert_awaited_once()


def test_v5_migration_invalidates_old_sessions_preserves_history(tmp_path):
    path=tmp_path/'old.sqlite3'
    SQLiteManager(str(path))
    with sqlite3.connect(path) as conn:
        conn.execute('CREATE TABLE dashboard_migrations(version INTEGER PRIMARY KEY)')
        for version,statements in MIGRATIONS:
            if version==5:break
            for statement in statements:conn.execute(statement)
            conn.execute('INSERT INTO dashboard_migrations VALUES (?)',(version,))
        conn.execute("INSERT INTO customer_accounts VALUES ('old','google-old','fixture@example.test','Old','0900000000',1,1)")
        conn.execute("INSERT INTO customer_auth VALUES ('hash','old','csrf',9999999999)")
    assert migrate_dashboard(str(path))==5
    assert migrate_dashboard(str(path))==5
    store=DashboardStore(path)
    secret=CustomerAuth(store).contact_session('Old','0900000000')
    with store._connection() as conn:
        assert conn.execute('SELECT COUNT(*) FROM customer_accounts').fetchone()[0]==2
        assert conn.execute("SELECT contact_key FROM customer_accounts WHERE account_id='old'").fetchone()[0] is None
        assert conn.execute("SELECT 1 FROM customer_auth WHERE secret_hash='hash'").fetchone() is None
