"""Customer identities and completed contact profiles."""
import re
import secrets
import uuid

from fastapi import HTTPException
from src.services.dashboard_auth import DashboardAuth, digest

ACCOUNT_COOKIE = 'parrotgo_account'


class CustomerAuth(DashboardAuth):
    @staticmethod
    def contact_identity(name, phone):
        import unicodedata
        import hashlib
        if not isinstance(name, str):
            raise HTTPException(422, 'Tên người gọi không hợp lệ')
        name = ' '.join(unicodedata.normalize('NFC', name).split())
        if not name or len(name) > 100 or any(unicodedata.category(c).startswith('C') for c in name):
            raise HTTPException(422, 'Tên người gọi phải có từ 1 đến 100 ký tự')
        phone = CustomerAuth.validate_phone(phone)
        key = hashlib.sha256((name.casefold() + '\0' + phone).encode()).hexdigest()
        return name, phone, key

    def begin(self):
        raise HTTPException(410, 'Đăng nhập Google khách đã được gỡ bỏ')

    async def exchange(self, state, code):
        raise HTTPException(410, 'Đăng nhập Google khách đã được gỡ bỏ')

    def identity_session(self, claims):
        raise HTTPException(410, 'Đăng nhập Google khách đã được gỡ bỏ')

    def login_limit(self, ip, identity):
        # Commit attempts even when login is rejected; never store raw IP/name here.
        now = self.store.clock()
        rejected = False
        with self.store._connection(write=True) as conn:
            conn.execute('DELETE FROM customer_login_limits WHERE reset_at<=?', (now,))
            for bucket, limit in (('ip:' + digest(ip), 60), ('identity:' + identity, 20)):
                conn.execute('INSERT INTO customer_login_limits VALUES (?,1,?) ON CONFLICT(bucket) DO UPDATE SET attempts=attempts+1', (bucket, now+300))
                if conn.execute('SELECT attempts FROM customer_login_limits WHERE bucket=?', (bucket,)).fetchone()[0] > limit:
                    rejected = True
        if rejected:
            raise HTTPException(429, 'Quá nhiều lần đăng nhập. Vui lòng thử lại sau.', headers={'Retry-After':'300'})

    def contact_session(self, name, phone, *, ip='unknown', agent=''):
        name, phone, key = self.contact_identity(name, phone)
        self.login_limit(ip, key)
        secret, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        with self.store._connection(write=True) as conn:
            account = conn.execute('SELECT * FROM customer_accounts WHERE contact_key=?', (key,)).fetchone()
            if account and account['blocked']:
                raise HTTPException(403, 'Tài khoản đã bị khóa. Vui lòng liên hệ tổng đài.')
            account_id = account['account_id'] if account else uuid.uuid4().hex
            if not account:
                conn.execute('INSERT INTO customer_accounts(account_id,google_sub,email,name,phone,admitted_at,created_at,contact_key) VALUES (?,?,?,?,?,?,?,?)',
                             (account_id, 'contact-v2:' + account_id, '', name, phone, self.store.clock(), self.store.clock(), key))
            conn.execute('INSERT INTO customer_auth VALUES (?,?,?,?)', (digest(secret), account_id, csrf, self.store.clock()+43200))
            conn.execute('INSERT INTO customer_connections(account_id,ip,agent,created_at) VALUES (?,?,?,?)', (account_id, ip, agent[:512], self.store.clock()))
        return secret

    @staticmethod
    def validate_phone(phone):
        if not isinstance(phone, str) or len(phone) > 40:
            raise HTTPException(422, 'Số liên hệ không hợp lệ')
        phone = re.sub(r'[\s().-]', '', phone)
        if phone.startswith('+84'):
            phone = '0' + phone[3:]
        if not re.fullmatch(r'0[0-9]{9}', phone):
            raise HTTPException(422, 'Số liên hệ không hợp lệ')
        return phone

    def require_available(self, account_id):
        with self.store._connection() as conn:
            row = conn.execute('SELECT blocked FROM customer_accounts WHERE account_id=?', (account_id,)).fetchone()
        if row is None or row['blocked']:
            raise HTTPException(403, 'Tài khoản đã bị khóa. Vui lòng liên hệ tổng đài.')

    def session(self, request, *, write=False, completed=False):
        with self.store._connection() as conn:
            row = conn.execute('SELECT a.*,s.secret_hash,s.csrf,s.expires_at FROM customer_auth s JOIN customer_accounts a USING(account_id) WHERE s.secret_hash=? AND s.expires_at>?',
                               (digest(request.cookies.get(ACCOUNT_COOKIE, '')), self.store.clock())).fetchone()
        if row is None:
            raise HTTPException(401, 'Vui lòng đăng nhập')
        if write:
            self.check_origin(request, customer=True)
            if not secrets.compare_digest(request.headers.get('x-csrf-token', ''), row['csrf']):
                raise HTTPException(403, 'CSRF không hợp lệ')
        if completed and row['admitted_at'] is None:
            raise HTTPException(403, 'Vui lòng hoàn tất hồ sơ trước khi gọi')
        return dict(row)

    def complete(self, account_id, phone):
        raise HTTPException(410, 'Tên và số điện thoại là định danh cố định. Vui lòng đăng nhập lại bằng thông tin mong muốn.')

    def guest_limit(self, ip):
        """AUTH-01: bound guest call creation per trusted client IP and globally (provider-cost ceiling)."""
        from src.config import settings
        now = self.store.clock()
        window = settings.GUEST_LIMIT_WINDOW_SECONDS
        with self.store._connection(write=True) as conn:
            conn.execute('DELETE FROM customer_login_limits WHERE reset_at<=?', (now,))
            for bucket, limit in (('guest-ip:' + digest(ip), settings.GUEST_CALLS_PER_IP), ('guest-global', settings.GUEST_CALLS_GLOBAL)):
                conn.execute('INSERT INTO customer_login_limits VALUES (?,1,?) ON CONFLICT(bucket) DO UPDATE SET attempts=attempts+1', (bucket, now + window))
                if conn.execute('SELECT attempts FROM customer_login_limits WHERE bucket=?', (bucket,)).fetchone()[0] > limit:
                    raise HTTPException(429, 'Có quá nhiều cuộc gọi mới. Vui lòng thử lại sau ít phút.', headers={'Retry-After': str(window)})

    def own_guest_call(self, request, call_id, access_token=None):
        """A guest call (no owning account) is authorized only by its own call-scoped secret."""
        from src.services.dashboard_auth import CUSTOMER_COOKIE
        from src.db.dashboard_store import DashboardNotFound
        try:
            owned = self.store.restore_call(access_token or request.cookies.get(CUSTOMER_COOKIE, ''))
        except DashboardNotFound:
            owned = None
        if owned != call_id:
            raise HTTPException(404, 'Không tìm thấy cuộc gọi')
        return None

    def own_call(self, request, call_id, *, write=False, access_token=None):
        if guest_calling():
            with self.store._connection() as conn:
                row = conn.execute('SELECT account_id FROM dashboard_calls WHERE call_id=?', (call_id,)).fetchone()
            if row is not None and row['account_id'] is None:
                return self.own_guest_call(request, call_id, access_token)
        account = self.session(request, write=write, completed=True)
        with self.store._connection() as conn:
            row = conn.execute('SELECT account_id,owner_auth_hash FROM dashboard_calls WHERE call_id=?', (call_id,)).fetchone()
        if row is None or row['account_id'] != account['account_id'] or row['owner_auth_hash'] != account['secret_hash']:
            raise HTTPException(404, 'Không tìm thấy cuộc gọi')
        return account


def guest_calling():
    from src.config import settings
    return bool(settings.CUSTOMER_GUEST_CALLING_ENABLED)


def customer_required(runtime):
    # Production cannot be bypassed by an omitted feature flag.
    from src.config import settings
    return settings.CUSTOMER_AUTH_ENABLED or settings.APP_ENV == 'production'


def own_web_session(request, session_id, *, write=False):
    from src.web.runtime import get_runtime
    runtime = get_runtime(request)
    if not customer_required(runtime):
        return
    account = runtime.customer_auth.session(request, write=write, completed=True)
    data = runtime.sessions.get(session_id)
    if data is None or data.get('account_id') != account['account_id']:
        raise HTTPException(404, 'Không tìm thấy phiên')
