"""Livekit HTTP routes."""

import os
from datetime import timedelta

from fastapi import APIRouter, HTTPException, Request, Response

from src.config import settings
from src.services.admission import TOKEN_TTL
from src.testing import store as test_store
from src.web.runtime import get_runtime
from src.web.schemas import CreateSessionRequest
from src.services.service_area import service_label

router = APIRouter()


@router.post("/api/livekit/token")
async def generate_livekit_token(payload: CreateSessionRequest, request: Request, response: Response):
    """Generate LiveKit WebRTC access token for low-latency voice pipeline."""
    runtime = get_runtime(request)
    from src.services.customer_auth import ACCOUNT_COOKIE, customer_required, guest_calling
    account, guest = None, False
    if guest_calling():
        # AUTH-01: a signed-in contact account keeps its flow; everyone else calls as a guest (no form).
        if request.cookies.get(ACCOUNT_COOKIE):
            try:
                account = runtime.customer_auth.session(request, write=True, completed=True)
            except HTTPException as exc:
                if exc.status_code != 401:
                    raise
        guest = account is None
    elif customer_required(runtime):
        account = runtime.customer_auth.session(request, write=True, completed=True)
    if guest:
        if runtime.dashboard is None:
            raise HTTPException(503, 'Gọi khách cần bộ lưu cuộc gọi')
        runtime.dashboard_auth.check_origin(request, customer=True)
        if request.headers.get('x-customer-request') != '1':
            raise HTTPException(403, 'Thiếu xác nhận yêu cầu khách')
        if payload.test_run or payload.test_case:
            raise HTTPException(403, 'Công cụ testing không được dùng trong cuộc gọi khách')
    if account:
        runtime.customer_auth.require_available(account['account_id'])
    if account and (payload.test_run or payload.test_case):
        raise HTTPException(403, 'Công cụ testing không được dùng trong cuộc gọi khách')
    if runtime.dashboard_demo and runtime.dashboard is not None:
        raise HTTPException(409, 'Demo offline không cấp token âm thanh thật')
    try:
        from livekit import api
    except ImportError:
        raise HTTPException(
            status_code=500, detail="Thư viện livekit chưa được cài đặt."
        )

    phone = payload.phone.strip() if payload.phone else "0988888888"
    name = payload.name.strip() if payload.name else "Quý khách"
    if account:
        phone, name = account['phone'], account['name']
    if guest:
        # Client-supplied name/phone are never identity or account data; contact is collected in the call.
        phone, name = "", "Quý khách"


    import json
    import uuid

    call_id = uuid.uuid4().hex
    room_name = f"parrotgo-call-{call_id}"
    identity = 'customer-' + call_id if account or runtime.dashboard is not None else f"caller-{phone}"
    if guest:
        identity = 'guest-' + call_id                  # 128-bit server value; never derived from client input

    metadata_data = {"phone": phone, "name": name, "start_typed": payload.start_typed}
    if guest:
        metadata_data['guest'] = True
    if runtime.dashboard is not None and not account:
        from src.services.dashboard_auth import CUSTOMER_COOKIE
        previous_access = request.cookies.get(CUSTOMER_COOKIE)
        if previous_access:
            try:
                previous = runtime.dashboard.restore_call(previous_access)
                with runtime.dashboard._connection() as conn:
                    row = conn.execute('SELECT session_id FROM dashboard_calls WHERE call_id=?', (previous,)).fetchone()
                if row and row['session_id']:
                    metadata_data['resume_access_session'] = row['session_id']
            except Exception:
                pass  # Invalid old access grants no restore scope.
    if account:
        metadata_data['account_id'] = account['account_id']
    if payload.test_run or payload.test_case:
        try:
            test_store.test_db(payload.test_run or "", payload.test_case or "")
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(400, str(exc))
        metadata_data.update(test_run=payload.test_run, test_case=payload.test_case)
    metadata = json.dumps(metadata_data, ensure_ascii=False)

    api_key = os.getenv("LIVEKIT_API_KEY", "devkey")
    api_secret = os.getenv("LIVEKIT_API_SECRET", "secret")
    ws_url = os.getenv("LIVEKIT_URL", "ws://127.0.0.1:7880")

    replacement_room = None
    if runtime.dashboard is not None:
        from src.services.dashboard_auth import CUSTOMER_COOKIE
        access = request.cookies.get(CUSTOMER_COOKIE)
        if access:
            try:
                previous_call = runtime.dashboard.restore_call(access)
                with runtime.dashboard._connection() as conn:
                    old = conn.execute("SELECT r.room_name,c.account_id FROM dashboard_rooms r JOIN dashboard_calls c USING(call_id) WHERE c.call_id=? AND c.lifecycle='ended' ORDER BY r.created_at DESC LIMIT 1", (previous_call,)).fetchone()
                    live = conn.execute("SELECT 1 FROM dashboard_calls WHERE call_id=? AND lifecycle!='ended' AND account_id IS NULL", (previous_call,)).fetchone()
                if old and not account and old['account_id'] is None:
                    replacement_room = old['room_name']
            except Exception:
                live = None
            if guest and live:
                raise HTTPException(409, {'code': 'guest_call_active', 'message': 'Trình duyệt này đang có một cuộc gọi. Vui lòng kết thúc cuộc gọi đó trước.'})
    if guest:
        from src.services.request_metadata import connection_metadata
        runtime.customer_auth.guest_limit(connection_metadata(request)[0])
    runtime.reserve_user("pending_voice", TOKEN_TTL, room_name, account_id=account['account_id'] if account else None, **({'replaces': replacement_room} if replacement_room else {}))
    try:
        token = (
            api.AccessToken(api_key=api_key, api_secret=api_secret)
            .with_ttl(timedelta(seconds=TOKEN_TTL))
            .with_identity(identity)
            .with_name(name)
            .with_metadata(metadata)
            .with_grants(
                api.VideoGrants(
                    room_join=True,
                    room=room_name,
                    can_publish=True,
                    can_subscribe=True,
                )
            )
            .to_jwt()
        )
    except Exception:
        runtime.admission.release(room_name, "pending_voice")
        raise

    dashboard_data = {}
    if runtime.dashboard is not None and not (payload.test_run or payload.test_case):
        try:
            created = runtime.dashboard.create_call(None, room_name, {'phone': phone, 'name': name, 'slots': {}})
            if account:
                with runtime.dashboard._connection(write=True) as conn:
                    conn.execute('UPDATE dashboard_calls SET account_id=?,owner_auth_hash=? WHERE call_id=?', (account['account_id'], account['secret_hash'], created['call_id']))
                from src.services.request_metadata import connection_metadata
                from src.services.dashboard_admin import AdminService
                AdminService(runtime.dashboard).record_connection(account['account_id'], created['call_id'], *connection_metadata(request))
            elif metadata_data.get('resume_access_session'):
                with runtime.dashboard._connection(write=True) as conn:
                    conn.execute('UPDATE dashboard_calls SET resume_session_id=? WHERE call_id=?', (metadata_data['resume_access_session'], created['call_id']))
            from src.services.dashboard_auth import CUSTOMER_COOKIE
            response.set_cookie(CUSTOMER_COOKIE, created['access_token'], max_age=86400, httponly=True,
                                secure=settings.CUSTOMER_ORIGIN.startswith('https://'), samesite='lax')
            dashboard_data = created
        except Exception:
            runtime.admission.release(room_name, 'pending_voice')
            raise
    return {
        **dashboard_data,
        "token": token,
        "url": ws_url,
        "room_name": room_name,
        "identity": identity,
        "name": name,
        "phone": phone,
        "service_area": service_label(),
        "answer_wait_seconds": settings.ANSWER_WAIT_SECONDS,
    }


@router.delete("/api/livekit/reservations/{room_name}")
async def cancel_voice_reservation(room_name: str, request: Request):
    runtime = get_runtime(request)
    from src.services.customer_auth import customer_required
    if customer_required(runtime):
        with runtime.dashboard._connection() as conn:
            row = conn.execute('SELECT call_id FROM dashboard_rooms WHERE room_name=?', (room_name,)).fetchone()
        if row is None:
            raise HTTPException(404)
        runtime.customer_auth.own_call(request, row['call_id'], write=True)
    # Active calls are released only by the worker after it stops processing.
    if runtime.dashboard is not None:
        with runtime.dashboard._connection() as conn:
            row = conn.execute('SELECT call_id FROM dashboard_rooms WHERE room_name=?', (room_name,)).fetchone()
        if row:
            runtime.dashboard.end_customer(row['call_id'])
    # Persist cancellation even if the worker raced us and already claimed voice.
    # Never release voice here: only its worker may release after stopping work.
    runtime.admission.release(room_name, "pending_voice")
    return {"status": "success", "released": not runtime.admission.is_active(room_name, 'voice')}
