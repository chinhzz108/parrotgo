"""Offline acceptance of customer identities, text, history, export and backups."""
import csv
import io
import json
import wave
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from src.config import settings, Settings
from src.db.dashboard_migrations import migrate_dashboard, backup_database
from src.db.dashboard_store import DashboardStore, DashboardConflict
from src.db.sqlite_manager import SQLiteManager
from src.services.customer_auth import CustomerAuth
from src.services.dashboard_export import export_zip
from src.services.dashboard_history import import_history
from src.services.dashboard_text import enqueue, dispatch_one
from src.services.dashboard_transport import DemoTransport
from src.web.runtime import WebRuntime
from src.web.application import create_app
from src.cli.production import rotate_backup, verify_backup, check_audio


@pytest.fixture
def store(tmp_path, monkeypatch):
    for key, value in {'APP_ENV':'local','CUSTOMER_AUTH_ENABLED':True,'DASHBOARD_MODE':'live','CUSTOMER_ORIGIN':'http://testserver','DASHBOARD_ORIGIN':'http://testserver','DASHBOARD_ALLOWED_EMAILS':'operator@example.test'}.items():
        monkeypatch.setattr(settings, key, value)
    path = tmp_path/'bookings.sqlite3'
    SQLiteManager(str(path)); migrate_dashboard(str(path))
    return DashboardStore(path)


def identity(store, sub='google-a', phone='0900000000'):
    # Historical account fixture: removed OAuth is never used to create new identities.
    import secrets, uuid
    from src.services.dashboard_auth import digest
    account, secret, csrf = uuid.uuid4().hex, secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    with store._connection(write=True) as conn:
        conn.execute('INSERT INTO customer_accounts(account_id,google_sub,email,name,phone,admitted_at,created_at) VALUES (?,?,?,?,?,?,?)', (account,sub,sub+'@example.test','Customer',phone,store.clock() if phone else None,store.clock()))
        conn.execute('INSERT INTO customer_auth VALUES (?,?,?,?)', (digest(secret),account,csrf,store.clock()+43200))
    return account, secret, csrf


def client_for(store, secret):
    runtime = WebRuntime(dashboard_store=store, dashboard_transport=DemoTransport(), admission_store=Mock())
    client = TestClient(create_app(runtime))
    client.cookies.set('parrotgo_account', secret)
    return client, runtime


def test_unlimited_accounts_restart_and_shared_phone(store):
    auth = CustomerAuth(store)
    for n in range(99):
        auth.contact_session('Customer '+str(n), '0900000000', ip='fixture-'+str(n))
    def login(index):
        return auth.contact_session('Same Customer', '+84 900 000 000', ip='concurrent-'+str(index))
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert len(set(pool.map(login, range(2)))) == 2  # distinct cookies
    CustomerAuth(DashboardStore(store.db_path)).contact_session('same   customer','0900000000',ip='restart')
    with store._connection() as conn:
        assert conn.execute('SELECT COUNT(*) FROM customer_accounts WHERE admitted_at IS NOT NULL').fetchone()[0] == 100


def test_contact_login_validation_cookie_and_isolation(store):
    google_id, secret, _ = identity(store)
    client, runtime = client_for(store, secret)
    headers = {'Origin': 'http://testserver', 'X-Customer-Request': '1'}
    path = '/api/customer-auth/contact'
    payload = {'name': ' Contact Guest ', 'phone': ' 0900000000 '}
    assert client.post(path, json=payload).status_code == 403
    assert client.post(path, json=payload, headers={**headers, 'Origin': 'https://other.test'}).status_code == 403
    assert client.post(path, json=payload, headers={'Origin': 'http://testserver'}).status_code == 403
    for invalid in [{'name': '', 'phone': '0900000000'}, {'name': 'a'*101, 'phone': '0900000000'},
                    {'name': 'Guest', 'phone': 'bad'}, {'name': None, 'phone': None}]:
        assert client.post(path, json=invalid, headers=headers).status_code == 422
    result = client.post(path, json=payload, headers=headers)
    assert result.status_code == 200
    assert 'httponly' in result.headers['set-cookie'].lower()
    account = client.get('/api/customer-auth/session').json()
    assert account['completed'] and account['name'] == 'Contact Guest'
    assert account['phone'] == '0900000000' and account['account_id'] != google_id
    call = store.create_call(None, 'contact-room')
    with store._connection(write=True) as conn:
        from src.services.dashboard_auth import digest
        conn.execute('UPDATE dashboard_calls SET account_id=?,owner_auth_hash=? WHERE call_id=?', (account['account_id'], digest(client.cookies.get('parrotgo_account', domain='testserver.local')), call['call_id']))
    client.cookies.set('parrotgo_customer', call['access_token'])
    assert client.get('/api/customer/status').status_code == 200
    assert client.post(path, json=payload, headers=headers).status_code == 200
    assert client.get('/api/customer-auth/session').json()['account_id'] == account['account_id']
    assert client.get('/api/customer/status').status_code == 404
    client.close()


