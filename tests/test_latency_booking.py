from unittest.mock import patch

from src.cli.runner import SessionRunner
from src.config import settings
from src.core.state import empty_address_slot
from src.db.in_memory_cache import GeoCache


def test_optimized_graph_still_requires_both_addresses_and_final_approval(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, 'LLM_MODE', 'mock')
    monkeypatch.setattr(settings, 'GEO_DATA_PATH', str(tmp_path / 'places.json'))
    cache = GeoCache()

    def resolve(update, target, **kwargs):
        slot = empty_address_slot()
        slot.update(raw=str(update['value']), address_name=f'Test {target}',
                    formatted=f'Test {target}, Ward A, Hà Nội',
                    components={'ward': 'Ward A', 'province_city': 'Hà Nội'},
                    coords={'lat': 21.03, 'lng': 105.84}, service_area_allowed=True,
                    location_precision='anchor', status='extracted', requires_confirmation=True)
        return {'slot': slot, 'tool_status': 'SUCCESS'}

    with patch('src.cli.runner.geo_cache', cache), patch('src.core.nodes.map_service.resolve_address_update', side_effect=resolve):
        runner = SessionRunner(phone='0900000000', name='Test', db_path=str(tmp_path / 'booking.db'))
        runner.handle_turn('4 chỗ')
        runner.handle_turn('đón tôi tại địa điểm A')
        config = {'configurable': {'thread_id': runner.session_id}}
        state = runner.graph.get_state(config).values
        assert state['last_bot_action']['action_type'] == 'confirm_slots'
        assert not state['ready_to_book']
        runner.handle_turn('đúng rồi')
        runner.handle_turn('đi đến địa điểm B')
        runner.handle_turn('đúng rồi')
        state = runner.graph.get_state(config).values
        assert state['last_bot_action']['action_type'] == 'confirm_booking'
        assert state['booking_status'] != 'booked'
        assert {'nlu', 'reducer', 'policy', 'response', 'persistence', 'turn_total'} <= runner.last_latency_ms.keys()
        runner.handle_turn('đúng rồi')
        state = runner.graph.get_state(config).values
        assert state['booking_status'] == 'booked'
        assert runner.is_session_terminal()
