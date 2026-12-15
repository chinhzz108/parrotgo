"""Snapshot export, streamed from a disk-backed ZIP without exposing secrets."""
import csv
import io
import tempfile
import zipfile
from pathlib import Path


def safe(value):
    value = '' if value is None else str(value)
    if value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t', '\r', '\n')):
        return "'" + value
    return value


def export_zip(store, *, call_id=None, tab='history', query='', since=None, until=None):
    Path('.tmp').mkdir(exist_ok=True)
    output = tempfile.TemporaryFile(dir='.tmp')
    try:
        with store._connection() as conn:
            conn.execute('BEGIN')
            ids = []
            if call_id:
                store._call(conn, call_id)
                ids = [call_id]
            else:
                tabs = ('waiting','active','callback','history') if tab == 'all' else (tab,)
                # Bind store reads to this connection to keep a single export snapshot.
                store._local.connection = conn
                try:
                    for selected in tabs:
                        offset = 0
                        while True:
                            rows = store.list_calls(selected, query=query, since=since, until=until, limit=200, offset=offset)
                            ids.extend(r['call_id'] for r in rows)
                            if len(rows) < 200:
                                break
                            offset += 200
                finally:
                    store._local.connection = None
            conn.execute('CREATE TEMP TABLE export_calls(call_id TEXT PRIMARY KEY)')
            conn.executemany('INSERT OR IGNORE INTO export_calls VALUES (?)', ((i,) for i in ids))
            queries = {
                'calls.csv': "SELECT c.call_id,c.session_id,c.account_id,c.lifecycle,c.booking_status,c.snapshot_json,c.outcome,c.owner_email,c.owner_device,c.version,c.created_at,c.updated_at,d.payload_json AS draft_json,d.revision AS draft_revision,r.status AS request_status,r.reason AS request_reason,r.wait_deadline,r.callback_deadline FROM dashboard_calls c JOIN export_calls e USING(call_id) JOIN dashboard_drafts d USING(call_id) LEFT JOIN dashboard_requests r USING(call_id)",
                'bookings.csv': "SELECT c.call_id,b.booking_id,b.session_id,b.account_id,COALESCE(b.contact_phone,b.customer_phone) AS contact_phone,b.customer_name,b.vehicle_type,b.pickup_time,b.slots_json,b.booking_revision,b.status,b.dispatch_status,b.created_at FROM bookings b JOIN dashboard_calls c USING(session_id) JOIN export_calls e USING(call_id)",
                'transcripts.csv': "SELECT t.* FROM dashboard_transcripts t JOIN export_calls e USING(call_id) ORDER BY t.id",
                'audit.csv': "SELECT a.id,c.call_id,a.session_id,a.turn_index,a.rule_triggered,a.action_selected,a.decision_json,a.latency_ms,a.created_at FROM audit_trail a JOIN dashboard_calls c USING(session_id) JOIN export_calls e USING(call_id)",
                'booking_audit.csv': "SELECT a.* FROM dashboard_booking_audit a JOIN export_calls e USING(call_id) ORDER BY a.id",
                'transcript_gaps.csv': "SELECT g.* FROM dashboard_transcript_gaps g JOIN export_calls e USING(call_id) ORDER BY g.id",
                'text_messages.csv': "SELECT m.message_id,m.call_id,m.room_name,m.speaker,m.actor,m.text,m.created_at,m.dispatched_at,m.error FROM dashboard_text_messages m JOIN export_calls e USING(call_id) ORDER BY m.created_at,m.message_id",
            }
            with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
                for name, sql in queries.items():
                    cursor = conn.execute(sql)
                    with archive.open(name, 'w') as raw:
                        with io.TextIOWrapper(raw, encoding='utf-8-sig', newline='') as text:
                            writer = csv.writer(text)
                            writer.writerow(c[0] for c in cursor.description)
                            for row in cursor:
                                writer.writerow(safe(v) for v in row)
        output.seek(0)
        return output
    except BaseException:
        output.close()
        raise


def chunks(file):
    try:
        while data := file.read(65536):
            yield data
    finally:
        file.close()
