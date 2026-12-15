"""Operator and customer dashboard HTTP adapters."""
import asyncio
import csv
import hashlib
import io
import json
import secrets
import uuid
from datetime import timedelta
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from src.config import settings
from src.db.dashboard_store import DashboardConflict, DashboardNotFound
from src.services.dashboard_auth import COOKIE, CUSTOMER_COOKIE, digest
from src.web.runtime import get_runtime

router = APIRouter()


async def read_body(request):
    raw = await request.body()
    if len(raw) > 65536:
        raise HTTPException(413, 'Yêu cầu quá lớn')
    try:
        body = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(422, 'JSON không hợp lệ') from exc
    if not isinstance(body, dict):
        raise HTTPException(422, 'Yêu cầu phải là object')
    if 'revision' in body and (type(body['revision']) is not int or body['revision'] < 0):
        raise HTTPException(422, 'Revision không hợp lệ')
    if 'payload' in body and not isinstance(body['payload'], dict):
        raise HTTPException(422, 'Nháp phải là object')
    return body


def resources(request):
    runtime = get_runtime(request)
    if runtime.dashboard is None:
        raise HTTPException(404, 'Dashboard chưa bật')
    if runtime.dashboard_demo and (not request.client or request.client.host not in ('127.0.0.1', '::1', 'localhost', 'testclient')):
        raise HTTPException(403, 'Demo chỉ chạy trên loopback')
    return runtime


def cookie(response, name, value, age=43200):
    response.set_cookie(name, value, max_age=age, httponly=True, secure=settings.APP_ENV == 'production' or settings.DASHBOARD_ORIGIN.startswith('https://'), samesite='lax')


def translate(operation):
    try:
        return operation()
    except DashboardConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except DashboardNotFound as exc:
        raise HTTPException(404, 'Không tìm thấy hồ sơ') from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get('/dashboard')
async def page(request: Request):
    resources(request)
    return FileResponse(Path(__file__).parents[1]/'static'/'dashboard.html', headers={'Cache-Control': 'no-store'})


@router.get('/api/auth/login')
async def login(request: Request):
    runtime = resources(request)
    state, url = runtime.dashboard_auth.begin()
    response = RedirectResponse(url, status_code=303)
    cookie(response, 'parrotgo_oauth', state, 300)
    return response


@router.get('/api/auth/config')
async def auth_config(request: Request):
    return {'demo': resources(request).dashboard_demo}


@router.get('/api/auth/callback')
async def oauth_callback(request: Request, state: str = '', code: str = ''):
    runtime = resources(request)
    if not state or not secrets.compare_digest(state, request.cookies.get('parrotgo_oauth', '')):
        raise HTTPException(403, 'OAuth state không hợp lệ')
    try:
        secret, _ = await runtime.dashboard_auth.exchange(state, code)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, 'Google đăng nhập thất bại; vui lòng thử lại') from exc
    response = RedirectResponse('/' if settings.APP_ENV == 'production' else '/dashboard', status_code=303)
    cookie(response, COOKIE, secret)
    response.delete_cookie('parrotgo_oauth')
    return response


@router.post('/api/auth/demo')
async def demo_login(request: Request):
    runtime = resources(request)
    if not runtime.dashboard_demo:
        raise HTTPException(404)
    runtime.dashboard_auth.check_origin(request)
    secret, csrf = runtime.dashboard_auth.create_session('operator@example.test')
    response = Response(json.dumps({'csrf': csrf}), media_type='application/json')
    cookie(response, COOKIE, secret)
    return response


@router.get('/api/auth/session')
async def auth_session(request: Request):
    runtime = resources(request)
    session = await asyncio.to_thread(runtime.dashboard_auth.session, request)
    return {'email': session['email'], 'csrf': session['csrf'], 'expires_at': session['expires_at'], 'demo': runtime.dashboard_demo,
            'transport_ok': runtime.dashboard_transport_ok}


@router.post('/api/auth/logout')
async def logout(request: Request):
    runtime = resources(request)
    session = await asyncio.to_thread(runtime.dashboard_auth.session, request, write=True)
    with runtime.dashboard._connection(write=True) as conn:
        conn.execute('DELETE FROM dashboard_auth WHERE secret_hash=?', (session['secret_hash'],))
    response = Response('{}', media_type='application/json')
    response.delete_cookie(COOKIE)
    return response