def test_auth_profile_csrf_ownership_and_production_no_demo(store, monkeypatch):
    a, secret, csrf = identity(store, phone=None)
    client, runtime = client_for(store, secret)
    assert client.post('/api/livekit/token', json={}).status_code == 403
    assert client.post('/api/customer-auth/profile',json={'phone':'0900000000'}).status_code == 403
    headers = {'Origin':'http://testserver','X-CSRF-Token':csrf}
    assert client.post('/api/customer-auth/profile',json={'phone':'invalid'},headers=headers).status_code == 410
    assert client.post('/api/customer-auth/profile',json={'phone':'0900000000'},headers=headers).status_code == 410
    with store._connection(write=True) as conn:
        conn.execute('UPDATE customer_accounts SET phone=?,admitted_at=? WHERE account_id=?', ('0900000000',store.clock(),a))
    call = store.create_call(None, 'room')
    client.cookies.set('parrotgo_customer', call['access_token'])
    assert client.get('/api/customer/status').status_code == 404
    with store._connection(write=True) as conn:
        from src.services.dashboard_auth import digest
        conn.execute('UPDATE customer_accounts SET phone=?,admitted_at=? WHERE account_id=?', ('0900000000',store.clock(),a))
        conn.execute('UPDATE dashboard_calls SET account_id=?,owner_auth_hash=?', (a,digest(secret)))
    assert client.get('/api/customer/status').status_code == 200
    b, other, _ = identity(store,'b')
    client.cookies.set('parrotgo_account',other)
    assert client.get('/api/customer/messages').status_code == 404
    assert client.post('/api/customer/restore',json={'access_token':call['access_token']},headers={'Origin':'http://testserver','X-Customer-Request':'1'}).status_code == 404
    client.cookies.set('parrotgo_account',secret)
    assert client.post('/api/customer-auth/logout',json={},headers=headers).status_code == 200
    assert client.get('/api/customer-auth/session').status_code == 401
    monkeypatch.setattr(settings,'APP_ENV','production')
    for path in ['/testing','/api/testing/catalog','/api/auth/demo','/dashboard-demo-customer']:
        assert client.get(path).status_code == 404
    client.close()


def test_customer_oauth_removed_but_operator_oauth_retained(store, monkeypatch):
    _, secret, _ = identity(store)
    client, runtime = client_for(store, secret)
    monkeypatch.setattr(settings,'GOOGLE_CLIENT_ID','fake')
    monkeypatch.setattr(settings,'GOOGLE_CLIENT_SECRET','fake')
    assert client.get('/api/customer-auth/login',follow_redirects=False).status_code == 410
    assert client.get('/api/customer-auth/callback?state=wrong&code=fake').status_code == 410
    assert client.get('/api/auth/login',follow_redirects=False).status_code == 303
    client.close()


def test_identity_crm_and_booking_contact_snapshot(store):
    from src.cli.runner import SessionRunner
    a, _, _ = identity(store, 'a'); b, _, _ = identity(store, 'b')
    runners = [SessionRunner('0900000000','Customer',db_path=store.db_path,account_id=key) for key in (a,b)]
    for runner in runners: runner.start_new_session()
    with store._connection(write=True) as conn:
        conn.execute('UPDATE customers SET total_trips=7 WHERE phone=?', ('google:'+a,))
    assert runners[0].db.get_customer_crm_profile('0900000000')['total_trips'] == 7
    assert runners[1].db.get_customer_crm_profile('0900000000')['total_trips'] == 0
    state = {'session_id':runners[0].session_id,'turn_index':1,'customer_phone':'0900000000','customer_name':'Customer','user_current_input':'Confirm','final_response_text':'Booked','booking_status':'booked','booking_slots':{'vehicle_type':{'value':'oto_4_cho'},'pickup_time':{'value':'2026-12-01T08:00:00+07:00'},'destination':{}},'booking_revision':1}
    state['turn_received_at'] = '2026-10-14T12:00:00+07:00'
    result = runners[0].db.persist_turn(state)
    assert result['booking_id']
    with store._connection(write=True) as conn:
        conn.execute('UPDATE customer_accounts SET phone=? WHERE account_id=?', ('0911111111',a))
    with store._connection() as conn:
        booking = conn.execute('SELECT * FROM bookings').fetchone()
        assert booking['account_id'] == a
        assert booking['contact_phone'] == '0900000000'
        assert booking['customer_phone'] == 'google:'+a


