"""Account administration, measured diagnostics and expiring listen-only grants."""
import math
import uuid
from fastapi import HTTPException


class AdminService:
    def __init__(self, store):
        self.store = store

    def audit(self, conn, actor, action, *, account_id=None, call_id=None):
        conn.execute('INSERT INTO dashboard_admin_audit(actor,account_id,call_id,action,created_at) VALUES (?,?,?,?,?)',
                     (actor, account_id, call_id, action, self.store.clock()))

    def observe(self, kind, value=None, call_id=None):
        with self.store._connection(write=True) as conn:
            conn.execute('INSERT INTO dashboard_observations(call_id,kind,value,created_at) VALUES (?,?,?,?)', (call_id, kind, value, self.store.clock()))

    def record_connection(self, account_id, call_id, ip, agent):
        with self.store._connection(write=True) as conn:
            previous = conn.execute('SELECT ip,agent FROM customer_connections WHERE call_id=? ORDER BY created_at DESC,id DESC LIMIT 1', (call_id,)).fetchone()
            if previous and (previous['ip'],previous['agent'])==(ip,agent[:512]):
                return
            conn.execute('INSERT INTO customer_connections(account_id,call_id,ip,agent,created_at) VALUES (?,?,?,?,?)',
                         (account_id, call_id, ip, agent[:512], self.store.clock()))

    def cleanup(self):
        with self.store._connection(write=True) as conn:
            conn.execute('DELETE FROM customer_connections WHERE created_at<?', (self.store.clock()-30*86400,))
            conn.execute('DELETE FROM customer_login_limits WHERE reset_at<=?', (self.store.clock(),))

    def accounts(self, query='', limit=20, offset=0):
        if len(query) > 200 or not 1 <= limit <= 100 or offset < 0:
            raise HTTPException(422, 'Bộ lọc không hợp lệ')
        with self.store._connection() as conn:
            where = "(?='' OR instr(search_fold(name||' '||COALESCE(phone,'')||' '||account_id),search_fold(?))>0)"
            total = conn.execute('SELECT COUNT(*) FROM customer_accounts WHERE '+where, (query, query)).fetchone()[0]
            rows = conn.execute('SELECT account_id,name,phone,blocked,created_at,contact_key IS NULL AS legacy FROM customer_accounts WHERE '+where+' ORDER BY created_at DESC,account_id LIMIT ? OFFSET ?', (query, query, limit, offset)).fetchall()
        return {'items': [dict(r) for r in rows], 'total': total, 'offset': offset, 'limit': limit}

    def account(self, account_id, limit=20, offset=0):
        if not 1 <= limit <= 100 or offset < 0:
            raise HTTPException(422, 'Phân trang không hợp lệ')
        with self.store._connection() as conn:
            row = conn.execute('SELECT account_id,name,phone,blocked,created_at,contact_key IS NULL AS legacy FROM customer_accounts WHERE account_id=?', (account_id,)).fetchone()
            if not row:
                raise HTTPException(404, 'Không tìm thấy tài khoản')
            calls = conn.execute('SELECT call_id,lifecycle,booking_status,created_at,updated_at,outcome FROM dashboard_calls WHERE account_id=? ORDER BY created_at DESC LIMIT ? OFFSET ?', (account_id, limit, offset)).fetchall()
            connections = conn.execute('SELECT call_id,ip,agent,created_at FROM customer_connections WHERE account_id=? AND created_at>=? ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?', (account_id, self.store.clock()-30*86400, limit, offset)).fetchall()
            audit = conn.execute('SELECT actor,action,created_at FROM dashboard_admin_audit WHERE account_id=? ORDER BY id DESC LIMIT ? OFFSET ?', (account_id, limit, offset)).fetchall()
        return {**dict(row), 'calls':[dict(r) for r in calls], 'connections':[dict(r) for r in connections], 'audit':[dict(r) for r in audit]}

    def block(self, account_id, blocked, actor):
        if not isinstance(blocked, bool):
            raise HTTPException(422, 'blocked phải là boolean')
        with self.store._connection(write=True) as conn:
            if not conn.execute('UPDATE customer_accounts SET blocked=? WHERE account_id=?', (int(blocked), account_id)).rowcount:
                raise HTTPException(404, 'Không tìm thấy tài khoản')
            self.audit(conn, actor, 'account.block' if blocked else 'account.unblock', account_id=account_id)
        return {'account_id':account_id, 'blocked':blocked}

    def metrics(self, since, until):
        if not math.isfinite(since) or not math.isfinite(until) or since > until or until-since > 366*86400:
            raise HTTPException(422, 'Khoảng thời gian tối đa 366 ngày')
        now = self.store.clock()
        with self.store._connection() as conn:
            calls = conn.execute('SELECT c.*,r.status AS request_status,r.wait_deadline FROM dashboard_calls c LEFT JOIN dashboard_requests r USING(call_id) WHERE c.created_at BETWEEN ? AND ?', (since, until)).fetchall()
            active = dict(conn.execute("SELECT lifecycle,COUNT(*) FROM dashboard_calls WHERE lifecycle!='ended' GROUP BY lifecycle").fetchall())
            durations = [r[0] for r in conn.execute("SELECT SUM(MAX(0,r.ended_at-r.created_at)) FROM dashboard_rooms r JOIN dashboard_calls c USING(call_id) WHERE c.lifecycle='ended' AND r.ended_at IS NOT NULL AND c.created_at BETWEEN ? AND ? GROUP BY c.call_id", (since,until))]
            waiting_since = conn.execute("SELECT MIN(r.wait_deadline-120) FROM dashboard_requests r JOIN dashboard_calls c USING(call_id) WHERE c.lifecycle='waiting'").fetchone()[0]
            latencies = sorted(r[0] for r in conn.execute("SELECT t.latency_ms FROM audit_trail t JOIN dashboard_calls c USING(session_id) WHERE (julianday(t.created_at)-2440587.5)*86400 BETWEEN ? AND ? AND t.latency_ms IS NOT NULL", (since,until)))
            provider_errors = conn.execute("SELECT COUNT(*) FROM audit_trail WHERE (julianday(created_at)-2440587.5)*86400 BETWEEN ? AND ? AND json_extract(decision_json,'$.nlu_error') IS NOT NULL", (since,until)).fetchone()[0]
            observations = dict(conn.execute('SELECT kind,COUNT(*) FROM dashboard_observations WHERE created_at BETWEEN ? AND ? GROUP BY kind', (since, until)).fetchall())
            gaps = conn.execute('SELECT COUNT(*) FROM dashboard_transcript_gaps WHERE started_at BETWEEN ? AND ?', (since, until)).fetchone()[0]
            heartbeats = [dict(r) for r in conn.execute("SELECT subject,seen_at,status FROM dashboard_presence WHERE subject LIKE 'worker:%' AND seen_at>?", (now-86400,))]
            pending = {name: conn.execute('SELECT COUNT(*) FROM '+table+' WHERE '+column+' IS NULL').fetchone()[0] for name,table,column in [('outbox','dashboard_outbox','published_at'),('commands','dashboard_commands','completed_at'),('text','dashboard_text_messages','dispatched_at')]}
        ended = [r for r in calls if r['lifecycle']=='ended']
        booked = sum(r['booking_status']=='booked' for r in calls)
        percentile = lambda q: latencies[max(0,math.ceil(len(latencies)*q)-1)] if latencies else None
        return {'source':'SQLite dashboard / audit_trail / admission', 'updated_at':now, 'since':since, 'until':until,
                'calls':len(calls), 'unique_accounts':len({r['account_id'] for r in calls if r['account_id']}), 'active':active,
                'ended':len(ended), 'callback':sum(r['request_status']=='callback' for r in calls),
                'booked':booked, 'booking_rate':booked/len(calls) if calls else None,
                'average_duration_seconds':sum(durations)/len(durations) if durations else None,
                'duration_source':'sum of ended room lifetimes per ended call, including connection/wait time',
                'current_wait_seconds':max(0,now-waiting_since) if waiting_since is not None else 0,
                'latency':{'source':'committed audit_trail.latency_ms', 'samples':len(latencies), 'p50_ms':percentile(.5), 'p95_ms':percentile(.95)},
                'provider_errors':provider_errors, 'observations':observations, 'transcript_gaps':gaps, 'worker_heartbeats':heartbeats, 'pending':pending}

    def start_monitor(self, call_id, session):
        with self.store._connection(write=True) as conn:
            call = self.store._call(conn, call_id)
            room = conn.execute('SELECT room_name FROM dashboard_rooms WHERE call_id=? AND ended_at IS NULL ORDER BY created_at DESC LIMIT 1', (call_id,)).fetchone()
            if call['lifecycle']=='ended' or not room:
                raise HTTPException(409, 'Cuộc gọi đã kết thúc hoặc chưa có phòng âm thanh')
            worker = conn.execute('SELECT seen_at FROM dashboard_presence WHERE subject=?', ('worker:'+room[0],)).fetchone()
            if worker is None or worker['seen_at']<=self.store.clock()-30:
                raise HTTPException(409, 'Âm thanh chưa sẵn sàng. Vui lòng chờ khách kết nối rồi thử lại.')
            monitor_id = uuid.uuid4().hex
            conn.execute('INSERT INTO dashboard_monitors(monitor_id,call_id,room_name,actor,auth_hash,expires_at) VALUES (?,?,?,?,?,?)',
                         (monitor_id,call_id,room[0],session['email'],session['secret_hash'],min(session['expires_at'], self.store.clock()+30)))
            self.audit(conn, session['email'], 'monitor.start', call_id=call_id)
        return {'monitor_id':monitor_id, 'room_name':room[0]}

    def monitor(self, monitor_id, session, *, stop=False):
        with self.store._connection(write=True) as conn:
            row = conn.execute('SELECT * FROM dashboard_monitors WHERE monitor_id=? AND auth_hash=?', (monitor_id,session['secret_hash'])).fetchone()
            if not row:
                raise HTTPException(404, 'Không tìm thấy phiên nghe')
            if stop:
                self.stop_monitor(conn, row)
            elif row['stopped_at'] is not None or row['expires_at']<=self.store.clock() or self.store._call(conn,row['call_id'])['lifecycle']=='ended':
                raise HTTPException(410, 'Phiên nghe đã hết hạn')
            else:
                conn.execute('UPDATE dashboard_monitors SET expires_at=? WHERE monitor_id=?', (min(session['expires_at'],self.store.clock()+30),monitor_id))
        return {'monitor_id':monitor_id, 'room_name':row['room_name'], 'acknowledged':row['acknowledged_at'] is not None}

    def stop_monitor(self, conn, row):
        if conn.execute('UPDATE dashboard_monitors SET stopped_at=? WHERE monitor_id=? AND stopped_at IS NULL', (self.store.clock(),row['monitor_id'])).rowcount:
            self.audit(conn, row['actor'], 'monitor.stop', call_id=row['call_id'])

    def reconcile_monitors(self, call_id=None):
        """Return active grants and expired identities to revoke; retry revocation until removed."""
        from src.config import settings
        allowed = {e.strip().lower() for e in settings.DASHBOARD_ALLOWED_EMAILS.split(',') if e.strip()}
        active, revoked = [], []
        with self.store._connection(write=True) as conn:
            rows = conn.execute('SELECT m.*,a.expires_at AS auth_expires,c.lifecycle FROM dashboard_monitors m LEFT JOIN dashboard_auth a ON a.secret_hash=m.auth_hash JOIN dashboard_calls c USING(call_id) WHERE (m.stopped_at IS NULL OR m.revoked_at IS NULL) AND (? IS NULL OR m.call_id=?)', (call_id,call_id)).fetchall()
            for row in rows:
                valid = row['stopped_at'] is None and row['expires_at']>self.store.clock() and (row['auth_expires'] or 0)>self.store.clock() and row['lifecycle']!='ended' and row['actor'] in allowed
                if valid:
                    active.append(dict(row))
                else:
                    self.stop_monitor(conn,row)
                    if row['revoked_at'] is None:
                        revoked.append(dict(row))
        return active, revoked
