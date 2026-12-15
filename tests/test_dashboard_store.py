"""Offline dashboard storage tests: real SQLite, independent processes/connections."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest

from src.db.dashboard_migrations import backup_database, migrate_dashboard
from src.db.dashboard_store import DashboardConflict, DashboardNotFound, DashboardStore
from src.db.sqlite_manager import SQLiteManager


@pytest.fixture
def database(tmp_path):
    path = tmp_path / 'booking.sqlite3'
    manager = SQLiteManager(str(path))
    manager.start_session('session', '0900000000', 'Test', None, 'Asia/Ho_Chi_Minh', '2026-10-13T00:00:00+07:00')
    return path


@pytest.fixture
def call(database):
    migrate_dashboard(str(database))
    now = [1000.0]
    store = DashboardStore(database, clock=lambda: now[0])
    created = store.create_call('session', 'room', {'vehicle_type': {'value': 'oto_4_cho'}})
    return store, now, created


def take_over(store, call_id):
    store.request_handoff(call_id, 'Customer requested an operator')
    token = store.claim(call_id, 'operator@example.test', 'device')
    store.acknowledge_claim(call_id, 'operator@example.test', 'device', token)
    return token


def test_migration_preserves_legacy_rows_and_is_repeatable(database, tmp_path):
    backup = tmp_path / 'before.sqlite3'
    backup_database(str(database), str(backup))
    assert migrate_dashboard(str(database)) == 5
    assert migrate_dashboard(str(database)) == 5
    for path in (database, backup):
        with closing(sqlite3.connect(path)) as conn:
            assert conn.execute('SELECT customer_phone FROM call_sessions').fetchone()[0] == '0900000000'
    with pytest.raises(FileExistsError):
        backup_database(str(database), str(backup))
    with closing(sqlite3.connect(backup)) as conn:
        assert not conn.execute("SELECT 1 FROM sqlite_master WHERE name='dashboard_calls'").fetchone()


def test_migration_rolls_back_all_ddl(database, monkeypatch):
    from src.db import dashboard_migrations as module
    monkeypatch.setattr(module, 'MIGRATIONS', ((1, ('CREATE TABLE test_partial (id TEXT)', 'INVALID SQL')),))
    with pytest.raises(sqlite3.OperationalError):
        module.migrate_dashboard(str(database))
    with closing(sqlite3.connect(database)) as conn:
        assert not conn.execute("SELECT 1 FROM sqlite_master WHERE name IN ('test_partial','dashboard_migrations')").fetchone()


def test_missing_db_is_not_silently_created(tmp_path):
    path = tmp_path / 'missing.sqlite3'
    with pytest.raises(sqlite3.OperationalError):
        migrate_dashboard(str(path))
    with pytest.raises(sqlite3.OperationalError):
        DashboardStore(path).events()
    assert not path.exists()


def test_migration_rejects_newer_database(database):
    migrate_dashboard(str(database))
    with closing(sqlite3.connect(database)) as conn, conn:
        conn.execute('INSERT INTO dashboard_migrations VALUES (99)')
    with pytest.raises(ValueError, match='newer'):
        migrate_dashboard(str(database))


def test_backup_includes_committed_wal_and_cli_migrates(database, tmp_path):
    from src.cli.dashboard import main
    backup = tmp_path / 'cli-backup.sqlite3'
    with closing(sqlite3.connect(database)) as conn:
        conn.execute('PRAGMA journal_mode=WAL')
        conn.execute("UPDATE customers SET name='Updated test name'")
        conn.commit()
        main(['--db', str(database), '--backup', str(backup)])
        with closing(sqlite3.connect(backup)) as saved:
            assert saved.execute('SELECT name FROM customers').fetchone()[0] == 'Updated test name'
    assert DashboardStore(database).events() == []


def test_access_secret_and_history_survive_restart(call):
    store, now, created = call
    restarted = DashboardStore(store.db_path)
    assert restarted.restore_call(created['access_token']) == created['call_id']
    detail = restarted.detail(created['call_id'])
    assert detail['snapshot']['vehicle_type']['value'] == 'oto_4_cho'
    assert 'access_hash' not in detail and 'claim_token' not in detail
    assert created['access_token'] not in str(restarted.events())
    with pytest.raises(DashboardNotFound):
        restarted.restore_call('0900000000')


def test_call_and_outbox_roll_back_together(call, monkeypatch):
    store, _, created = call
    def fail(*args):
        raise sqlite3.OperationalError('Simulated outbox failure')
    monkeypatch.setattr(store, '_event', fail)
    with pytest.raises(sqlite3.OperationalError):
        store.request_handoff(created['call_id'], 'help')
    assert store.detail(created['call_id'])['lifecycle'] == 'bot'
    assert store.detail(created['call_id'])['request'] is None


def test_parallel_claims_have_one_winner(call):
    store, now, created = call
    call_id = created['call_id']
    store.request_handoff(call_id, 'help')
    def claim(index):
        try:
            return DashboardStore(store.db_path, clock=lambda: now[0]).claim(call_id, 'operator@example.test', f'device-{index}')
        except DashboardConflict:
            return None
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(claim, range(16)))
    assert sum(token is not None for token in results) == 1
    assert store.detail(call_id)['lifecycle'] == 'connecting'
    assert len([event for event in store.events() if event['topic'] == 'handoff.claimed']) == 1


def test_operator_cannot_claim_two_calls_and_queue_is_durable(call):
    store, _, created = call
    other = store.create_call(None, 'other-room')['call_id']
    store.request_handoff(created['call_id'], 'first')
    store.request_handoff(other, 'second')
    assert len(DashboardStore(store.db_path).queue()) == 2
    store.claim(created['call_id'], 'operator@example.test', 'device')
    with pytest.raises(DashboardConflict, match='another call'):
        store.claim(other, 'operator@example.test', 'other-device')
    assert len(store.queue()) == 1


def test_failed_claim_returns_queue_and_old_ack_is_rejected(call):
    store, _, created = call
    call_id = created['call_id']
    store.request_handoff(call_id, 'help')
    old = store.claim(call_id, 'operator@example.test', 'device')
    store.release_claim(call_id, 'operator@example.test', 'device', old)
    new = store.claim(call_id, 'operator@example.test', 'device')
    with pytest.raises(DashboardConflict):
        store.acknowledge_claim(call_id, 'operator@example.test', 'device', old)
    store.acknowledge_claim(call_id, 'operator@example.test', 'device', new)
    assert store.detail(call_id)['lifecycle'] == 'operator'


def test_claim_timeout_and_queue_deadlines(call):
    store, now, created = call
    call_id = created['call_id']
    store.request_handoff(call_id, 'help')
    token = store.claim(call_id, 'operator@example.test', 'device')
    now[0] += 30
    with pytest.raises(DashboardConflict):
        store.acknowledge_claim(call_id, 'operator@example.test', 'device', token)
    store.expire()
    assert store.detail(call_id)['request']['status'] == 'waiting'
    now[0] = 1120
    store.expire()
    assert store.detail(call_id)['request']['status'] == 'callback'
    assert store.detail(call_id)['rooms'][0]['ended_at'] == 1120
    now[0] = 1000 + 24 * 60 * 60
    store.expire()
    assert store.detail(call_id)['request']['status'] == 'expired'
    event_count = len(store.events())
    store.expire()
    assert len(store.events()) == event_count


def test_reconnect_and_grace_expiry_never_restart_bot(call):
    store, now, created = call
    call_id = created['call_id']
    token = take_over(store, call_id)
    store.operator_disconnected(call_id, 'operator@example.test', 'device', token)
    now[0] += 59
    store.operator_reconnected(call_id, 'operator@example.test', 'device', token)
    assert store.detail(call_id)['lifecycle'] == 'operator'
    store.operator_disconnected(call_id, 'operator@example.test', 'device', token)
    now[0] += 60
    with pytest.raises(DashboardConflict):
        store.operator_reconnected(call_id, 'operator@example.test', 'device', token)
    store.expire()
    assert store.detail(call_id)['lifecycle'] == 'ended'
    assert store.detail(call_id)['request']['status'] == 'callback'


def test_draft_revisions_and_commit_retry(call, monkeypatch):
    store, _, created = call
    call_id = created['call_id']
    token = take_over(store, call_id)
    assert store.save_draft(call_id, 'operator@example.test', 'device', token, {'name': 'Test'}, 0) == 1
    with pytest.raises(DashboardConflict):
        store.save_draft(call_id, 'operator@example.test', 'device', token, {'name': 'Old tab'}, 0)
    event = store._event
    def fail(*args):
        raise sqlite3.OperationalError('Simulated write failure')
    monkeypatch.setattr(store, '_event', fail)
    with pytest.raises(sqlite3.OperationalError):
        store.save_draft(call_id, 'operator@example.test', 'device', token, {'name': 'New'}, 1)
    assert store.detail(call_id)['draft']['revision'] == 1
    monkeypatch.setattr(store, '_event', event)
    assert store.save_draft(call_id, 'operator@example.test', 'device', token, {'name': 'New'}, 1) == 2


def test_transcripts_separate_tracks_finalize_and_deduplicate(call):
    store, _, created = call
    call_id = created['call_id']
    first = store.append_transcript(call_id, 'room', 'item', 'customer', 'customer-track', 'hello', is_final=False, occurred_at=1000)
    assert store.append_transcript(call_id, 'room', 'item', 'customer', 'customer-track', 'hello there', is_final=True, occurred_at=1001) == first
    count = len(store.events())
    store.append_transcript(call_id, 'room', 'item', 'customer', 'customer-track', 'hello', is_final=False, occurred_at=1002)
    assert len(store.events()) == count
    store.append_transcript(call_id, 'room', 'item', 'operator', 'operator-track', 'yes', is_final=True, occurred_at=1001)
    assert [row['speaker'] for row in store.transcripts(call_id)] == ['customer', 'operator']
    with pytest.raises(DashboardConflict):
        store.append_transcript(call_id, 'room', 'item', 'customer', 'customer-track', 'changed', is_final=True, occurred_at=1002)
    other = store.create_call(None, 'other-room')['call_id']
    with pytest.raises(DashboardConflict):
        store.append_transcript(other, 'room', 'other-item', 'customer', 'track', 'bad', is_final=True, occurred_at=1002)


def test_transcript_gap_does_not_end_call_or_destroy_draft(call):
    store, _, created = call
    call_id = created['call_id']
    take_over(store, call_id)
    gap = store.record_transcript_gap(call_id, 'room', 'customer-track', 1000, 'STT unavailable', ended_at=1002)
    assert gap > 0
    assert store.detail(call_id)['lifecycle'] == 'operator'
    assert store.detail(call_id)['draft']['revision'] == 0
    assert store.events()[-1]['topic'] == 'transcript.gap'
    with pytest.raises(ValueError):
        store.record_transcript_gap(call_id, 'room', 'track', 1000, 'error', ended_at=999)


def test_outbox_restart_replay_and_acknowledgement(call):
    store, _, created = call
    store.request_handoff(created['call_id'], 'help')
    events = DashboardStore(store.db_path).events(pending_only=True)
    assert len(events) == 2
    assert store.mark_published(events[0]['event_id'])
    assert store.mark_published(events[0]['event_id'])
    assert len(store.events(pending_only=True)) == 1
    assert len(store.events()) == 2
    assert store.events(after_sequence=events[0]['sequence']) == store.events()[1:]


def test_customer_cancel_preserves_booking_state_and_rejects_old_claim(call):
    store, _, created = call
    call_id = created['call_id']
    store.request_handoff(call_id, 'help')
    token = store.claim(call_id, 'operator@example.test', 'device')
    store.cancel_request(created['access_token'])
    assert store.detail(call_id)['booking_status'] == 'collecting'
    assert store.detail(call_id)['request']['status'] == 'canceled'
    with pytest.raises(DashboardConflict):
        store.acknowledge_claim(call_id, 'operator@example.test', 'device', token)


def test_finish_requires_explicit_outcome_and_committed_booking(call):
    store, _, created = call
    call_id = created['call_id']
    token = take_over(store, call_id)
    with pytest.raises(ValueError):
        store.finish_call(call_id, 'operator@example.test', 'device', token, 'unknown')
    with pytest.raises(DashboardConflict):
        store.finish_call(call_id, 'operator@example.test', 'device', token, 'booked')
    store.finish_call(call_id, 'operator@example.test', 'device', token, 'not_booked')
    assert store.detail(call_id)['request']['status'] == 'closed'
    with closing(sqlite3.connect(store.db_path)) as conn:
        assert conn.execute('SELECT count(*) FROM bookings').fetchone()[0] == 0


def test_booked_bot_call_cannot_handoff(database):
    migrate_dashboard(str(database))
    store = DashboardStore(database)
    call_id = store.create_call('session', 'room', booking_status='booked')['call_id']
    with pytest.raises(DashboardConflict):
        store.request_handoff(call_id, 'help')
