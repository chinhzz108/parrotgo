"""Contact identity sessions with host-only cookies; retired OAuth returns Gone."""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool
from src.config import settings
from src.services.customer_auth import ACCOUNT_COOKIE
from src.web.routes.dashboard import read_body
from src.web.runtime import get_runtime

router = APIRouter()


def auth(request):
    runtime = get_runtime(request)
    if not hasattr(runtime, 'customer_auth'):
        raise HTTPException(503, 'Đăng nhập khách chưa được cấu hình')
    return runtime.customer_auth


def cookie(response, name, value, age=43200):
    response.set_cookie(name, value, max_age=age, httponly=True, secure=settings.CUSTOMER_ORIGIN.startswith('https://'), samesite='lax', path='/')


@router.get('/api/customer-auth/login')
async def login(request: Request):
    raise HTTPException(410, 'Vui lòng đăng nhập bằng tên và số điện thoại')


@router.post('/api/customer-auth/contact')
async def contact(request: Request):
    service = auth(request)
    service.check_origin(request, customer=True)
    if request.headers.get('x-customer-request') != '1':
        raise HTTPException(403, 'Thiếu xác nhận yêu cầu khách')
    body = await read_body(request)
    from src.services.request_metadata import connection_metadata
    ip, agent = connection_metadata(request)
    secret = await run_in_threadpool(service.contact_session, body.get('name'), body.get('phone'), ip=ip, agent=agent)
    response = JSONResponse({'completed': True})
    cookie(response, ACCOUNT_COOKIE, secret)
    return response


@router.get('/api/customer-auth/callback')
async def callback(request: Request, state: str='', code: str=''):
    raise HTTPException(410, 'Đăng nhập Google khách đã được gỡ bỏ')


@router.get('/api/customer-auth/session')
async def session(request: Request):
    row = auth(request).session(request)
    return {k: row[k] for k in ('account_id', 'name', 'phone', 'csrf', 'expires_at', 'blocked')} | {'completed': row['admitted_at'] is not None}


@router.post('/api/customer-auth/profile')
async def profile(request: Request):
    service = auth(request)
    row = service.session(request, write=True)
    body = await read_body(request)
    return service.complete(row['account_id'], body.get('phone'))


@router.post('/api/customer-auth/logout')
async def logout(request: Request):
    service = auth(request)
    row = service.session(request, write=True)
    with service.store._connection(write=True) as conn:
        conn.execute('DELETE FROM customer_auth WHERE secret_hash=?', (row['secret_hash'],))
    response = Response('{}', media_type='application/json')
    response.delete_cookie(ACCOUNT_COOKIE)
    response.delete_cookie('parrotgo_customer')
    return response
