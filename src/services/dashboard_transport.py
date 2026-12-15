"""Outbox transport and lifecycle tasks, owned by the application runtime."""
import asyncio
import json
import logging
from src.db.dashboard_store import DashboardConflict
from src.services import handoff_metrics

logger = logging.getLogger(__name__)


class RedisTransport:
    def __init__(self, url):
        from redis.asyncio import Redis
        self.client = Redis.from_url(url, decode_responses=True)

    async def publish(self, event):
        await self.client.xadd('parrotgo:dashboard', {'event_id': event['event_id'], 'call_id': event['call_id'],
                                                    'topic': event['topic'], 'sequence': str(event['sequence'])}, maxlen=10000)

    async def close(self):
        await self.client.aclose()


class DemoTransport:
    async def publish(self, event):
        pass

    async def close(self):
        pass


def room_alive(runtime, room_name):
    return runtime.admission.is_active(room_name, 'voice') or runtime.admission.is_active(room_name, 'pending_voice')


def recover_handoffs(runtime):
    """Durable reconciliation of committed handoff intents; runs inside the existing lifecycle tick."""
    try:
        return runtime.dashboard.recover_handoffs(lambda room: room_alive(runtime, room))
    except Exception:
        handoff_metrics.record('handoff_recovery_failed')
        logger.warning('Handoff reconciliation failed; intent retained for the next tick')
        return []


async def lifecycle(runtime):
    store = runtime.dashboard
    admin_tick = 0
    while True:
        try:
            if store.clock()-admin_tick>=5:
                from src.services.dashboard_admin import AdminService
                service = AdminService(store)
                await asyncio.to_thread(service.cleanup)
                _, revoked = await asyncio.to_thread(service.reconcile_monitors)
                if not runtime.dashboard_demo:
                    try:
                        await revoke_monitors(store, revoked)
                    except Exception:
                        logger.warning('Monitor revocation unavailable; retrying independently of outbox')
                admin_tick = store.clock()
            await asyncio.to_thread(store.expire)
            if not runtime.dashboard_demo:
                await asyncio.to_thread(recover_handoffs, runtime)
            if not runtime.dashboard_demo:
                for call in store.list_calls('active',limit=200):
                    rooms = store.detail(call['call_id'])['rooms']
                    if rooms:
                        room = rooms[-1]
                        if room['created_at'] < store.clock()-60 and not runtime.admission.is_active(room['room_name'],'voice') and not runtime.admission.is_active(room['room_name'],'pending_voice'):
                            store.end_customer(call['call_id'])
            for event in await asyncio.to_thread(store.events, pending_only=True):
                await runtime.dashboard_transport.publish(event)
                await asyncio.to_thread(store.mark_published, event['event_id'])
            runtime.dashboard_transport_ok = True
            if runtime.dashboard_demo:
                for call in store.list_calls('active', limit=200):
                    for cmd in store.pending_commands(call['call_id']):
                        if cmd['kind'] == 'takeover':
                            payload = json.loads(cmd['payload_json'])
                            try:
                                store.acknowledge_claim(cmd['call_id'], payload['email'], payload['device'], payload['token'])
                            except DashboardConflict:
                                pass
                        store.complete_command(cmd['command_id'])
        except asyncio.CancelledError:
            raise
        except Exception:
            runtime.dashboard_transport_ok = False
            logger.warning('Dashboard transport/lifecycle unavailable; durable work retained')
        await asyncio.sleep(1)


async def revoke_monitors(store, rows):
    """Web also revokes stale listeners when the room worker has failed."""
    if not rows:
        return
    from livekit import api
    async with api.LiveKitAPI() as client:
        for row in rows:
            try:
                await client.room.remove_participant(api.RoomParticipantIdentity(room=row['room_name'],identity='monitor-'+row['monitor_id']))
            except api.TwirpError as exc:
                if exc.code != 'not_found':
                    raise

            def mark_revoked():
                with store._connection(write=True) as conn:
                    conn.execute('UPDATE dashboard_monitors SET revoked_at=? WHERE monitor_id=?', (store.clock(),row['monitor_id']))
            await asyncio.to_thread(mark_revoked)
