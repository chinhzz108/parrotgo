"""Authenticated account, diagnostics and listen-only dashboard endpoints."""
import asyncio
import hashlib
import json
from fastapi import APIRouter, HTTPException, Request
from src.services.dashboard_admin import AdminService
from src.web.routes.dashboard import resources, read_body, translate

router = APIRouter()


async def context(request, write=False):
    runtime = resources(request)
    session = await asyncio.to_thread(runtime.dashboard_auth.session, request, write=write)
    return runtime, session, AdminService(runtime.dashboard)


async def mutation(request, runtime, session, body, operation):
    fingerprint = hashlib.sha256(json.dumps([request.url.path,body],sort_keys=True).encode()).hexdigest()
    return await asyncio.to_thread(translate, lambda: runtime.dashboard.idempotent(session['email'],request.headers.get('idempotency-key'),fingerprint,operation))


@router.get('/api/dashboard/accounts')
async def accounts(request: Request, query: str='', limit: int=20, offset: int=0):
    _, _, service = await context(request)
    return await asyncio.to_thread(service.accounts, query, limit, offset)


@router.get('/api/dashboard/accounts/{account_id}')
async def account(account_id: str, request: Request, limit: int=20, offset: int=0):
    _, _, service = await context(request)
    return await asyncio.to_thread(service.account, account_id, limit, offset)


@router.post('/api/dashboard/accounts/{account_id}/block')
async def block(account_id: str, request: Request):
    runtime, session, service = await context(request, True)
    body = await read_body(request)
    return await mutation(request,runtime,session,body,lambda:service.block(account_id,body.get('blocked'),session['email']))


@router.get('/api/dashboard/metrics')
async def metrics(request: Request, since: float | None=None, until: float | None=None):
    runtime, _, service = await context(request)
    now = runtime.dashboard.clock()
    result = await asyncio.to_thread(service.metrics, since if since is not None else now-86400, until if until is not None else now)
    result['admission'] = await asyncio.to_thread(runtime.admission.snapshot)
    result['redis_transport_ok'] = runtime.dashboard_transport_ok
    return result


@router.post('/api/dashboard/monitor/start/{call_id}')
async def start_monitor(call_id: str, request: Request):
    runtime, session, service = await context(request, True)
    if runtime.dashboard_demo:
        raise HTTPException(409, 'Demo offline không có audio trực tiếp')
    body = await read_body(request)
    return await mutation(request,runtime,session,body,lambda:service.start_monitor(call_id,session))


@router.post('/api/dashboard/monitor/{monitor_id}/{action}')
async def monitor(monitor_id: str, action: str, request: Request):
    runtime, session, service = await context(request, True)
    if action not in ('token','renew','stop'):
        raise HTTPException(404)
    body = await read_body(request)
    operation = lambda:service.monitor(monitor_id,session,stop=action=='stop')
    if action=='stop':
        return await mutation(request,runtime,session,body,operation)
    result = await asyncio.to_thread(operation)
    if action=='token':
        from src.web.routes.dashboard import livekit_token
        # No publish/subscribe until worker verifies the DB grant and participant.
        result.update(livekit_token(result['room_name'],'monitor-'+monitor_id,'Giám sát'))
    return result
