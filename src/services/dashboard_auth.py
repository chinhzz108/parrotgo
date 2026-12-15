"""Server-side Google sessions; no bearer secrets in URLs or event payloads."""
import base64
import hashlib
import secrets
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException, Request
from src.config import settings

COOKIE = 'parrotgo_operator'
CUSTOMER_COOKIE = 'parrotgo_customer'


def digest(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


class DashboardAuth:
    def __init__(self, store, config=settings):
        self.store, self.config = store, config

    def allowed(self, email):
        return email.lower() in {e.strip().lower() for e in self.config.DASHBOARD_ALLOWED_EMAILS.split(',') if e.strip()}

    def create_session(self, email):
        if not self.allowed(email):
            raise HTTPException(403, 'Email không được phép truy cập')
        secret, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        with self.store._connection(write=True) as conn:
            conn.execute('INSERT INTO dashboard_auth VALUES (?,?,?,?)', (digest(secret), email.lower(), csrf, self.store.clock()+43200))
        return secret, csrf

    def session(self, request: Request, *, write=False):
        with self.store._connection() as conn:
            row = conn.execute('SELECT * FROM dashboard_auth WHERE secret_hash=? AND expires_at>?',
                               (digest(request.cookies.get(COOKIE, '')), self.store.clock())).fetchone()
        if not row or not self.allowed(row['email']):
            raise HTTPException(401, 'Vui lòng đăng nhập')
        if write:
            self.check_origin(request)
            if not secrets.compare_digest(request.headers.get('x-csrf-token', ''), row['csrf']):
                raise HTTPException(403, 'CSRF không hợp lệ')
        return dict(row)

    def check_origin(self, request, *, customer=False):
        expected = self.config.CUSTOMER_ORIGIN if customer else self.config.DASHBOARD_ORIGIN
        if request.headers.get('origin') != expected:
            raise HTTPException(403, 'Origin không hợp lệ')

    def customer(self, request, *, write=False):
        if write:
            self.check_origin(request, customer=True)
            if request.headers.get('x-customer-request') != '1':
                raise HTTPException(403, 'Thiếu xác nhận yêu cầu khách')
        call_id = self.store.restore_call(request.cookies.get(CUSTOMER_COOKIE, ''))
        from src.services.customer_auth import CustomerAuth, customer_required
        if customer_required(None):
            CustomerAuth(self.store, self.config).own_call(request, call_id)
        return call_id

    oauth_table = 'dashboard_oauth'

    def callback_url(self):
        return self.config.DASHBOARD_ORIGIN+'/api/auth/callback'

    def begin(self):
        if not self.config.GOOGLE_CLIENT_ID or not self.config.GOOGLE_CLIENT_SECRET:
            raise HTTPException(503, 'Google OAuth chưa được cấu hình')
        state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        with self.store._connection(write=True) as conn:
            conn.execute(f'DELETE FROM {self.oauth_table} WHERE expires_at<=?', (self.store.clock(),))
            conn.execute(f'INSERT INTO {self.oauth_table} VALUES (?,?,?,?)', (digest(state), nonce, verifier, self.store.clock()+300))
        params = {'client_id': self.config.GOOGLE_CLIENT_ID, 'redirect_uri': self.callback_url(),
                  'response_type': 'code', 'scope': 'openid email profile', 'state': state, 'nonce': nonce,
                  'code_challenge': challenge, 'code_challenge_method': 'S256'}
        return state, 'https://accounts.google.com/o/oauth2/v2/auth?' + urlencode(params)

    async def exchange(self, state, code):
        with self.store._connection(write=True) as conn:
            row = conn.execute(f'SELECT * FROM {self.oauth_table} WHERE state_hash=? AND expires_at>?', (digest(state), self.store.clock())).fetchone()
            if not row:
                raise HTTPException(403, 'OAuth state hết hạn hoặc không hợp lệ')
            conn.execute(f'DELETE FROM {self.oauth_table} WHERE state_hash=?', (digest(state),))
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post('https://oauth2.googleapis.com/token', data={
                'client_id': self.config.GOOGLE_CLIENT_ID, 'client_secret': self.config.GOOGLE_CLIENT_SECRET,
                'redirect_uri': self.callback_url(), 'grant_type': 'authorization_code',
                'code': code, 'code_verifier': row['verifier']})
            response.raise_for_status()
            token = response.json()['id_token']
        # Official verifier validates signature, audience, issuer and expiration.
        from google.oauth2.id_token import verify_oauth2_token
        from google.auth.transport.requests import Request as GoogleRequest
        import asyncio
        claims = await asyncio.to_thread(verify_oauth2_token, token, GoogleRequest(), self.config.GOOGLE_CLIENT_ID)
        if claims.get('nonce') != row['nonce'] or claims.get('email_verified') is not True:
            raise HTTPException(403, 'Google identity không hợp lệ')
        return self.identity_session(claims)

    def identity_session(self, claims):
        return self.create_session(claims['email'])