def test_text_queue_retry_handoff_and_owner_fencing(store):
    call = store.create_call(None,'room')['call_id']
    enqueue(store,call,'customer','customer','message','Tôi muốn đặt xe')
    enqueue(store,call,'customer','customer','message','Tôi muốn đặt xe')
    with pytest.raises(DashboardConflict): enqueue(store,call,'other','customer','message','Tôi muốn đặt xe')
    controller = SimpleNamespace(busy=lambda:False, endpoint_task=None, closed=False, runner=Mock(), on_transcript=Mock(), cancel=Mock(), answer_task=None)
    controller.runner.is_session_terminal.return_value = False
    dispatch_one(store,call,controller); dispatch_one(store,call,controller)
    controller.on_transcript.assert_called_once()
    store.request_handoff(call,'help')
    enqueue(store,call,'customer','customer','waiting','Xin chào')
    dispatch_one(store,call,controller)
    assert controller.on_transcript.call_count == 1
    token = store.claim(call,'operator@example.test','device')
    store.acknowledge_claim(call,'operator@example.test','device',token)
    with pytest.raises(DashboardConflict): enqueue(store,call,'operator@example.test','operator','reply','Chào bạn',owner=('operator@example.test','device','wrong'))
    enqueue(store,call,'operator@example.test','operator','reply','Chào bạn',owner=('operator@example.test','device',token))
    assert len(store.transcripts(call)) == 3


def test_full_export_over_1000_transcripts_and_legacy_repeat(store):
    manager=SQLiteManager(store.db_path)
    manager.start_session('legacy','0900000000','Customer',None,'Asia/Ho_Chi_Minh','2026-10-01T00:00:00+07:00')
    assert import_history(store) == 1
    assert import_history(store) == 0
    call = store.list_calls('history')[0]['call_id']
    room = store.detail(call)['rooms'][0]['room_name']
    with store._connection(write=True) as conn:
        conn.executemany('INSERT INTO dashboard_transcripts(call_id,room_name,item_id,speaker,track_id,text,is_final,occurred_at,updated_at) VALUES (?,?,?,\'customer\',\'text\',?,1,0,0)', [(call,room,str(i),'=unsafe' if i == 0 else 'Text') for i in range(1101)])
    file = export_zip(store,tab='all')
    with zipfile.ZipFile(file) as archive:
        rows = list(csv.DictReader(io.StringIO(archive.read('transcripts.csv').decode('utf-8-sig'))))
        assert len(rows) == 1101
        assert rows[0]['text'] == "'=unsafe"
        assert set(archive.namelist()) >= {'calls.csv','bookings.csv','audit.csv','transcript_gaps.csv'}
        assert b'access_hash' not in archive.read('calls.csv')
    file.close()
    assert store.detail(call)['account_id'] is None


def test_audio_and_backup_rotation_restore(store,tmp_path):
    path=tmp_path/'hold.wav'
    with wave.open(str(path),'wb') as audio:
        audio.setnchannels(1);audio.setsampwidth(2);audio.setframerate(24000);audio.writeframes(b'\x00\x00'*20)
    check_audio(path)
    with pytest.raises(FileNotFoundError): check_audio(tmp_path/'missing.wav')
    directory = tmp_path/'backups'
    for n in range(35): rotate_backup(store.db_path,directory,datetime(2026,9,1,tzinfo=timezone.utc)+timedelta(days=n))
    assert len(list(directory.glob('daily-*'))) == 7
    assert len(list(directory.glob('weekly-*'))) == 4
    restored = tmp_path/'restored.sqlite3'
    backup_database(str(sorted(directory.glob('daily-*'))[-1]),str(restored))
    verify_backup(restored); DashboardStore(restored).check_schema()


