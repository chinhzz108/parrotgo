"""Durable recovery uses committed state, authorization and ownership fencing."""
import json
import sqlite3

import pytest

from src.db.dashboard_migrations import backup_database, migrate_dashboard
from src.db.sqlite_manager import SQLiteManager, PersistenceError
from src.core.state import create_initial_state


def manager(path, session):
    db = SQLiteManager(str(path))
    db.start_session(session, '0', 'Test', None, 'Asia/Ho_Chi_Minh', '2026-10-15T17:00:00+07:00')
    return db


def committed(db, session):
    state = create_initial_state(session, '0', 'Test', '2026-10-15T17:00:00+07:00')
    state.update(turn_index=1, user_current_input='synthetic', final_response_text='synthetic', booking_status='collecting')
    db.persist_turn(state)
    return state


def test_resume_requires_choice_access_and_generation_fences_old_writer(tmp_path):
    path = tmp_path / 'recovery.db'
    SQLiteManager(str(path))
    backup_database(str(path), str(tmp_path / 'before.db'))
    assert migrate_dashboard(str(path)) == 5
    old = manager(path, 'old')
    state = committed(old, 'old')
    new = manager(path, 'new')
    assert new.resumable_request() is None  # same phone is never authorization
    offer = new.resumable_request(authorized_session_id='old')
    assert offer['request_id'] == old.request_id
    with pytest.raises(PersistenceError):
        new.resume_request(offer['request_id'], 'new', authorized_session_id='unrelated')
    restored = new.resume_request(offer['request_id'], 'new', authorized_session_id='old')
    assert restored['booking_slots'] == state['booking_slots']
    assert new.request_generation == 2
    state['turn_index'] = 2
    with pytest.raises(PersistenceError, match='superseded'):
        old.persist_turn(state)
    with sqlite3.connect(path) as conn:
        assert conn.execute('SELECT count(*) FROM session_messages').fetchone()[0] == 1
        saved = json.loads(conn.execute('SELECT checkpoint_json FROM agent_requests WHERE request_id=?', (old.request_id,)).fetchone()[0])
        assert saved['turn_index'] == 1


def test_offer_expires_after_fifteen_minutes(tmp_path):
    path = tmp_path / 'expiry.db'
    SQLiteManager(str(path))
    migrate_dashboard(str(path))
    old = manager(path, 'old')
    committed(old, 'old')
    new = manager(path, 'new')
    offer = new.resumable_request(authorized_session_id='old')
    assert new.resumable_request(authorized_session_id='old', now=offer['updated_at']+901) is None
    with pytest.raises(PersistenceError, match='expired'):
        new.resume_request(offer['request_id'], 'new', authorized_session_id='old', now=offer['updated_at']+901)


def test_booking_and_checkpoint_share_transaction_and_resume_does_not_book_again(tmp_path):
    from types import SimpleNamespace
    from test_booking_suggestions import ready_trip
    path = tmp_path / 'committed.db'
    SQLiteManager(str(path))
    migrate_dashboard(str(path))
    old = manager(path, 'old')
    state = create_initial_state('old', '0', 'Test', '2026-10-15T17:00:00+07:00')
    ready_trip(SimpleNamespace(state=state))
    state.update(turn_index=1, user_current_input='synthetic approval', final_response_text='saved',
                 booking_status='booked', is_terminal=True)
    result = old.persist_turn(state)
    with sqlite3.connect(path) as conn:
        booking, checkpoint = conn.execute('SELECT booking_id,checkpoint_json FROM agent_requests WHERE request_id=?', (old.request_id,)).fetchone()
        assert booking == result['booking_id'] == json.loads(checkpoint)['booking_id']
    new = manager(path, 'new')
    restored = new.resume_request(old.request_id, 'new', authorized_session_id='old')
    assert restored['is_terminal'] and restored['booking_id'] == result['booking_id']
    with sqlite3.connect(path) as conn:
        assert conn.execute('SELECT count(*) FROM bookings').fetchone()[0] == 1


def test_expired_pickup_is_revalidated_by_reducer_before_replay():
    from src.core.nodes.state_reducer import revalidate_restored_time
    state = create_initial_state('old', '0', 'Test', '2026-10-15T17:00:00+07:00')
    state['booking_slots']['pickup_time'] = dict(value='2026-10-15T17:10:00+07:00', raw='synthetic', anchored_at=None, status='confirmed')
    state.update(ready_to_book=True, booking_revision=4)
    changes = revalidate_restored_time(state, '2026-10-15T17:20:00+07:00')
    assert not changes['ready_to_book'] and changes['booking_revision'] == 5
    assert changes['last_bot_action']['target_slots'] == ['pickup_time']
    assert state['booking_slots']['pickup_time']['status'] == 'confirmed'  # no in-place mutation