@router.get('/api/dashboard/calls')
async def calls(request: Request, tab: str='waiting', query: str='', since: float | None=None, until: float | None=None, limit: int=20, offset: int=0):
    runtime = resources(request)
    await asyncio.to_thread(runtime.dashboard_auth.session, request)
    return await asyncio.to_thread(translate, lambda: runtime.dashboard.list_calls(tab, query=query, since=since, until=until, limit=limit, offset=offset))


@router.get('/api/dashboard/calls/{call_id}')
async def detail(call_id: str, request: Request, after_id: int=0):
    runtime = resources(request)
    await asyncio.to_thread(runtime.dashboard_auth.session, request)
    def read():
        result = runtime.dashboard.detail(call_id)
        if after_id < 0:
            raise ValueError('Transcript cursor must be nonnegative')
        # Re-read the cursor row: an interim may have finalized with the same ID.
        result['transcripts'] = runtime.dashboard.transcripts(call_id, after_id=max(0,after_id-1), limit=1000, include_interim=True)
        result['booking'] = runtime.dashboard.booking(call_id)
        with runtime.dashboard._connection() as conn:
            result['connections'] = [dict(r) for r in conn.execute('SELECT ip,agent,created_at FROM customer_connections WHERE call_id=? AND created_at>=? ORDER BY created_at,id', (call_id,runtime.dashboard.clock()-30*86400))]
        with runtime.dashboard._connection() as conn:
            result['gaps'] = [dict(r) for r in conn.execute('SELECT * FROM dashboard_transcript_gaps WHERE call_id=?', (call_id,))]
            result['audit'] = [dict(r) for r in conn.execute('SELECT * FROM dashboard_booking_audit WHERE call_id=? ORDER BY id', (call_id,))]
        return result
    return await asyncio.to_thread(translate, read)


@router.get('/api/dashboard/transcripts/{call_id}')
async def transcripts(call_id: str, request: Request, after_id: int=0, limit: int=200):
    runtime = resources(request)
    await asyncio.to_thread(runtime.dashboard_auth.session, request)
    return await asyncio.to_thread(translate, lambda: runtime.dashboard.transcripts(call_id, after_id=after_id, limit=limit))


@router.post('/api/dashboard/presence')
async def presence(request: Request):
    runtime = resources(request)
    session = await asyncio.to_thread(runtime.dashboard_auth.session, request, write=True)
    body = await read_body(request)
    await asyncio.to_thread(translate, lambda: runtime.dashboard.heartbeat('operator:'+session['email'], body.get('status','ready')))
    return {'ok': True}


@router.post('/api/dashboard/address')
async def address(request: Request):
    runtime = resources(request)
    await asyncio.to_thread(runtime.dashboard_auth.session, request, write=True)
    body = await read_body(request)
    if len(body.get('raw','')) > 1000 or body.get('role','pickup') not in ('pickup','destination','stopover'):
        raise HTTPException(422, 'Địa chỉ không hợp lệ')
    return await asyncio.to_thread(translate, lambda: runtime.dashboard_booking.address(body['raw'], body.get('role','pickup')))


def livekit_token(room, identity, name):
    from livekit import api
    import os
    key, secret = os.getenv('LIVEKIT_API_KEY'), os.getenv('LIVEKIT_API_SECRET')
    if not key or not secret:
        raise HTTPException(503, 'LiveKit chưa được cấu hình')
    operator = identity.startswith(('operator-', 'monitor-'))
    token = api.AccessToken(key, secret).with_identity(identity).with_name(name).with_ttl(timedelta(seconds=60)).with_grants(
        api.VideoGrants(room_join=True, room=room, can_publish=not operator, can_publish_data=False, can_subscribe=not operator)).to_jwt()
    return {'token': token, 'url': os.getenv('LIVEKIT_URL','ws://127.0.0.1:7880'), 'room_name':room}


