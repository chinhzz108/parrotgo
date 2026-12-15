import asyncio


def test_voice_finals_are_fenced_after_switch_to_text():
    from tests.test_voice_controller import controller

    async def run():
        c, _runner, _session, _events = controller()
        c.set_text_mode(True)
        c.on_transcript('late voice final', True, 'stt-after-text')
        assert c.final_parts == []
        c.on_transcript('text correction', True, 'text-message-1')
        assert c.final_parts == ['text correction']
        await c.aclose()
    asyncio.run(run())


def test_voice_can_be_explicitly_reenabled_after_text_switch():
    from tests.test_voice_controller import controller

    async def run():
        c, _runner, _session, _events = controller()
        c.set_text_mode(True)
        c.set_text_mode(False)
        c.on_transcript('voice again', True, 'stt-after-reenable')
        assert c.final_parts == ['voice again']
        await c.aclose()
    asyncio.run(run())


def test_customer_reference_is_stable_and_not_internal_booking_id():
    from src.services.booking_outcome import booking_outcome, customer_reference

    booking_id = '550e8400-e29b-41d4-a716-446655440000'
    state = {'booking_status': 'booked', 'booking_slots': {}, 'response_language': 'vi', 'messages': []}
    result = booking_outcome(state, booking_id)
    assert result['booking_reference'] == customer_reference(booking_id)
    assert result['booking_reference'] in result['final_response_text']
    assert booking_id not in result['final_response_text']


def test_persistent_reference_retries_for_forced_collision(tmp_path, monkeypatch):
    import sqlite3
    from src.db.sqlite_manager import SQLiteManager
    from tests.sqlite_workers import booked_state

    db = tmp_path / 'reference.sqlite3'
    manager = SQLiteManager(str(db))
    with sqlite3.connect(db) as conn:
        conn.execute("INSERT INTO customers(phone,name) VALUES ('0900000000','Test')")
        for session in ('s1', 's2'):
            conn.execute("INSERT INTO call_sessions(session_id,customer_phone,started_at) VALUES (?,?,'now')", (session, '0900000000'))

    def forced(booking_id, salt=0):
        return 'PG-COLLISION' if salt == 0 else f'PG-RECOVERED-{salt}'

    monkeypatch.setattr('src.services.booking_outcome.customer_reference', forced)
    first = manager.persist_turn(booked_state('s1', 1, '0900000000'))
    second = manager.persist_turn(booked_state('s2', 1, '0900000000'))
    assert first['booking_reference'] != second['booking_reference']
    with sqlite3.connect(db) as conn:
        assert conn.execute('SELECT COUNT(DISTINCT customer_reference) FROM bookings').fetchone()[0] == 2