def test_production_config_fails_closed_and_requires_four_emails():
    from pydantic import ValidationError
    kwargs = dict(_env_file=None,APP_ENV='production',DASHBOARD_ENABLED=True,CUSTOMER_AUTH_ENABLED=True,
                  CUSTOMER_ORIGIN='https://c4-app-t016.parrotgo.me',DASHBOARD_ORIGIN='https://dashboard.parrotgo.me',
                  GOOGLE_CLIENT_ID='fake',GOOGLE_CLIENT_SECRET='fake',DEBUG=False,
                  SERVICE_AREA_MODE='nationwide')  # PR-08E: production must declare the booking scope
    with pytest.raises(ValidationError): Settings(**kwargs,DASHBOARD_ALLOWED_EMAILS='a@example.test')
    with pytest.raises(ValidationError): Settings(**kwargs,DASHBOARD_ALLOWED_EMAILS='a@example.test,a@example.test,c@example.test,d@example.test')
    assert Settings(**kwargs,DASHBOARD_ALLOWED_EMAILS='a@example.test,b@example.test,c@example.test,d@example.test').CUSTOMER_ACCOUNT_LIMIT == 0
    kwargs['CUSTOMER_AUTH_ENABLED'] = False
    with pytest.raises(ValidationError): Settings(**kwargs)


def test_token_identity_comes_from_google_profile_and_ownership(store,monkeypatch):
    import base64
    a,secret,csrf=identity(store)
    b,other,other_csrf=identity(store,'other')
    client,runtime=client_for(store,secret)
    monkeypatch.setenv('LIVEKIT_API_KEY','fake-key')
    monkeypatch.setenv('LIVEKIT_API_SECRET','fake-secret-long-enough-for-test-signature')
    headers={'Origin':'http://testserver','X-CSRF-Token':csrf}
    response=client.post('/api/livekit/token',json={'phone':'0911111111','name':'Spoofed','start_typed':True},headers=headers)
    assert response.status_code == 200
    data=response.json()
    assert (data['phone'],data['name']) == ('0900000000','Customer')
    body=data['token'].split('.')[1]
    claims=json.loads(base64.urlsafe_b64decode(body+'='*(-len(body)%4)))
    metadata=json.loads(claims['metadata'])
    assert metadata['account_id'] == a and metadata['start_typed'] is True
    client.cookies.set('parrotgo_account',other)
    assert client.delete('/api/livekit/reservations/'+data['room_name'],headers={'Origin':'http://testserver','X-CSRF-Token':other_csrf}).status_code == 404
    client.cookies.set('parrotgo_account',secret)
    assert client.delete('/api/livekit/reservations/'+data['room_name'],headers=headers).status_code == 200
    client.close()