@router.post('/api/dashboard/calls/{call_id}/{action}')
async def control(call_id: str, action: str, request: Request):
    runtime = resources(request)
    session = await asyncio.to_thread(runtime.dashboard_auth.session, request, write=True)
    body = await read_body(request)
    store, email = runtime.dashboard, session['email']
    device, token = body.get('device',''), body.get('claim_token','')
    if not device or len(device)>128:
        raise HTTPException(422, 'Thiếu mã thiết bị')
    fingerprint = hashlib.sha256(json.dumps([call_id,action,body],sort_keys=True).encode()).hexdigest()
    if action != 'token':
        cached = await asyncio.to_thread(translate,lambda:store.replay(email,request.headers.get('idempotency-key'),fingerprint))
        if cached is not None:
            return cached
    validated = None
    if action in ('confirm','modify'):
        await asyncio.to_thread(translate,lambda:store.ownership(call_id,email,device,body.get('claim_token')))
        validated = await asyncio.to_thread(translate,lambda:runtime.dashboard_booking.validate(body.get('payload',{})))
    def operate():
        if action == 'claim':
            token = store.claim(call_id,email,device)
            command = store.command(call_id,'takeover',{'email':email,'device':device,'token':token})
            return {'claim_token':token,'command_id':command}
        if action == 'release':
            store.release_claim(call_id,email,device,body['claim_token'])
        elif action == 'token':
            token = store.owner_token(call_id,email,device)
            call = store.ownership(call_id,email,device,token)
            room = next(r['room_name'] for r in reversed(store.detail(call_id)['rooms']) if r['ended_at'] is None)
            if runtime.dashboard_demo:
                return {'demo':True, 'claim_token':token, 'room_name':room}
            return {**livekit_token(room, 'operator-'+device, email), 'claim_token':token}
        elif action == 'draft':
            return {'revision':store.save_draft(call_id,email,device,body['claim_token'],body['payload'],body['revision'])}
        elif action == 'text':
            from src.services.dashboard_text import enqueue
            return enqueue(store, call_id, email, 'operator', body.get('message_id'), body.get('text'), owner=(email,device,body['claim_token']))
        elif action in ('confirm','modify','cancel'):
            return runtime.dashboard_booking.commit(call_id,email,device,body['claim_token'],action,body.get('payload',{}),body['revision'],body.get('reason',''),validated=validated)
        elif action == 'finish':
            store.finish_call(call_id,email,device,body['claim_token'],body['outcome'])
            store.command(call_id,'end',{})
        elif action == 'transfer':
            old = store.owner_token(call_id,email,store.detail(call_id)['owner_device'])
            if body.get('confirmed') is not True:
                raise ValueError('Cần xác nhận chuyển thiết bị')
            old_device = store.detail(call_id)['owner_device']
            token = store.move_device(call_id,email,old_device,old,device)
            command = store.command(call_id,'takeover',{'email':email,'device':device,'token':token,'old_device':old_device})
            return {'claim_token':token,'command_id':command}
        elif action == 'invite':
            return {'invite_id':store.invite_callback(call_id,email,device)}
        elif action == 'close':
            store.close_request(call_id)
        elif action == 'demo':
            if not runtime.dashboard_demo:
                raise HTTPException(404)
            scenario = body.get('scenario')
            with store._connection(write=True) as conn:
                if scenario == 'wait_timeout':
                    conn.execute('UPDATE dashboard_requests SET wait_deadline=? WHERE call_id=?', (store.clock()-1,call_id))
                elif scenario == 'grace_timeout':
                    conn.execute("UPDATE dashboard_calls SET reconnect_deadline=? WHERE call_id=? AND lifecycle='reconnecting'", (store.clock()-1,call_id))
                elif scenario == 'invite_timeout':
                    conn.execute("UPDATE dashboard_invites SET expires_at=? WHERE call_id=? AND status='pending'", (store.clock()-1,call_id))
                elif scenario == 'stt_error':
                    room = store.detail(call_id)['rooms'][-1]['room_name']
                    store.record_transcript_gap(call_id,room,'demo-track',store.clock(),'demo_stt_failure')
                elif scenario == 'disconnect':
                    store.operator_disconnected(call_id,email,device,body['claim_token'])
                else:
                    raise ValueError('Kịch bản demo không hợp lệ')
                store._expire(conn,store.clock())
        else:
            raise HTTPException(404)
        return {'ok':True}
    # Token refresh is deliberately not cached: ownership must be checked every time.
    if action == 'token':
        return await asyncio.to_thread(translate, operate)
    return await asyncio.to_thread(translate, lambda: store.idempotent(email,request.headers.get('idempotency-key'),fingerprint,operate))


