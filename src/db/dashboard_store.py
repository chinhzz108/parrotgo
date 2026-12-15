"""Durable call lifecycle, exclusive claims and outbox for the operator dashboard.

This store does not run NLU, mutate graph checkpoints or grant LiveKit tokens.
Authentication and worker acknowledgement belong to the adapters above it.
"""

import hashlib
import json
import secrets
import sqlite3
import time
import uuid
import threading
import unicodedata
from contextlib import closing, contextmanager
from pathlib import Path

from datetime import datetime

from src.db.sqlite_config import DASHBOARD_TIMEOUT_SECONDS, configure_connection
from src.services import handoff_metrics


WAIT_SECONDS = 120
CALLBACK_SECONDS = 24 * 60 * 60
CLAIM_SECONDS = 30
RECONNECT_SECONDS = 60


class DashboardConflict(Exception):
    """The requested transition no longer owns the expected state/version."""


class DashboardNotFound(Exception):
    pass


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


class DashboardStore:
    def __init__(self, db_path, *, clock=time.time):
        self.db_path = str(db_path)
        self.clock = clock
        self._local = threading.local()

    @contextmanager
    def _connection(self, *, write=False):
        active = getattr(self._local, 'connection', None)
        if active is not None:
            yield active
            return
        uri = Path(self.db_path).resolve().as_uri() + '?mode=rw'
        with closing(
            sqlite3.connect(
                uri, uri=True, timeout=DASHBOARD_TIMEOUT_SECONDS
            )
        ) as conn:
            conn.row_factory = sqlite3.Row
            configure_connection(conn, DASHBOARD_TIMEOUT_SECONDS)
            conn.create_function(
                'search_fold',
                1,
                lambda value: ' '.join(
                    unicodedata.normalize('NFC', value or '').split()
                ).casefold(),
                deterministic=True,
            )
            conn.execute('PRAGMA foreign_keys = ON')
            with conn:
                if write:
                    conn.execute('BEGIN IMMEDIATE')
                yield conn

    def _call(self, conn, call_id):
        row = conn.execute('SELECT * FROM dashboard_calls WHERE call_id=?', (call_id,)).fetchone()
        if row is None:
            raise DashboardNotFound(call_id)
        return row

    def _event(self, conn, call_id, topic, payload):
        event_id = uuid.uuid4().hex
        conn.execute(
            'INSERT INTO dashboard_outbox(event_id,call_id,topic,payload_json,created_at) VALUES (?,?,?,?,?)',
            (event_id, call_id, topic, _json(payload), self.clock()),
        )
        return event_id

    def create_call(self, session_id, room_name, snapshot=None, *, booking_status='collecting'):
        """Return access secret once; only its hash is stored, never included in events."""
        if not room_name:
            raise ValueError('room_name is required')
        call_id, access_token = uuid.uuid4().hex, secrets.token_urlsafe(32)
        now = self.clock()
        with self._connection(write=True) as conn:
            conn.execute(
                'INSERT INTO dashboard_calls(call_id,session_id,booking_status,snapshot_json,access_hash,created_at,updated_at) VALUES (?,?,?,?,?,?,?)',
                (call_id, session_id, booking_status, _json(snapshot or {}),
                 hashlib.sha256(access_token.encode()).hexdigest(), now, now),
            )
            conn.execute('INSERT INTO dashboard_rooms VALUES (?,?,?,?,NULL)', (room_name, call_id, 'initial', now))
            conn.execute('INSERT INTO dashboard_drafts(call_id,payload_json,updated_at) VALUES (?,?,?)',
                         (call_id, _json(snapshot or {}), now))
            self._event(conn, call_id, 'call.created', {'call_id': call_id, 'room_name': room_name})
        return {'call_id': call_id, 'access_token': access_token}

    def restore_call(self, access_token):
        digest = hashlib.sha256(access_token.encode()).hexdigest()
        with self._connection() as conn:
            row = conn.execute('SELECT call_id FROM dashboard_calls WHERE access_hash=?', (digest,)).fetchone()
            if row is None:
                raise DashboardNotFound('Invalid access token')
            return row['call_id']

    def detail(self, call_id):
        with self._connection() as conn:
            call = dict(self._call(conn, call_id))
            # Secrets and ownership fencing tokens are never exposed in read views.
            for key in ('access_hash', 'claim_token', 'owner_auth_hash'):
                call.pop(key)
            call['snapshot'] = json.loads(call.pop('snapshot_json'))
            request = conn.execute('SELECT * FROM dashboard_requests WHERE call_id=?', (call_id,)).fetchone()
            call['request'] = dict(request) if request else None
            draft = dict(conn.execute('SELECT * FROM dashboard_drafts WHERE call_id=?', (call_id,)).fetchone())
            draft['payload'] = json.loads(draft.pop('payload_json'))
            call['draft'] = draft
            call['rooms'] = [dict(row) for row in conn.execute(
                'SELECT * FROM dashboard_rooms WHERE call_id=? ORDER BY created_at,room_name', (call_id,))]
            return call

    def request_handoff(self, call_id, reason):
        if not reason.strip():
            raise ValueError('Handoff reason is required')
        now = self.clock()
        with self._connection(write=True) as conn:
            call = self._call(conn, call_id)
            if call['lifecycle'] != 'bot' or call['booking_status'] in ('booked', 'canceled'):
                raise DashboardConflict('Call cannot enter handoff queue')
            conn.execute('INSERT INTO dashboard_requests VALUES (?,?,?,?,?,?)',
                         (call_id, 'waiting', reason, now + WAIT_SECONDS, now + CALLBACK_SECONDS, now))
            conn.execute("UPDATE dashboard_calls SET lifecycle='waiting',version=version+1,updated_at=? WHERE call_id=?", (now, call_id))
            self._event(conn, call_id, 'handoff.requested', {'reason': reason})
        handoff_metrics.record('handoff_queued', call_id)

    # Durable handoff intent = call_sessions.booking_status='operator_required', committed
    # with the turn. A call whose intent has no request row lost its worker between commit
    # and enqueue (crash, hang-up during the transfer announcement, shutdown).
    _UNQUEUED_HANDOFFS = """SELECT c.call_id, c.session_id, c.lifecycle, c.booking_status
        FROM dashboard_calls c JOIN call_sessions s ON s.session_id = c.session_id
        LEFT JOIN dashboard_requests r ON r.call_id = c.call_id
        WHERE r.call_id IS NULL AND s.booking_status = 'operator_required' AND c.lifecycle IN ('bot', 'ended')"""

    def recover_handoffs(self, room_alive):
        """Queue lost handoffs as callback requests; idempotent and safe across processes.

        room_alive(room_name) must report whether a worker still holds the room's admission
        lease; a live worker keeps ownership so its transfer announcement is not cut off.
        """
        recovered = []
        with self._connection(write=True) as conn:
            now = self.clock()
            for row in conn.execute(self._UNQUEUED_HANDOFFS).fetchall():
                call_id, session_id = row['call_id'], row['session_id']
                room = conn.execute('SELECT room_name FROM dashboard_rooms WHERE call_id=? ORDER BY created_at DESC LIMIT 1', (call_id,)).fetchone()
                if row['lifecycle'] == 'bot' and room and room_alive(room['room_name']):
                    continue
                if row['booking_status'] in ('booked', 'canceled') or conn.execute('SELECT 1 FROM bookings WHERE session_id=?', (session_id,)).fetchone():
                    continue
                if conn.execute("SELECT 1 FROM sqlite_master WHERE name='agent_requests'").fetchone():
                    owner = conn.execute('SELECT r.owner_session_id FROM agent_request_sessions s JOIN agent_requests r USING(request_id) WHERE s.session_id=?', (session_id,)).fetchone()
                    if owner and owner['owner_session_id'] != session_id:
                        continue  # request resumed by a newer session/generation; that call owns it
                audit = conn.execute('SELECT decision_json FROM audit_trail WHERE session_id=? ORDER BY turn_index DESC LIMIT 1', (session_id,)).fetchone()
                original = (json.loads(audit['decision_json']).get('handoff_reason') if audit else None) or 'operator_requested'
                reason = 'recovered:' + str(original)
                conn.execute('INSERT INTO dashboard_requests VALUES (?,?,?,?,?,?)',
                             (call_id, 'callback', reason, now, now + CALLBACK_SECONDS, now))
                if row['lifecycle'] != 'ended':
                    self._clear_owner(conn, call_id, 'ended', now)
                conn.execute("UPDATE dashboard_calls SET booking_status='operator_required',updated_at=? WHERE call_id=?", (now, call_id))
                conn.execute('UPDATE dashboard_rooms SET ended_at=? WHERE call_id=? AND ended_at IS NULL', (now, call_id))
                self._event(conn, call_id, 'handoff.recovered', {'reason': reason, 'status': 'callback', 'recovered_at': now})
                recovered.append(call_id)
        for call_id in recovered:
            handoff_metrics.record('handoff_recovered', call_id)
        return recovered

    def handoff_backlog(self, room_alive=None):
        """Counts and ages only (seconds); no customer data."""
        now = self.clock()
        with self._connection() as conn:
            unqueued = conn.execute(self._UNQUEUED_HANDOFFS).fetchall()
            ages = []
            for row in unqueued:
                stamp = conn.execute('SELECT max(created_at) FROM session_messages WHERE session_id=?', (row['session_id'],)).fetchone()[0]
                if stamp:
                    try:
                        ages.append(max(0.0, now - datetime.fromisoformat(stamp).timestamp()))
                    except ValueError:
                        pass
            waiting = conn.execute("SELECT min(updated_at), count(*) FROM dashboard_requests WHERE status IN ('waiting','claimed')").fetchone()
        return {'handoff_unqueued_intents': len(unqueued),
                'handoff_unqueued_oldest_age_s': round(max(ages), 1) if ages else None,
                'handoff_waiting': waiting[1],
                'handoff_waiting_oldest_age_s': round(now - waiting[0], 1) if waiting[0] is not None else None}

    def _owned(self, conn, call_id, email, device, claim_token):
        call = self._call(conn, call_id)
        if not claim_token or (call['owner_email'], call['owner_device'], call['claim_token']) != (email, device, claim_token):
            raise DashboardConflict('Call ownership changed')
        return call

    def claim(self, call_id, email, device):
        """Reserve exclusively; audio remains blocked until worker acknowledge_claim."""
        if not email.strip() or not device.strip():
            raise ValueError('Operator and device are required')
        now, token = self.clock(), secrets.token_urlsafe(32)
        with self._connection(write=True) as conn:
            self._expire(conn, now)
            call = self._call(conn, call_id)
            req = conn.execute('SELECT * FROM dashboard_requests WHERE call_id=?', (call_id,)).fetchone()
            if call['lifecycle'] != 'waiting' or not req or req['status'] != 'waiting':
                raise DashboardConflict('Call is no longer waiting')
            if conn.execute('SELECT 1 FROM dashboard_calls WHERE owner_email=?', (email,)).fetchone():
                raise DashboardConflict('Operator is already handling another call')
            conn.execute("UPDATE dashboard_requests SET status='claimed',updated_at=? WHERE call_id=?", (now, call_id))
            conn.execute("UPDATE dashboard_calls SET lifecycle='connecting',owner_email=?,owner_device=?,claim_token=?,claim_deadline=?,version=version+1,updated_at=? WHERE call_id=?",
                         (email, device, token, min(now + CLAIM_SECONDS, req['wait_deadline']), now, call_id))
            self._event(conn, call_id, 'handoff.claimed', {'device': device, 'version': call['version'] + 1})
        return token

    def acknowledge_claim(self, call_id, email, device, claim_token):
        """Worker calls only after canceling bot tasks and fencing old runner turns."""
        now = self.clock()
        with self._connection(write=True) as conn:
            call = self._owned(conn, call_id, email, device, claim_token)
            if call['lifecycle'] != 'connecting' or call['claim_deadline'] <= now:
                raise DashboardConflict('Claim expired or already acknowledged')
            conn.execute("UPDATE dashboard_calls SET lifecycle='operator',claim_deadline=NULL,version=version+1,updated_at=? WHERE call_id=?", (now, call_id))
            conn.execute("UPDATE dashboard_requests SET status='active',updated_at=? WHERE call_id=?", (now, call_id))
            self._event(conn, call_id, 'handoff.active', {'device': device})

    def release_claim(self, call_id, email, device, claim_token):
        now = self.clock()
        with self._connection(write=True) as conn:
            call = self._owned(conn, call_id, email, device, claim_token)
            if call['lifecycle'] != 'connecting':
                raise DashboardConflict('Only pending claims can be released')
            self._clear_owner(conn, call_id, 'waiting', now)
            conn.execute("UPDATE dashboard_requests SET status='waiting',updated_at=? WHERE call_id=?", (now, call_id))
            self._event(conn, call_id, 'handoff.released', {})
            self._expire(conn, now)

    def _clear_owner(self, conn, call_id, lifecycle, now):
        conn.execute('UPDATE dashboard_calls SET lifecycle=?,owner_email=NULL,owner_device=NULL,claim_token=NULL,claim_deadline=NULL,reconnect_deadline=NULL,version=version+1,updated_at=? WHERE call_id=?',
                     (lifecycle, now, call_id))

    def operator_disconnected(self, call_id, email, device, claim_token):
        now = self.clock()
        with self._connection(write=True) as conn:
            call = self._owned(conn, call_id, email, device, claim_token)
            if call['lifecycle'] != 'operator':
                raise DashboardConflict('Operator is not active')
            conn.execute("UPDATE dashboard_calls SET lifecycle='reconnecting',reconnect_deadline=?,version=version+1,updated_at=? WHERE call_id=?", (now + RECONNECT_SECONDS, now, call_id))
            self._event(conn, call_id, 'operator.disconnected', {'deadline': now + RECONNECT_SECONDS})

    def operator_reconnected(self, call_id, email, device, claim_token):
        now = self.clock()
        with self._connection(write=True) as conn:
            call = self._owned(conn, call_id, email, device, claim_token)
            if call['lifecycle'] != 'reconnecting' or call['reconnect_deadline'] <= now:
                raise DashboardConflict('Reconnect grace period expired')
            conn.execute("UPDATE dashboard_calls SET lifecycle='operator',reconnect_deadline=NULL,version=version+1,updated_at=? WHERE call_id=?", (now, call_id))
            self._event(conn, call_id, 'operator.reconnected', {})

    def finish_call(self, call_id, email, device, claim_token, outcome):
        if outcome not in ('booked', 'not_booked', 'callback'):
            raise ValueError('Explicit call outcome is required')
        now = self.clock()
        with self._connection(write=True) as conn:
            call = self._owned(conn, call_id, email, device, claim_token)
            if call['lifecycle'] != 'operator':
                raise DashboardConflict('Operator is not active')
            if outcome == 'booked':
                booking = conn.execute("SELECT 1 FROM bookings WHERE session_id=? AND status='confirmed'", (call['session_id'],)).fetchone()
                if not booking:
                    raise DashboardConflict('A committed confirmed booking is required')
            self._clear_owner(conn, call_id, 'ended', now)
            conn.execute('UPDATE dashboard_calls SET outcome=? WHERE call_id=?', (outcome, call_id))
            conn.execute('UPDATE dashboard_requests SET status=?,updated_at=? WHERE call_id=?',
                         ('callback' if outcome == 'callback' else 'closed', now, call_id))
            conn.execute('UPDATE dashboard_rooms SET ended_at=? WHERE call_id=? AND ended_at IS NULL', (now, call_id))
            self._event(conn, call_id, 'call.ended', {'outcome': outcome})

    def cancel_request(self, access_token):
        call_id = self.restore_call(access_token)
        now = self.clock()
        with self._connection(write=True) as conn:
            self._call(conn, call_id)
            changed = conn.execute("UPDATE dashboard_requests SET status='canceled',updated_at=? WHERE call_id=? AND status IN ('waiting','claimed','callback')", (now, call_id)).rowcount
            if not changed:
                raise DashboardConflict('Request cannot be canceled')
            self._clear_owner(conn, call_id, 'ended', now)
            conn.execute('UPDATE dashboard_rooms SET ended_at=? WHERE call_id=? AND ended_at IS NULL', (now, call_id))
            self._event(conn, call_id, 'request.canceled', {})

    def _expire(self, conn, now):
        conn.execute("UPDATE dashboard_invites SET status='expired' WHERE status='pending' AND expires_at<=?", (now,))
        abandoned = conn.execute("SELECT call_id FROM dashboard_calls WHERE lifecycle='bot' AND session_id IS NULL AND created_at<=?", (now-60,)).fetchall()
        for row in abandoned:
            self._clear_owner(conn,row['call_id'],'ended',now)
            conn.execute('UPDATE dashboard_rooms SET ended_at=? WHERE call_id=? AND ended_at IS NULL',(now,row['call_id']))
            self._event(conn,row['call_id'],'call.abandoned',{})
        rows = conn.execute("SELECT c.*,r.status AS request_status,r.wait_deadline,r.callback_deadline FROM dashboard_calls c JOIN dashboard_requests r USING(call_id) WHERE r.status NOT IN ('closed','expired','canceled')").fetchall()
        for row in rows:
            call_id = row['call_id']
            status, lifecycle = None, 'ended'
            if row['request_status'] in ('waiting', 'claimed') and row['wait_deadline'] <= now:
                status = 'callback' if row['callback_deadline'] > now else 'expired'
            elif row['lifecycle'] == 'connecting' and row['claim_deadline'] <= now:
                status, lifecycle = 'waiting', 'waiting'
            elif row['lifecycle'] == 'reconnecting' and row['reconnect_deadline'] <= now:
                status = 'callback' if row['callback_deadline'] > now else 'expired'
            elif row['request_status'] == 'callback' and row['callback_deadline'] <= now:
                status = 'expired'
            if status:
                self._clear_owner(conn, call_id, lifecycle, now)
                conn.execute('UPDATE dashboard_requests SET status=?,updated_at=? WHERE call_id=?', (status, now, call_id))
                if lifecycle == 'ended':
                    conn.execute('UPDATE dashboard_rooms SET ended_at=? WHERE call_id=? AND ended_at IS NULL', (now, call_id))
                self._event(conn, call_id, 'request.transitioned', {'status': status, 'lifecycle': lifecycle})

    def expire(self):
        with self._connection(write=True) as conn:
            self._expire(conn, self.clock())

    def save_draft(self, call_id, email, device, claim_token, payload, expected_revision):
        with self._connection(write=True) as conn:
            call = self._owned(conn, call_id, email, device, claim_token)
            if call['lifecycle'] != 'operator':
                raise DashboardConflict('Take over the call before editing the draft')
            changed = conn.execute('UPDATE dashboard_drafts SET payload_json=?,revision=revision+1,updated_by=?,updated_at=? WHERE call_id=? AND revision=?',
                                   (_json(payload), email, self.clock(), call_id, expected_revision)).rowcount
            if not changed:
                raise DashboardConflict('Draft revision changed; reload before saving')
            revision = expected_revision + 1
            self._event(conn, call_id, 'draft.saved', {'revision': revision})
        return revision

    def append_transcript(self, call_id, room_name, item_id, speaker, track_id, text, *, is_final, occurred_at):
        """One stable row per STT item; final text cannot regress to interim."""
        with self._connection(write=True) as conn:
            room = conn.execute('SELECT call_id FROM dashboard_rooms WHERE room_name=?', (room_name,)).fetchone()
            if room is None or room['call_id'] != call_id:
                raise DashboardConflict('Room does not belong to call')
            old = conn.execute('SELECT * FROM dashboard_transcripts WHERE room_name=? AND track_id=? AND item_id=?', (room_name, track_id, item_id)).fetchone()
            if old and old['speaker'] != speaker:
                raise DashboardConflict('Transcript speaker cannot change')
            if old and old['is_final']:
                if is_final and old['text'] != text:
                    raise DashboardConflict('Final transcript already recorded')
                return old['id']
            conn.execute('INSERT INTO dashboard_transcripts(call_id,room_name,item_id,speaker,track_id,text,is_final,occurred_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(room_name,track_id,item_id) DO UPDATE SET text=excluded.text,is_final=excluded.is_final,updated_at=excluded.updated_at',
                         (call_id, room_name, item_id, speaker, track_id, text, int(is_final), occurred_at, self.clock()))
            row_id = conn.execute('SELECT id FROM dashboard_transcripts WHERE room_name=? AND track_id=? AND item_id=?', (room_name, track_id, item_id)).fetchone()['id']
            self._event(conn, call_id, 'transcript.updated', {'id': row_id, 'is_final': bool(is_final)})
        return row_id

    def transcripts(self, call_id, *, after_id=0, limit=200, include_interim=False):
        if not 1 <= limit <= 1000:
            raise ValueError('Transcript limit must be between 1 and 1000')
        with self._connection() as conn:
            self._call(conn, call_id)
            return [dict(row) for row in conn.execute('SELECT * FROM dashboard_transcripts WHERE call_id=? AND (id>? OR (? AND is_final=0)) ORDER BY id LIMIT ?', (call_id, after_id, int(include_interim), limit))]

    def record_transcript_gap(self, call_id, room_name, track_id, started_at, reason, *, ended_at=None):
        if not reason.strip() or (ended_at is not None and ended_at < started_at):
            raise ValueError('A gap needs a reason and an ordered time range')
        with self._connection(write=True) as conn:
            room = conn.execute('SELECT call_id FROM dashboard_rooms WHERE room_name=?', (room_name,)).fetchone()
            if room is None or room['call_id'] != call_id:
                raise DashboardConflict('Room does not belong to call')
            cursor = conn.execute('INSERT INTO dashboard_transcript_gaps(call_id,room_name,track_id,started_at,ended_at,reason) VALUES (?,?,?,?,?,?)',
                                  (call_id, room_name, track_id, started_at, ended_at, reason))
            self._event(conn, call_id, 'transcript.gap', {'id': cursor.lastrowid})
            return cursor.lastrowid

    def queue(self, status='waiting', *, limit=20, offset=0):
        if status not in ('waiting', 'claimed', 'active', 'callback', 'closed', 'expired', 'canceled'):
            raise ValueError('Invalid queue status')
        if not 1 <= limit <= 200 or offset < 0:
            raise ValueError('Invalid pagination')
        with self._connection() as conn:
            return [dict(row) for row in conn.execute(
                'SELECT r.*,c.lifecycle,c.session_id,c.owner_email,c.owner_device FROM dashboard_requests r JOIN dashboard_calls c USING(call_id) WHERE r.status=? ORDER BY r.updated_at,r.call_id LIMIT ? OFFSET ?',
                (status, limit, offset))]

    def event_cursor(self):
        """Latest durable invalidation, captured before a client reads its views."""
        with self._connection() as conn:
            return conn.execute('SELECT COALESCE(MAX(sequence),0) FROM dashboard_outbox').fetchone()[0]

    def events(self, *, after_sequence=0, pending_only=False, limit=200):
        if not 1 <= limit <= 1000:
            raise ValueError('Event limit must be between 1 and 1000')
        with self._connection() as conn:
            rows = conn.execute('SELECT * FROM dashboard_outbox WHERE sequence>? AND (?=0 OR published_at IS NULL) ORDER BY sequence LIMIT ?', (after_sequence, int(pending_only), limit)).fetchall()
            result = []
            for row in rows:
                event = dict(row)
                event['payload'] = json.loads(event.pop('payload_json'))
                result.append(event)
            return result

    def mark_published(self, event_id):
        """Publisher calls after Redis acknowledgement. Replay may deliver twice."""
        with self._connection(write=True) as conn:
            return bool(conn.execute('UPDATE dashboard_outbox SET published_at=COALESCE(published_at,?) WHERE event_id=?', (self.clock(), event_id)).rowcount)

    def check_schema(self):
        with self._connection() as conn:
            versions = {r[0] for r in conn.execute('SELECT version FROM dashboard_migrations')}
            if versions != {1, 2, 3, 4, 5}:
                raise ValueError('Run explicit dashboard migration before enabling dashboard')

    def idempotent(self, actor, key, fingerprint, operation):
        if not key or len(key) > 128:
            raise ValueError('Idempotency-Key required (maximum 128 characters)')
        with self._connection(write=True) as conn:
            row = conn.execute('SELECT * FROM dashboard_idempotency WHERE actor=? AND key=?', (actor, key)).fetchone()
            if row:
                if row['fingerprint'] != fingerprint:
                    raise DashboardConflict('Idempotency key reused with different request')
                return json.loads(row['response_json'])
            self._local.connection = conn
            try:
                result = operation()
                conn.execute('INSERT INTO dashboard_idempotency VALUES (?,?,?,?)', (actor, key, fingerprint, _json(result)))
                return result
            finally:
                self._local.connection = None

    def replay(self, actor, key, fingerprint):
        if not key or len(key) > 128:
            raise ValueError('Idempotency-Key required (maximum 128 characters)')
        with self._connection() as conn:
            row = conn.execute('SELECT * FROM dashboard_idempotency WHERE actor=? AND key=?',(actor,key)).fetchone()
            if row:
                if row['fingerprint'] != fingerprint:
                    raise DashboardConflict('Idempotency key reused with different request')
                return json.loads(row['response_json'])
        return None

    def update_snapshot(self, call_id, session_id, snapshot):
        with self._connection(write=True) as conn:
            call = self._call(conn, call_id)
            if call['lifecycle'] != 'bot':
                return
            conn.execute('UPDATE dashboard_calls SET session_id=?,snapshot_json=?,booking_status=?,updated_at=? WHERE call_id=?',
                         (session_id, _json(snapshot), snapshot.get('booking_status', 'collecting'), self.clock(), call_id))
            conn.execute('UPDATE dashboard_drafts SET payload_json=? WHERE call_id=? AND revision=0', (_json(snapshot), call_id))
            self._event(conn, call_id, 'call.snapshot', {})

    def list_calls(self, tab='waiting', *, query='', since=None, until=None, limit=20, offset=0):
        if tab not in ('waiting', 'active', 'callback', 'history') or not 1 <= limit <= 200 or offset < 0:
            raise ValueError('Invalid filter or pagination')
        predicates = {'waiting': "r.status IN ('waiting','claimed')", 'active': "c.lifecycle IN ('bot','operator','reconnecting','connecting')",
                      'callback': "r.status='callback'", 'history': "c.lifecycle='ended' AND (r.status IS NULL OR r.status!='callback')"}
        with self._connection() as conn:
            rows = conn.execute(f'''SELECT c.call_id,c.account_id,c.lifecycle,c.booking_status,c.created_at,c.updated_at,c.owner_email,c.owner_device,c.outcome,
                r.status AS request_status,r.wait_deadline,r.callback_deadline,COALESCE(b.contact_phone,s.contact_phone,b.customer_phone,s.customer_phone,json_extract(c.snapshot_json,'$.phone')) AS customer_phone,b.booking_id,b.status AS order_status,
                COALESCE(b.customer_name,json_extract(c.snapshot_json,'$.name')) AS customer_name,b.vehicle_type,b.pickup_time,b.booking_revision,
                json_extract(b.slots_json,'$.pickup.formatted') AS pickup,
                json_extract(b.slots_json,'$.destination.formatted') AS destination,
                p.seen_at AS customer_seen_at FROM dashboard_calls c
                LEFT JOIN dashboard_requests r USING(call_id) LEFT JOIN call_sessions s USING(session_id)
                LEFT JOIN bookings b USING(session_id) LEFT JOIN dashboard_presence p ON p.subject='customer:'||c.call_id
                WHERE {predicates[tab]} AND (?='' OR instr(search_fold(COALESCE(b.contact_phone,s.contact_phone,b.customer_phone,s.customer_phone,json_extract(c.snapshot_json,'$.phone'),'')||c.call_id||COALESCE(b.booking_id,'')||COALESCE(c.account_id,'')||COALESCE(b.customer_name,json_extract(c.snapshot_json,'$.name'),'')),search_fold(?))>0)
                AND (? IS NULL OR c.created_at>=?) AND (? IS NULL OR c.created_at<=?)
                ORDER BY c.created_at DESC,c.call_id LIMIT ? OFFSET ?''', (query, query, since, since, until, until, limit, offset)).fetchall()
            result = [dict(r) for r in rows]
            for row in result:
                row['online'] = row.pop('customer_seen_at') is not None and self.online('customer:' + row['call_id'])
            return result

    def heartbeat(self, subject, status='ready'):
        if status not in ('ready', 'busy', 'paused', 'online'):
            raise ValueError('Invalid presence')
        with self._connection(write=True) as conn:
            conn.execute('INSERT INTO dashboard_presence VALUES (?,?,?) ON CONFLICT(subject) DO UPDATE SET seen_at=excluded.seen_at,status=excluded.status',
                         (subject, self.clock(), status))

    def online(self, subject):
        with self._connection() as conn:
            row = conn.execute('SELECT seen_at FROM dashboard_presence WHERE subject=?', (subject,)).fetchone()
            return bool(row and row[0] > self.clock() - 30)

    def ownership(self, call_id, email, device, token, *, active=True):
        with self._connection() as conn:
            call = self._owned(conn, call_id, email, device, token)
            if active and not (call['lifecycle'] == 'operator' or (call['lifecycle'] == 'reconnecting' and call['reconnect_deadline'] > self.clock())):
                raise DashboardConflict('Worker has not activated ownership')
            return dict(call)

    def command(self, call_id, kind, payload):
        with self._connection(write=True) as conn:
            call = self._call(conn, call_id)
            command_id = uuid.uuid4().hex
            conn.execute('INSERT INTO dashboard_commands VALUES (?,?,?,?,?,?,NULL,NULL)',
                         (command_id, call_id, kind, call['version'], _json(payload), self.clock()))
            self._event(conn, call_id, 'command.pending', {'command_id': command_id})
            return command_id

    def pending_commands(self, call_id):
        with self._connection() as conn:
            return [dict(r) for r in conn.execute('SELECT * FROM dashboard_commands WHERE call_id=? AND completed_at IS NULL ORDER BY created_at,command_id', (call_id,))]

    def complete_command(self, command_id, error=None):
        with self._connection(write=True) as conn:
            row = conn.execute('SELECT * FROM dashboard_commands WHERE command_id=?', (command_id,)).fetchone()
            if row and row['completed_at'] is None:
                conn.execute('UPDATE dashboard_commands SET completed_at=?,error=? WHERE command_id=?', (self.clock(), error, command_id))
                self._event(conn, row['call_id'], 'command.completed', {'command_id': command_id, 'error': error})

    def invite_callback(self, call_id, email, device):
        with self._connection(write=True) as conn:
            self._expire(conn, self.clock())
            call = self._call(conn, call_id)
            req = conn.execute('SELECT * FROM dashboard_requests WHERE call_id=?', (call_id,)).fetchone()
            if not req or req['status'] != 'callback' or not self.online('customer:' + call_id):
                raise DashboardConflict('Callback requires an online customer and open request')
            if conn.execute('SELECT 1 FROM dashboard_calls WHERE owner_email=?', (email,)).fetchone():
                raise DashboardConflict('Operator is busy')
            if conn.execute("SELECT 1 FROM dashboard_invites WHERE email=? AND status='pending' AND expires_at>?", (email, self.clock())).fetchone():
                raise DashboardConflict('Operator already has a pending invitation')
            invite_id = uuid.uuid4().hex
            try:
                conn.execute('INSERT INTO dashboard_invites VALUES (?,?,?,?,?, ?,NULL)', (invite_id, call_id, email, device, self.clock()+30, 'pending'))
            except sqlite3.IntegrityError as exc:
                raise DashboardConflict('Invitation already pending') from exc
            self._event(conn, call_id, 'callback.invited', {'invite_id': invite_id, 'expires_at': self.clock()+30})
            return invite_id

    def answer_invite(self, call_id, invite_id, accept, room_name=None):
        with self._connection(write=True) as conn:
            now = self.clock()
            invite = conn.execute('SELECT * FROM dashboard_invites WHERE invite_id=? AND call_id=?', (invite_id, call_id)).fetchone()
            req = conn.execute('SELECT * FROM dashboard_requests WHERE call_id=?', (call_id,)).fetchone()
            if not invite or invite['status'] != 'pending' or invite['expires_at'] <= now or not req or req['status'] != 'callback' or req['callback_deadline'] <= now:
                raise DashboardConflict('Invitation expired or no longer available')
            if not accept:
                conn.execute("UPDATE dashboard_invites SET status='declined' WHERE invite_id=?", (invite_id,))
                self._event(conn, call_id, 'callback.declined', {})
                return {}
            if not room_name or conn.execute('SELECT 1 FROM dashboard_calls WHERE owner_email=?', (invite['email'],)).fetchone():
                raise DashboardConflict('Operator busy or room missing')
            token = secrets.token_urlsafe(32)
            conn.execute("INSERT INTO dashboard_rooms VALUES (?,?,'callback',?,NULL)", (room_name, call_id, now))
            conn.execute("UPDATE dashboard_invites SET status='accepted',room_name=? WHERE invite_id=?", (room_name, invite_id))
            conn.execute("UPDATE dashboard_calls SET lifecycle='connecting',owner_email=?,owner_device=?,claim_token=?,claim_deadline=?,outcome=NULL,version=version+1,updated_at=? WHERE call_id=?",
                         (invite['email'], invite['device'], token, now+30, now, call_id))
            conn.execute("UPDATE dashboard_requests SET status='claimed',wait_deadline=?,updated_at=? WHERE call_id=?", (now+30, now, call_id))
            self._event(conn, call_id, 'callback.accepted', {'room_name': room_name})
            return {'room_name': room_name}

    def pending_invite(self, call_id):
        with self._connection() as conn:
            row = conn.execute("SELECT invite_id,expires_at FROM dashboard_invites WHERE call_id=? AND status='pending' AND expires_at>?", (call_id, self.clock())).fetchone()
            return dict(row) if row else None

    def owner_token(self, call_id, email, device):
        with self._connection() as conn:
            call = self._call(conn, call_id)
            if (call['owner_email'], call['owner_device']) != (email, device):
                raise DashboardConflict('Device does not own this call')
            return call['claim_token']

    def move_device(self, call_id, email, old_device, old_token, new_device):
        with self._connection(write=True) as conn:
            call = self._owned(conn, call_id, email, old_device, old_token)
            if call['lifecycle'] not in ('operator', 'reconnecting') or not new_device:
                raise DashboardConflict('Device transfer unavailable')
            token = secrets.token_urlsafe(32)
            conn.execute("UPDATE dashboard_calls SET lifecycle='connecting',owner_device=?,claim_token=?,claim_deadline=?,reconnect_deadline=NULL,version=version+1 WHERE call_id=?", (new_device, token, self.clock()+30, call_id))
            self._event(conn, call_id, 'operator.transfer', {'device': new_device})
            return token

    def end_customer(self, call_id):
        with self._connection(write=True) as conn:
            call = self._call(conn, call_id)
            if call['lifecycle'] == 'ended':
                return
            queued_rooms = conn.execute('SELECT DISTINCT room_name FROM dashboard_text_messages WHERE call_id=? AND dispatched_at IS NULL', (call_id,)).fetchall()
            conn.execute("UPDATE dashboard_text_messages SET dispatched_at=?,error='call_ended_before_bot_dispatch' WHERE call_id=? AND dispatched_at IS NULL", (self.clock(), call_id))
            for room in queued_rooms:
                conn.execute('INSERT INTO dashboard_transcript_gaps(call_id,room_name,track_id,started_at,ended_at,reason) VALUES (?,?,?,?,?,?)', (call_id, room[0], 'text', self.clock(), self.clock(), 'text_queued_but_call_ended_before_bot_dispatch'))
            self._clear_owner(conn, call_id, 'ended', self.clock())
            conn.execute("UPDATE dashboard_requests SET status='callback',updated_at=? WHERE call_id=? AND status IN ('waiting','claimed','active')", (self.clock(), call_id))
            conn.execute('UPDATE dashboard_rooms SET ended_at=? WHERE call_id=? AND ended_at IS NULL', (self.clock(), call_id))
            self._event(conn, call_id, 'customer.disconnected', {})

    def close_request(self, call_id):
        with self._connection(write=True) as conn:
            changed = conn.execute("UPDATE dashboard_requests SET status='closed',updated_at=? WHERE call_id=? AND status='callback'", (self.clock(), call_id)).rowcount
            if not changed:
                raise DashboardConflict('Only callback requests can be closed')
            self._event(conn, call_id, 'request.closed', {})

    def booking(self, call_id):
        with self._connection() as conn:
            call = self._call(conn, call_id)
            row = conn.execute('SELECT * FROM bookings WHERE session_id=?', (call['session_id'],)).fetchone()
            result = dict(row) if row else None
            if result and result.get('contact_phone'):
                result['customer_phone'] = result['contact_phone']
            return result
