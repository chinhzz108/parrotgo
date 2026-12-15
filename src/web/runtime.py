"""Per-application session state and lifecycle resources."""

import asyncio
from contextlib import asynccontextmanager

import httpx
from fastapi import HTTPException, Request

from src.cli.runner import SessionRunner
from src.config import settings
from src.services.admission import WEB_TTL, AccountCallActive, AdmissionUpgradeRequired, CapacityFull, admission
from src.services.templates import RESPONSE_TEMPLATES
from src.services.ttl_cache import TTLCache


class WebRuntime:
    def __init__(self, *, admission_store=None, runner_factory=None, dashboard_store=None, dashboard_transport=None):
        self.admission = admission if admission_store is None else admission_store
        self.runner_factory = (
            SessionRunner if runner_factory is None else runner_factory
        )
        self.sessions = {}
        self.tts_cache = TTLCache(max_entries=64, max_bytes=8 * 1024 * 1024)
        self.tts_tickets = TTLCache(max_entries=512)
        self.static_speech = {
            text for text in RESPONSE_TEMPLATES.values() if "{" not in text
        }
        self.static_speech.add(
            "Dạ mình muốn chuyển máy cho tổng đài viên hỗ trợ, hay tiếp tục cuộc gọi và cung cấp thông tin chi tiết hơn ạ?"
        )
        self.tts_client = None
        self.dashboard = dashboard_store
        self.dashboard_demo = settings.DASHBOARD_MODE == 'demo'
        self.dashboard_transport_ok = False
        self.dashboard_transport = dashboard_transport
        if settings.DASHBOARD_ENABLED or dashboard_store is not None:
            from src.db.dashboard_store import DashboardStore
            from src.services.dashboard_auth import DashboardAuth
            from src.services.dashboard_booking import DashboardBooking
            from src.services.dashboard_transport import DemoTransport, RedisTransport
            self.dashboard = dashboard_store or DashboardStore(settings.PERSISTENT_DB_PATH)
            self.dashboard.check_schema()
            self.dashboard_auth = DashboardAuth(self.dashboard)
            from src.services.customer_auth import CustomerAuth
            self.customer_auth = CustomerAuth(self.dashboard)
            self.dashboard_booking = DashboardBooking(self.dashboard)
            self.dashboard_transport = dashboard_transport or (DemoTransport() if self.dashboard_demo else RedisTransport(settings.REDIS_URL))

    def reserve_user(self, kind, ttl, lease_id=None, *, replaces=None, account_id=None):
        try:
            if account_id:
                # Serialize account locking with acquisition; pending calls count as active.
                with self.dashboard._connection(write=True):
                    self.customer_auth.require_available(account_id)
                    return self.admission.reserve(kind, ttl, lease_id, replaces=replaces, account_id=account_id)
            if replaces:
                return self.admission.reserve(kind, ttl, lease_id, replaces=replaces)
            return self.admission.reserve(kind, ttl, lease_id)
        except AdmissionUpgradeRequired:
            raise HTTPException(503, 'Cần nâng cấp admission trước khi mở cuộc gọi khách.') from None
        except AccountCallActive:
            if self.dashboard:
                from src.services.dashboard_admin import AdminService
                AdminService(self.dashboard).observe('account_call_active')
            raise HTTPException(409, {'code': 'account_call_active', 'message': 'Tài khoản đang có cuộc gọi ở phiên khác. Vui lòng kết thúc cuộc gọi đó trước.'}) from None
        except CapacityFull:
            raise HTTPException(
                429,
                f"Hệ thống đang phục vụ tối đa {settings.MAX_CONCURRENT_USERS} người dùng. Vui lòng thử lại sau.",
                headers={"Retry-After": "30"},
            ) from None

    def active_web_session(self, session_id):
        data = self.sessions.get(session_id)
        if data is None:
            raise HTTPException(404, "Phiên làm việc không tồn tại hoặc đã hết hạn.")
        if not self.admission.renew(data["lease_id"], "web", WEB_TTL):
            self.sessions.pop(session_id, None)
            raise HTTPException(410, "Phiên đã hết hạn. Vui lòng bắt đầu cuộc gọi mới.")
        return data

    def reap_expired_sessions(self):
        """Do not remove a session while its turn owns the per-session lock."""
        for session_id, data in list(self.sessions.items()):
            if not data["lock"].locked() and not self.admission.is_active(
                data["lease_id"], "web"
            ):
                self.sessions.pop(session_id, None)


def get_runtime(request: Request) -> WebRuntime:
    return request.app.state.runtime


@asynccontextmanager
async def lifespan(application):
    runtime = application.state.runtime
    from src.services.rag_client import require_ready
    await asyncio.to_thread(require_ready)
    runtime.tts_client = httpx.AsyncClient(
        timeout=8.0,
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
    )

    async def reap_idle_sessions():
        while True:
            await asyncio.sleep(30)
            runtime.reap_expired_sessions()

    cleanup_task = asyncio.create_task(reap_idle_sessions())
    dashboard_task = None
    if runtime.dashboard is not None:
        from src.services.dashboard_transport import lifecycle
        dashboard_task = asyncio.create_task(lifecycle(runtime))
    try:
        yield
    finally:
        cleanup_task.cancel()
        await asyncio.gather(cleanup_task, return_exceptions=True)
        if dashboard_task:
            dashboard_task.cancel()
            await asyncio.gather(dashboard_task, return_exceptions=True)
            await runtime.dashboard_transport.close()
        await runtime.tts_client.aclose()