def _tasks(runtime):
    from src.db.operator_tasks import OperatorTasks
    return OperatorTasks(runtime.dashboard)


def translate_task(operation):
    from src.db.operator_tasks import TaskConflict, TaskNotFound
    try:
        return translate(operation)
    except TaskConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except TaskNotFound as exc:
        raise HTTPException(404, 'Không tìm thấy công việc') from exc


@router.get('/api/dashboard/tasks')
async def task_inbox(request: Request, view: str='open', limit: int=50):
    """Sprint 04: every received booking and follow-up request, for operator handling."""
    runtime = resources(request)
    session = await asyncio.to_thread(runtime.dashboard_auth.session, request)
    return await asyncio.to_thread(translate_task, lambda: _tasks(runtime).list(view, session['email'], limit))


@router.get('/api/dashboard/tasks/{task_id}')
async def task_detail(task_id: str, request: Request):
    runtime = resources(request)
    await asyncio.to_thread(runtime.dashboard_auth.session, request)
    return await asyncio.to_thread(translate_task, lambda: _tasks(runtime).detail(task_id))


@router.post('/api/dashboard/tasks/{task_id}/{action}')
async def task_action(task_id: str, action: str, request: Request):
    runtime = resources(request)
    session = await asyncio.to_thread(runtime.dashboard_auth.session, request, write=True)
    body = await read_body(request)
    email, tasks, version = session['email'], _tasks(runtime), body.get('version')
    operations = {
        'assign': lambda: tasks.assign(task_id, email, version),
        'release': lambda: tasks.release(task_id, email, version),
        'status': lambda: tasks.set_status(task_id, email, version, body.get('status')),
        'note': lambda: tasks.note(task_id, email, version, body.get('text')),
        'resolve': lambda: tasks.resolve(task_id, email, version, body.get('outcome'), body.get('note', '')),
    }
    # Product readiness P2: explicit, confirmed booking lifecycle actions taken from a task.
    from src.services.booking_operations import BookingOperations
    booking_ops = BookingOperations(runtime.dashboard, runtime.dashboard_booking)
    if action == 'modify_booking':
        prepared = await asyncio.to_thread(translate_task, lambda: booking_ops.prepare_changes(body.get('changes')))
        operations[action] = lambda: booking_ops.modify(task_id, email, version, body.get('booking_revision'), prepared,
                                                        body.get('reason'), body.get('confirmed'))
    elif action == 'cancel_booking':
        operations[action] = lambda: booking_ops.cancel(task_id, email, version, body.get('booking_revision'),
                                                        body.get('reason'), body.get('confirmed'))
    elif action == 'reject_request':
        operations[action] = lambda: booking_ops.reject(task_id, email, version, body.get('reason'))
    if action not in operations:
        raise HTTPException(404)
    fingerprint = hashlib.sha256(json.dumps(['task', task_id, action, body], sort_keys=True).encode()).hexdigest()
    return await asyncio.to_thread(translate_task, lambda: runtime.dashboard.idempotent(
        email, request.headers.get('idempotency-key'), fingerprint, operations[action]))


