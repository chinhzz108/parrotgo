"""Manual booking validation and atomic booking/audit/outbox commits."""
import copy
import json
import re
import uuid
from src.core.state import empty_address_slot
from src.core.time_utils import now_iso, normalize_pickup_time
from src.core.validators import check_is_ready_to_book
from src.db.dashboard_store import DashboardConflict, _json
from src.services.map_resolver import _local_candidate
from src.services.maps.client import vietmap_client
from src.services.driver_address import result_to_driver_address
from src.db.in_memory_cache import geo_cache
from src.services.service_area import in_service_area


class DashboardBooking:
    def __init__(self, store):
        self.store = store

    def address(self, raw, role='pickup'):
        # Manual input already includes street/house details; preserve them in lookup.
        local = geo_cache.lookup_address(raw)
        candidate = _local_candidate(local[0]) if local else None
        result = candidate if candidate and candidate.get('service_area_allowed') else vietmap_client.resolve_address(raw, role=role)
        if result.get('tool_status') == 'API_ERROR':
            from fastapi import HTTPException
            raise HTTPException(503, 'Dịch vụ địa chỉ không khả dụng')
        if result.get('candidates'):
            selected = result['candidates'][0]
            result = vietmap_client.resolve_address(raw,role=role,metadata={'selected_candidate':selected}) if selected.get('ref_id') else selected
        slot = empty_address_slot()
        slot['raw'] = raw
        if in_service_area(result.get('coords'), (result.get('components') or {}).get('province_city')):
            result = {**result, 'service_area_allowed':True}
            slot.update({k:v for k,v in result_to_driver_address(result,raw,role).items() if k in slot})
            slot.update(status='extracted',requires_confirmation=True)
        return slot

    def validate(self, payload):
        phone, name = str(payload.get('phone', '')).strip(), str(payload.get('name', '')).strip()
        if not re.fullmatch(r'(?:0\d{9}|\+84\d{9})', phone) or not name or len(name) > 200:
            raise ValueError('Tên và số điện thoại không hợp lệ')
        slots = copy.deepcopy(payload.get('slots') or {})
        for field in ('pickup', 'destination'):
            slots.setdefault(field, empty_address_slot())
        slots.setdefault('vehicle_type', {'value': None, 'status': 'empty'})
        slots.setdefault('passengers', {'value': None, 'status': 'empty'})
        stamp = now_iso('Asia/Ho_Chi_Minh')
        # Re-resolve selected addresses on the server; client coordinates are not authority.
        for role in ('pickup', 'destination'):
            supplied = slots.get(role) or {}
            if supplied.get('status') != 'confirmed':
                raise ValueError('Cần xác nhận địa chỉ đón và đến')
            resolved = self.address(supplied.get('raw') or supplied.get('formatted') or '', role)
            if not resolved.get('formatted') or not resolved.get('service_area_allowed') or resolved.get('clarification_kind') not in (None, 'confirm_place'):
                raise ValueError('Địa chỉ chưa xác minh được')
            resolved.update(status='confirmed', requires_confirmation=False, note=supplied.get('note'))
            if str(supplied.get('note') or '').strip():
                resolved['needs_pickup_detail'] = False
            slots[role] = resolved
        for stop in slots.get('stopovers', []):
            supplied = stop.get('address') or {}
            if supplied.get('status') != 'confirmed':
                raise ValueError('Cần xác nhận điểm dừng')
            resolved = self.address(supplied.get('raw') or supplied.get('formatted') or '', 'stopover')
            resolved.update(status='confirmed', requires_confirmation=False, note=supplied.get('note'))
            stop['address'] = resolved
        time_slot = slots.get('pickup_time', {})
        slots['pickup_time'] = normalize_pickup_time(time_slot.get('value'), time_slot.get('raw'), stamp)
        if not check_is_ready_to_book(slots, stamp):
            raise ValueError('Booking chưa đủ dữ liệu hoặc ngoài phạm vi phục vụ')
        return phone, name, slots, stamp

    def commit(self, call_id, email, device, token, action, payload, revision, reason='', *, validated=None):
        if action not in ('confirm', 'modify', 'cancel') or (action != 'confirm' and not reason.strip()):
            raise ValueError('Thao tác sửa/hủy cần lý do')
        validated = (validated or self.validate(payload)) if action != 'cancel' else None
        with self.store._connection(write=True) as conn:
            call = self.store._owned(conn, call_id, email, device, token)
            if call['lifecycle'] != 'operator':
                raise DashboardConflict('Take over call before changing booking')
            draft = conn.execute('SELECT * FROM dashboard_drafts WHERE call_id=?', (call_id,)).fetchone()
            if draft['revision'] != revision:
                raise DashboardConflict('Draft revision changed')
            old = conn.execute('SELECT * FROM bookings WHERE session_id=?', (call['session_id'],)).fetchone()
            if (action == 'confirm' and old) or (action != 'confirm' and (not old or old['status'] != 'confirmed')):
                raise DashboardConflict('Booking state changed')
            if action == 'cancel':
                booking_id = old['booking_id']
                conn.execute("UPDATE bookings SET status='canceled',booking_revision=booking_revision+1 WHERE booking_id=?", (booking_id,))
                status = 'canceled'
            else:
                phone, name, slots, stamp = validated
                booking_id = old['booking_id'] if old else uuid.uuid4().hex
                session_id = call['session_id'] or uuid.uuid4().hex
                contact_phone = phone
                phone = 'google:' + call['account_id'] if call['account_id'] else phone
                conn.execute('INSERT INTO customers(phone,name) VALUES (?,?) ON CONFLICT(phone) DO UPDATE SET name=excluded.name', (phone,name))
                if not call['session_id']:
                    conn.execute("INSERT INTO call_sessions(session_id,customer_phone,timezone,started_at) VALUES (?,?,'Asia/Ho_Chi_Minh',?)", (session_id, phone, stamp))
                    conn.execute('UPDATE dashboard_calls SET session_id=? WHERE call_id=?', (session_id, call_id))
                if old:
                    conn.execute('UPDATE bookings SET customer_phone=?,customer_name=?,vehicle_type=?,pickup_time=?,slots_json=?,booking_revision=booking_revision+1 WHERE booking_id=?',
                                 (phone, name, slots['vehicle_type']['value'], slots['pickup_time']['value'], _json(slots), booking_id))
                else:
                    conn.execute("INSERT INTO bookings(booking_id,session_id,customer_phone,customer_name,vehicle_type,pickup_time,slots_json,booking_revision,status,dispatch_status,created_at) VALUES (?,?,?,?,?,?,?,?, 'confirmed','not_integrated',?)",
                                 (booking_id, session_id, phone, name, slots['vehicle_type']['value'], slots['pickup_time']['value'], _json(slots), 1, stamp))
                    conn.execute('UPDATE customers SET total_trips=total_trips+1 WHERE phone=?', (phone,))
                    from src.db.operator_tasks import create_booking_task
                    create_booking_task(conn, booking_id)
                if call['account_id']:
                    conn.execute('UPDATE call_sessions SET account_id=?,contact_phone=COALESCE(contact_phone,?) WHERE session_id=?', (call['account_id'], contact_phone, session_id))
                    conn.execute('UPDATE bookings SET account_id=?,contact_phone=? WHERE booking_id=?', (call['account_id'], contact_phone, booking_id))
                status = 'booked'
            conn.execute('UPDATE dashboard_calls SET booking_status=? WHERE call_id=?', (status,call_id))
            conn.execute('UPDATE call_sessions SET booking_status=? WHERE session_id=(SELECT session_id FROM dashboard_calls WHERE call_id=?)', (status,call_id))
            after = dict(conn.execute('SELECT * FROM bookings WHERE booking_id=?', (booking_id,)).fetchone())
            # Fence AI writers of this request in the same transaction: a prepared/late bot
            # commit or an old worker fails its generation check instead of overwriting.
            fenced = conn.execute('SELECT r.request_id,r.generation FROM agent_request_sessions s JOIN agent_requests r USING(request_id) WHERE s.session_id=?',
                                  (after['session_id'],)).fetchone() if conn.execute("SELECT 1 FROM sqlite_master WHERE name='agent_requests'").fetchone() else None
            if fenced:
                conn.execute('UPDATE agent_requests SET generation=generation+1 WHERE request_id=?', (fenced['request_id'],))
            conn.execute('INSERT INTO dashboard_booking_audit(call_id,booking_id,action,before_json,after_json,reason,actor_email,created_at) VALUES (?,?,?,?,?,?,?,?)',
                         (call_id, booking_id, action, _json(dict(old) if old else {}), _json(after), reason, email, self.store.clock()))
            self.store._event(conn, call_id, 'booking.'+action, {'booking_id': booking_id, 'revision': after['booking_revision'],
                              'request_id': fenced['request_id'] if fenced else None,
                              'generation': fenced['generation'] + 1 if fenced else None})
            return {'booking_id': booking_id, 'status': after['status'], 'revision': after['booking_revision']}
