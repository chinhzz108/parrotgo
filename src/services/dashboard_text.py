"""Durable text inbox; operator messages never re-enter the bot graph."""
from src.db.dashboard_store import DashboardConflict
import asyncio


def enqueue(store, call_id, actor, speaker, message_id, text, *, owner=None):
    if not isinstance(message_id, str) or not 1 <= len(message_id) <= 128:
        raise ValueError('Thiếu mã tin nhắn')
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 4000:
        raise ValueError('Tin nhắn phải có 1–4000 ký tự')
    text = text.strip()
    with store._connection(write=True) as conn:
        old = conn.execute('SELECT * FROM dashboard_text_messages WHERE message_id=?', (message_id,)).fetchone()
        if old:
            if (old['call_id'], old['actor'], old['speaker'], old['text']) != (call_id, actor, speaker, text):
                raise DashboardConflict('Mã tin nhắn đã được dùng')
            return {'message_id': message_id, 'accepted': True}
        call = store._call(conn, call_id)
        if speaker == 'operator':
            store._owned(conn, call_id, *owner)
            if call['lifecycle'] != 'operator':
                raise DashboardConflict('Cần tiếp quản trước khi gửi tin')
        elif call['lifecycle'] == 'ended':
            raise DashboardConflict('Cuộc gọi đã kết thúc')
        room = conn.execute('SELECT room_name FROM dashboard_rooms WHERE call_id=? AND ended_at IS NULL ORDER BY created_at DESC LIMIT 1', (call_id,)).fetchone()
        if not room:
            raise DashboardConflict('Không có phòng đang hoạt động')
        now = store.clock()
        dispatched = now if speaker == 'operator' or call['lifecycle'] != 'bot' else None
        conn.execute('INSERT INTO dashboard_text_messages(message_id,call_id,room_name,speaker,actor,text,created_at,dispatched_at) VALUES (?,?,?,?,?,?,?,?)',
                     (message_id, call_id, room[0], speaker, actor, text, now, dispatched))
        conn.execute('INSERT INTO dashboard_transcripts(call_id,room_name,item_id,speaker,track_id,text,is_final,occurred_at,updated_at) VALUES (?,?,?,?,?,?,1,?,?)',
                     (call_id, room[0], message_id, speaker, 'text', text, now, now))
        store._event(conn, call_id, 'text.received', {})
    return {'message_id': message_id, 'accepted': True}


def dispatch_one(store, call_id, controller):
    with store._connection(write=True) as conn:
        call = store._call(conn, call_id)
        if call['lifecycle'] != 'bot':
            conn.execute('UPDATE dashboard_text_messages SET dispatched_at=? WHERE call_id=? AND dispatched_at IS NULL', (store.clock(), call_id))
            return
        if controller.busy() or (controller.endpoint_task and not controller.endpoint_task.done()) or controller.closed:
            return
        if getattr(controller, 'user_speaking', False) or getattr(controller, 'partial', '') or getattr(controller, 'final_parts', []):
            return
        if controller.runner.is_session_terminal():
            return
        row = conn.execute('SELECT * FROM dashboard_text_messages WHERE call_id=? AND dispatched_at IS NULL ORDER BY created_at,rowid LIMIT 1', (call_id,)).fetchone()
        if not row:
            return
        setter = getattr(controller, 'set_text_mode', None)
        if setter:
            setter(True)
        else:
            controller.text_mode = True
        controller.cancel(controller.answer_task)
        controller.on_transcript(row['text'], True, 'text-'+row['message_id'])
        conn.execute('UPDATE dashboard_text_messages SET dispatched_at=? WHERE message_id=?', (store.clock(), row['message_id']))


async def dispatch_one_async(store, call_id, controller):
    """Database waits run off-loop; controller methods stay on its owning loop."""
    def ready():
        return not (controller.closed or controller.terminal or controller.busy()
                    or controller.user_speaking or controller.partial or controller.final_parts
                    or (controller.endpoint_task and not controller.endpoint_task.done()))
    if not ready():
        return
    def pending():
        with store._connection() as conn:
            if store._call(conn, call_id)['lifecycle'] != 'bot':
                return None
            row = conn.execute('SELECT * FROM dashboard_text_messages WHERE call_id=? AND dispatched_at IS NULL ORDER BY created_at,rowid LIMIT 1', (call_id,)).fetchone()
            return dict(row) if row else None
    row = await asyncio.to_thread(pending)
    if row and ready():
        setter = getattr(controller, 'set_text_mode', None)
        invalidation = setter(True) if setter else None
        if not setter:
            controller.text_mode = True
        if invalidation:
            await asyncio.shield(invalidation)
        controller.cancel(controller.answer_task)
        controller.on_transcript(row['text'], True, 'text-'+row['message_id'])
        def mark():
            with store._connection(write=True) as conn:
                conn.execute('UPDATE dashboard_text_messages SET dispatched_at=? WHERE message_id=?', (store.clock(), row['message_id']))
        await asyncio.to_thread(mark)


def view(store, call_id, after_id=0):
    # Only operator/customer text is needed here; the bot publishes captions as before.
    with store._connection() as conn:
        return [dict(r) for r in conn.execute("SELECT t.id,t.speaker,t.text,t.occurred_at,m.error FROM dashboard_transcripts t LEFT JOIN dashboard_text_messages m ON m.message_id=t.item_id AND m.call_id=t.call_id WHERE t.call_id=? AND t.track_id='text' AND t.id>? ORDER BY t.id LIMIT 200", (call_id, after_id))]