@router.get('/api/dashboard/export.csv')
async def export(request: Request, tab: str='history', query: str='', since: float | None=None, until: float | None=None):
    runtime = resources(request)
    await asyncio.to_thread(runtime.dashboard_auth.session, request)
    output = io.StringIO()
    columns = ['call_id','created_at','lifecycle','request_status','customer_phone','customer_name','booking_id','order_status','vehicle_type','pickup_time','pickup','destination','booking_revision','outcome']
    writer = csv.DictWriter(output,fieldnames=columns)
    writer.writeheader()
    offset = 0
    while True:
        rows = translate(lambda: runtime.dashboard.list_calls(tab,query=query,since=since,until=until,limit=200,offset=offset))
        for row in rows:
            safe = {}
            for key in columns:
                value = str(row.get(key) or '')
                if value.lstrip().startswith(('=','+','-','@')) or value.startswith(('\t','\r','\n')):
                    value = "'"+value
                safe[key] = value
            writer.writerow(safe)
        if len(rows)<200:
            break
        offset += 200
    return Response('\ufeff'+output.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="parrotgo.csv"','Cache-Control':'no-store'})


async def event_stream(request, runtime, customer=None):
    if 'last-event-id' not in request.headers:
        cursor = await asyncio.to_thread(runtime.dashboard.event_cursor)
        # The client refreshes its views after this checkpoint. Events committed
        # during that read are still replayed, so initial synchronization has no gap.
        yield f'id: {cursor}\nevent: sync\ndata: {{}}\n\n'
    else:
        try:
            cursor = max(0,int(request.headers.get('last-event-id','0')))
        except ValueError:
            cursor=0
    while not await request.is_disconnected():
        if customer is None:
            try:
                await asyncio.to_thread(runtime.dashboard_auth.session, request)
            except HTTPException:
                yield 'event: auth_expired\ndata: {}\n\n'
                return
        else:
            try:
                if await asyncio.to_thread(runtime.dashboard_auth.customer, request) != customer:
                    return
            except (HTTPException, DashboardNotFound):
                yield 'event: auth_expired\ndata: {}\n\n'
                return
        events = await asyncio.to_thread(runtime.dashboard.events, after_sequence=cursor)
        for event in events:
            cursor = event['sequence']
            if customer is not None and event['call_id'] != customer:
                continue
            # Only invalidation metadata is sent; authorized clients fetch views.
            yield f'id: {cursor}\nevent: update\ndata: '+json.dumps({'call_id':event['call_id'],'topic':event['topic']})+'\n\n'
        yield ': heartbeat\n\n'
        await asyncio.sleep(1)


@router.get('/api/dashboard/events')
async def events(request: Request):
    runtime = resources(request)
    await asyncio.to_thread(runtime.dashboard_auth.session, request)
    return StreamingResponse(event_stream(request,runtime),media_type='text/event-stream',headers={'Cache-Control':'no-store','X-Accel-Buffering':'no'})


@router.get('/api/dashboard/export.zip')
async def export_archive(request: Request, call_id: str | None=None, tab: str='history', query: str='', since: float | None=None, until: float | None=None):
    runtime = resources(request)
    await asyncio.to_thread(runtime.dashboard_auth.session, request)
    from src.services.dashboard_export import export_zip, chunks
    file = await asyncio.to_thread(translate, lambda: export_zip(runtime.dashboard, call_id=call_id, tab=tab, query=query, since=since, until=until))
    return StreamingResponse(chunks(file), media_type='application/zip', headers={'Content-Disposition':'attachment; filename="parrotgo.zip"','Cache-Control':'no-store'})


@router.get('/api/customer/status')
async def customer_status(request: Request):
    runtime = resources(request)
    def read():
        call_id = translate(lambda: runtime.dashboard_auth.customer(request))
        call = runtime.dashboard.detail(call_id)
        return {'call_id':call_id,'lifecycle':call['lifecycle'],'request':call['request'], 'invite':runtime.dashboard.pending_invite(call_id), 'demo':runtime.dashboard_demo}
    return await asyncio.to_thread(read)


@router.get('/api/customer/booking')
async def customer_booking(request: Request):
    """Booking summary after a page reload. Only a signed-in account that owns the call may read it."""
    runtime = resources(request)
    def read():
        call_id = translate(lambda: runtime.dashboard_auth.customer(request))
        from src.services.customer_auth import customer_required
        account = runtime.customer_auth.own_call(request, call_id) if customer_required(runtime) else None
        if account is None:
            # Guests, unauthenticated sessions, and a phone number or reference alone never recover booking details.
            raise HTTPException(404, 'Không tìm thấy đơn')
        from src.services.customer_booking import booking_summary
        summary = booking_summary(runtime.dashboard, call_id)
        if summary is None:
            raise HTTPException(404, 'Không tìm thấy đơn')
        return summary
    summary = await asyncio.to_thread(read)
    return JSONResponse(summary, headers={'Cache-Control': 'no-store'})


@router.get('/api/customer/messages')
async def customer_messages(request: Request, after_id: int=0):
    runtime = resources(request)
    call_id = await asyncio.to_thread(translate, lambda: runtime.dashboard_auth.customer(request))
    from src.services.dashboard_text import view
    return await asyncio.to_thread(view, runtime.dashboard, call_id, max(0, after_id))


@router.get('/api/customer/events')
async def customer_events(request: Request):
    runtime = resources(request)
    call_id = await asyncio.to_thread(translate, lambda: runtime.dashboard_auth.customer(request))
    return StreamingResponse(event_stream(request,runtime,call_id),media_type='text/event-stream',headers={'Cache-Control':'no-store','X-Accel-Buffering':'no'})


@router.post('/api/customer/{action}')
async def customer_action(action: str, request: Request):
    runtime = resources(request)
    runtime.dashboard_auth.check_origin(request, customer=True)
    if request.headers.get('x-customer-request') != '1':
        raise HTTPException(403, 'Thiếu xác nhận yêu cầu khách')
    body = await read_body(request)
    if action == 'restore':
        restored = translate(lambda:runtime.dashboard.restore_call(body.get('access_token','')))
        from src.services.customer_auth import customer_required, guest_calling
        if customer_required(runtime) or guest_calling():
            account = runtime.customer_auth.own_call(request, restored, access_token=body.get('access_token', ''))
            if account is None and runtime.dashboard.detail(restored)['lifecycle'] == 'ended':
                raise HTTPException(410, 'Cuộc gọi đã kết thúc')        # AUTH-01: no guest replay after the call
            if account:
                from src.services.dashboard_admin import AdminService
                from src.services.request_metadata import connection_metadata
                await asyncio.to_thread(AdminService(runtime.dashboard).record_connection, account['account_id'], restored, *connection_metadata(request))
        response=Response('{}',media_type='application/json')
        cookie(response,CUSTOMER_COOKIE,body['access_token'],86400)
        return response
    call_id = await asyncio.to_thread(translate, lambda:runtime.dashboard_auth.customer(request,write=True))
    reserved_rooms = []
    def operate():
        if action == 'heartbeat':
            runtime.dashboard.heartbeat('customer:'+call_id,'online')
            from src.services.customer_auth import customer_required
            if customer_required(runtime):
                account = runtime.customer_auth.own_call(request, call_id)
                if account:
                    from src.services.dashboard_admin import AdminService
                    from src.services.request_metadata import connection_metadata
                    AdminService(runtime.dashboard).record_connection(account['account_id'], call_id, *connection_metadata(request))
        elif action == 'text':
            from src.services.dashboard_text import enqueue
            return enqueue(runtime.dashboard, call_id, 'customer:'+call_id, 'customer', body.get('message_id'), body.get('text'))
        elif action == 'cancel':
            runtime.dashboard.cancel_request(request.cookies[CUSTOMER_COOKIE])
            runtime.dashboard.command(call_id,'end',{})
        elif action == 'handoff':
            runtime.dashboard.request_handoff(call_id,'customer_requested')
            runtime.dashboard.command(call_id,'wait',{})
        elif action == 'answer':
            if not body.get('accept'):
                return runtime.dashboard.answer_invite(call_id,body['invite_id'],False)
            room='parrotgo-callback-'+uuid.uuid4().hex
            from src.services.customer_auth import customer_required
            account = runtime.customer_auth.own_call(request, call_id) if customer_required(runtime) else None
            if account:
                runtime.customer_auth.require_available(account['account_id'])
            runtime.reserve_user('pending_voice',60,room, account_id=account['account_id'] if account else None)
            reserved_rooms.append(room)
            try:
                result=runtime.dashboard.answer_invite(call_id,body['invite_id'],True,room)
                if runtime.dashboard_demo:
                    call=runtime.dashboard.detail(call_id)
                    token=runtime.dashboard.owner_token(call_id,call['owner_email'],call['owner_device'])
                    runtime.dashboard.acknowledge_claim(call_id,call['owner_email'],call['owner_device'],token)
                    runtime.admission.release(room,'pending_voice')
                    return {**result,'demo':True}
                return {**result,**livekit_token(room,'customer-'+call_id,'Khách hàng')}
            except Exception:
                runtime.admission.release(room,'pending_voice')
                raise
        else:
            raise HTTPException(404)
        return {'ok':True}
    if action == 'heartbeat':
        return await asyncio.to_thread(translate, operate)
    fingerprint=hashlib.sha256(json.dumps([action,body],sort_keys=True).encode()).hexdigest()
    try:
        return await asyncio.to_thread(translate,lambda:runtime.dashboard.idempotent('customer:'+call_id,request.headers.get('idempotency-key'),fingerprint,operate))
    except Exception as exc:
        for room in reserved_rooms:
            runtime.admission.release(room,'pending_voice')
        if isinstance(exc, HTTPException) and isinstance(exc.detail, dict) and exc.detail.get('code')=='account_call_active':
            # The reservation attempt was inside idempotency's rolled-back transaction.
            from src.services.dashboard_admin import AdminService
            await asyncio.to_thread(AdminService(runtime.dashboard).observe, 'account_call_active')
        raise


@router.post('/api/dashboard/demo/call')
async def demo_call(request: Request):
    runtime=resources(request)
    await asyncio.to_thread(runtime.dashboard_auth.session, request, write=True)
    if not runtime.dashboard_demo:
        raise HTTPException(404)
    room = 'demo-'+uuid.uuid4().hex
    created=runtime.dashboard.create_call(None,room,{'phone':'0900000000','name':'Khách thử','slots':{
        'pickup':{'raw':'15 Lê Văn Lương, Hà Nội','status':'extracted'},
        'destination':{'raw':'12 Cầu Giấy, Hà Nội','status':'extracted'}}})
    runtime.dashboard.append_transcript(created['call_id'],room,'demo-hello','customer','demo-track','Tôi muốn gặp tổng đài viên để đặt xe.',is_final=True,occurred_at=runtime.dashboard.clock())
    runtime.dashboard.heartbeat('customer:'+created['call_id'],'online')
    runtime.dashboard.request_handoff(created['call_id'],'Demo: khách cần tổng đài viên')
    return created


@router.get('/dashboard-demo-customer')
async def demo_customer_page(request: Request):
    runtime = resources(request)
    if not runtime.dashboard_demo:
        raise HTTPException(404)
    return FileResponse(Path(__file__).parents[1]/'static'/'dashboard_customer_demo.html')


@router.get('/api/dashboard/readiness')
async def readiness(request: Request):
    runtime = resources(request)
    await asyncio.to_thread(runtime.dashboard_auth.session, request)
    runtime.dashboard.check_schema()
    with runtime.dashboard._connection() as conn:
        pending = conn.execute('SELECT COUNT(*) FROM dashboard_outbox WHERE published_at IS NULL').fetchone()[0]
        commands = conn.execute('SELECT COUNT(*) FROM dashboard_commands WHERE completed_at IS NULL').fetchone()[0]
        text_pending = conn.execute('SELECT COUNT(*) FROM dashboard_text_messages WHERE dispatched_at IS NULL').fetchone()[0]
    audio_ok = runtime.dashboard_demo
    if not runtime.dashboard_demo:
        from src.cli.production import check_audio
        try:
            check_audio(settings.HOLD_MUSIC_PATH)
            audio_ok = True
        except (OSError, ValueError, EOFError):
            pass
    from src.services import handoff_metrics
    handoff = await asyncio.to_thread(runtime.dashboard.handoff_backlog)
    return {'transport_ok': runtime.dashboard_transport_ok, 'pending_outbox': pending,
            'pending_commands':commands, 'pending_text':text_pending, 'hold_music_ok':audio_ok,
            'demo': runtime.dashboard_demo, 'handoff': {**handoff, **handoff_metrics.snapshot()}}


@router.get('/api/dashboard/demo/music')
async def demo_music(request: Request):
    runtime = resources(request)
    await asyncio.to_thread(runtime.dashboard_auth.session, request)
    if not runtime.dashboard_demo:
        raise HTTPException(404)
    path = Path(settings.HOLD_MUSIC_PATH)
    if not path.is_file():
        raise HTTPException(503, 'Chưa tạo nhạc mẫu demo')
    return FileResponse(path,media_type='audio/wav')

