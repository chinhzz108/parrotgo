"""Idempotently import legacy persisted messages; never infer Google ownership."""
import datetime
import json
import uuid
from src.db.dashboard_store import _json


def timestamp(value):
    try:
        stamp = datetime.datetime.fromisoformat(value)
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=datetime.timezone(datetime.timedelta(hours=7)))
        return stamp.timestamp()
    except (TypeError, ValueError):
        return 0.0


def import_history(store):
    imported = 0
    with store._connection(write=True) as conn:
        sessions = conn.execute('SELECT s.*,u.name FROM call_sessions s JOIN customers u ON u.phone=s.customer_phone WHERE NOT EXISTS (SELECT 1 FROM dashboard_calls c WHERE c.session_id=s.session_id)').fetchall()
        for session in sessions:
            call_id = uuid.uuid5(uuid.NAMESPACE_URL, 'parrotgo:legacy:'+session['session_id']).hex
            room = 'legacy-'+call_id
            booking = conn.execute('SELECT * FROM bookings WHERE session_id=?', (session['session_id'],)).fetchone()
            snapshot = {'name': booking['customer_name'] if booking else session['name'], 'phone': session['contact_phone'] or session['customer_phone'], 'slots': json.loads(booking['slots_json']) if booking else {}, 'legacy': True}
            created = timestamp(session['started_at'])
            conn.execute("INSERT INTO dashboard_calls(call_id,session_id,lifecycle,booking_status,snapshot_json,access_hash,created_at,updated_at,outcome,account_id) VALUES (?,?,'ended',?,?,?,?,?,?,?)",
                         (call_id, session['session_id'], session['booking_status'], _json(snapshot), 'legacy:'+call_id, created, created, 'booked' if booking else 'not_booked', session['account_id']))
            conn.execute("INSERT INTO dashboard_rooms VALUES (?,?,'initial',?,?)", (room, call_id, created, timestamp(session['ended_at']) or created))
            conn.execute('INSERT INTO dashboard_drafts(call_id,payload_json,updated_at) VALUES (?,?,?)', (call_id, _json(snapshot), created))
            messages = conn.execute('SELECT * FROM session_messages WHERE session_id=? ORDER BY turn_index', (session['session_id'],)).fetchall()
            for message in messages:
                for speaker, key in (('customer','user_input'), ('bot','bot_response')):
                    conn.execute('INSERT INTO dashboard_transcripts(call_id,room_name,item_id,speaker,track_id,text,is_final,occurred_at,updated_at) VALUES (?,?,?,?,?,?,1,?,?)',
                                 (call_id, room, str(message['turn_index'])+'-'+speaker, speaker, 'legacy-persisted', message[key], timestamp(message['turn_received_at']), created))
            conn.execute('INSERT INTO dashboard_transcript_gaps(call_id,room_name,track_id,started_at,ended_at,reason) VALUES (?,?,?,?,?,?)',
                         (call_id, room, 'legacy', created, created, 'legacy_persisted_turns_only_no_audio_or_uncommitted_speech'))
            imported += 1
    return imported