def test_operator_google_exchange_verifies_claims_and_nonce(store,monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock
    import google.oauth2.id_token
    import src.services.dashboard_auth as module
    monkeypatch.setattr(settings,'GOOGLE_CLIENT_ID','fake')
    monkeypatch.setattr(settings,'GOOGLE_CLIENT_SECRET','fake')
    response=Mock(); response.json.return_value={'id_token':'mock-signed'}
    http=AsyncMock(); http.post.return_value=response
    context=AsyncMock(); context.__aenter__.return_value=http
    monkeypatch.setattr(module.httpx,'AsyncClient',Mock(return_value=context))
    from src.services.dashboard_auth import DashboardAuth
    monkeypatch.setattr(settings,'DASHBOARD_ALLOWED_EMAILS','a@example.test')
    auth=DashboardAuth(store)
    state,_=auth.begin()
    with store._connection() as conn: nonce=conn.execute('SELECT nonce FROM dashboard_oauth').fetchone()[0]
    verified=Mock(return_value={'sub':'verified-sub','nonce':nonce,'email_verified':True,'email':'a@example.test','name':'Customer'})
    monkeypatch.setattr(google.oauth2.id_token,'verify_oauth2_token',verified)
    secret,csrf=asyncio.run(auth.exchange(state,'code'))
    assert secret and csrf
    assert verified.call_args.args[2] == 'fake'
    with pytest.raises(HTTPException): asyncio.run(auth.exchange(state,'code'))
    state,_=auth.begin()
    verified.return_value={'sub':'wrong','nonce':'wrong','email_verified':True,'email':'a@example.test'}
    with pytest.raises(HTTPException): asyncio.run(auth.exchange(state,'code'))
    state,_=auth.begin()
    verified.side_effect=ValueError('Invalid signature')
    with pytest.raises(ValueError): asyncio.run(auth.exchange(state,'code'))
    with store._connection() as conn:
        assert conn.execute('SELECT COUNT(*) FROM dashboard_auth').fetchone()[0] == 1
        assert conn.execute('SELECT COUNT(*) FROM customer_accounts').fetchone()[0] == 0


def test_text_mode_does_not_arm_voice_silence_timeout():
    import asyncio
    from src.services.voice_controller import VoiceController
    async def exercise():
        runner=Mock();runner.is_session_terminal.return_value=False
        controller=VoiceController(Mock(),runner,Mock())
        controller.text_mode=True
        controller.arm_answer_wait()
        assert controller.answer_task is None
        controller.on_speech_start()
        assert controller.text_mode is False
        assert controller.progress_watchdog is not None
        await controller.aclose()
    asyncio.run(exercise())


def test_queued_text_survives_handoff_and_end_with_visible_gap(store):
    call = store.create_call(None,'room')['call_id']
    enqueue(store,call,'customer','customer','before','Đang gõ')
    store.request_handoff(call,'help')
    dispatch_one(store,call,SimpleNamespace(closed=True))
    with store._connection() as conn:
        assert conn.execute('SELECT dispatched_at FROM dashboard_text_messages').fetchone()[0] is not None
    other = store.create_call(None,'other')['call_id']
    enqueue(store,other,'customer','customer','ended','Tin chưa xử lý')
    store.end_customer(other)
    from src.services.dashboard_text import view
    assert view(store,other)[0]['error'] == 'call_ended_before_bot_dispatch'
    assert len(store.transcripts(other)) == 1
    with store._connection() as conn:
        assert conn.execute('SELECT COUNT(*) FROM dashboard_transcript_gaps WHERE call_id=?',(other,)).fetchone()[0] == 1


@pytest.mark.parametrize("channels", [1, 2])
def test_hold_music_preserves_channels_and_frame_duration(tmp_path, monkeypatch, channels):
    import asyncio
    import struct
    from unittest.mock import AsyncMock
    from livekit import rtc
    from src.services.dashboard_voice import DashboardVoice

    path = tmp_path / 'music.wav'
    # Distinct left/right samples catch accidental downmixing or byte loss.
    samples = (1234,) if channels == 1 else (1234, -2345)
    payload = struct.pack('<' + 'h' * channels, *samples) * 480
    with wave.open(str(path), 'wb') as sound:
        sound.setnchannels(channels)
        sound.setsampwidth(2)
        sound.setframerate(24000)
        sound.writeframes(payload)
    check_audio(path)
    monkeypatch.setattr(settings, 'HOLD_MUSIC_PATH', str(path))
    source = Mock()
    source.capture_frame = AsyncMock(side_effect=asyncio.CancelledError)
    source.aclose = AsyncMock()
    factory = Mock(return_value=source)
    monkeypatch.setattr(rtc, 'AudioSource', factory)
    monkeypatch.setattr(rtc.LocalAudioTrack, 'create_audio_track', Mock(return_value=Mock()))
    participant = SimpleNamespace(
        publish_track=AsyncMock(return_value=SimpleNamespace(sid='hold-track')),
        unpublish_track=AsyncMock(),
    )
    voice = DashboardVoice.__new__(DashboardVoice)
    voice.ctx = SimpleNamespace(room=SimpleNamespace(local_participant=participant))
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(voice.hold())
    factory.assert_called_once_with(24000, channels)
    frame = source.capture_frame.call_args.args[0]
    assert frame.num_channels == channels
    assert frame.samples_per_channel == 480
    assert frame.duration == pytest.approx(0.02)
    assert bytes(frame.data) == payload
    participant.unpublish_track.assert_awaited_once_with('hold-track')
    source.aclose.assert_awaited_once()


@pytest.mark.parametrize('channels,width,frames', [(3, 2, 10), (2, 1, 10), (2, 3, 10), (2, 2, 0)])
def test_hold_audio_rejects_unsupported_formats(tmp_path, channels, width, frames):
    path = tmp_path / 'invalid.wav'
    with wave.open(str(path), 'wb') as sound:
        sound.setnchannels(channels)
        sound.setsampwidth(width)
        sound.setframerate(24000)
        sound.writeframes(b'\x00' * channels * width * frames)
    with pytest.raises(ValueError):
        check_audio(path)
