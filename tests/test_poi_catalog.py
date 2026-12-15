import json
from pathlib import Path
from unittest.mock import patch

import pytest

from src.db.in_memory_cache import GeoCache
from src.services.address_dialogue import focused_reply
from src.services.map_resolver import resolve_address_update
from src.core.state import empty_address_slot


@pytest.mark.parametrize('target', ['pickup', 'destination', 'stopovers:0'])
@pytest.mark.parametrize('phrase,index', [
    ('c\u00e1i th\u1ee9 2', 1), ('th\u1ee9 1', 0),
    ('ch\u1ecdn c\u00e1i th\u1ee9 hai', 1), ('2', 1),
])
def test_hidden_candidate_cannot_be_selected(target, phrase, index):
    reply = focused_reply({'user_text': phrase, 'last_bot_action': {
        'action_type': 'clarify_address', 'target_slots': [target],
        'metadata': {'type': 'ab'},
    }})
    assert reply['intents'] == ['unclear']
    assert reply['extracted_slots'] == []


def test_catalog_roundtrip_and_first_branch(tmp_path, monkeypatch):
    # Legacy behaviour (ADDRESS_VERIFICATION_ENABLED=false): a bare chain name resolves its first branch.
    # With verification on, PR-06M asks which branch instead (tests/test_address_safety_pr06m.py::test_4).
    from src.config import settings
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", False)
    data = json.loads(Path('data/seed_data/places.json').read_text(encoding='utf-8'))
    cache = GeoCache()
    cache.upsert_dataset(data, replace=True)
    assert len(cache.lookup_poi_alias('vincom')) == 2
    assert cache.lookup_poi_alias('noi bai') == []
    assert cache.lookup_poi_alias('vincom thu duc') == []
    snapshot = tmp_path / 'catalog.json'
    cache.persist_snapshot(snapshot)
    exported = json.loads(snapshot.read_text(encoding='utf-8'))
    assert exported['schema_version'] == 2
    assert all(set(p) == {'place_id', 'name', 'ward', 'province', 'aliases'} for p in exported['places'])
    reloaded = GeoCache()
    assert reloaded.hydrate_snapshot(snapshot)
    with patch('src.services.map_resolver.geo_cache', reloaded), patch(
        'src.services.map_resolver.vietmap_client.resolve_address',
        return_value={'tool_status': 'NOT_FOUND', 'clarification_kind': 'not_found'},
    ) as lookup:
        outcome = resolve_address_update({'value': 'vincom'}, 'destination', None, {})
        assert outcome['tool_status'] == 'NOT_FOUND'
        first = reloaded.lookup_address('vincom')[0]
        lookup.assert_called_once_with(first['formatted_address'], role='destination')


def test_selection_without_candidates_never_searches_ordinal():
    with patch('src.services.map_resolver.vietmap_client.resolve_address') as lookup:
        result = resolve_address_update({'value': '2', 'metadata': {
            'operation': 'augment', 'candidate_selection': 1,
        }}, 'pickup', None, {'pickup': empty_address_slot()})
        assert result['tool_status'] == 'AMBIGUOUS'
        lookup.assert_not_called()
