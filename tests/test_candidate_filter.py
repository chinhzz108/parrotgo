from unittest.mock import Mock

from src.services.vietmap_v4 import deduplicate_candidates, resolve


def entry(ref, ward='Ward A', name='Hospital E', detail=None):
    return {'ref_id': ref, 'name': name, 'formatted': f'{name}, {ward}, Ha Noi',
            'components': {'ward': ward, 'province_city': 'Ha Noi', 'detail': detail}}


def test_duplicates_with_different_refs_keep_first():
    first = entry('first')
    assert deduplicate_candidates([first, entry('second')]) == [first]


def test_different_wards_remain_selectable():
    items = [entry('first'), entry('second', ward='Ward B')]
    assert deduplicate_candidates(items) == items


def test_distinct_name_or_house_number_is_not_removed():
    items = [entry('first'), entry('second', name='2 Hospital E'), entry('third', detail='2')]
    assert deduplicate_candidates(items) == items


def test_incomplete_address_is_not_merged():
    items = [entry('first', ward=''), entry('second', ward='')]
    assert deduplicate_candidates(items) == items


def row(ref, ward='Ward A'):
    return {'ref_id': ref, 'name': 'Hospital E', 'display': f'Hospital E, {ward}, Ha Noi',
            'ward': ward, 'city': 'Ha Noi'}


def test_duplicate_results_resolve_one_place():
    http = Mock()
    http.get.side_effect = [
        Mock(status_code=200, json=lambda: [row('first'), row('second')]),
        Mock(status_code=200, json=lambda: {'lat': 21.03, 'lng': 105.84}),
    ]
    client = Mock(api_key='test')
    client._get_http_client.return_value = http
    outcome = resolve(client, 'Hospital E', {})
    assert outcome['tool_status'] == 'SUCCESS'
    assert outcome['place_id'] == 'first'
    assert http.get.call_args.kwargs['params']['refid'] == 'first'


def test_multiple_distinct_results_resolve_only_first(monkeypatch):
    # Legacy baseline (ADDRESS_VERIFICATION_ENABLED=False). With verification on, two
    # same-name places in different wards ask to distinguish (test_address_reliability).
    from src.config import settings
    monkeypatch.setattr(settings, 'ADDRESS_VERIFICATION_ENABLED', False)
    http = Mock()
    http.get.side_effect = [
        Mock(status_code=200, json=lambda: [row('first'), row('second'), row('third', 'Ward B')]),
        Mock(status_code=200, json=lambda: {'lat': 21.03, 'lng': 105.84}),
    ]
    client = Mock(api_key='test')
    client._get_http_client.return_value = http
    outcome = resolve(client, 'Hospital E', {})
    assert outcome['tool_status'] == 'SUCCESS'
    assert outcome['place_id'] == 'first'
    assert http.get.call_args.kwargs['params']['refid'] == 'first'
    assert http.get.call_count == 2


def test_station_search_uses_text_ranking_and_place_coordinates():
    station = {
        'ref_id': 'minh-khai-station', 'name': 'Minh Khai Station',
        'display': 'Minh Khai Station, Xuan Phuong, Ha Noi',
        'ward': 'Xuan Phuong', 'city': 'Ha Noi',
        # Without focus, provider distance is not distance from our center.
        'distance': 200,
    }

    def get(endpoint, params):
        if 'autocomplete' in endpoint:
            if 'focus' in params or 'circle_center' in params:
                return Mock(status_code=200, json=lambda: [dict(station, ref_id='garage', name='Gara The Diep')])
            return Mock(status_code=200, json=lambda: [station])
        assert params['refid'] == station['ref_id']
        return Mock(status_code=200, json=lambda: {'lat': 21.04, 'lng': 105.74})

    client = Mock(api_key='test')
    client._get_http_client.return_value.get.side_effect = get
    outcome = resolve(client, 'ga Minh Khai', {})
    assert outcome['tool_status'] == 'SUCCESS'
    assert outcome['place_id'] == station['ref_id']


def test_text_ranked_place_in_allowed_province_has_no_radius_limit():
    http = Mock()
    http.get.side_effect = [
        Mock(status_code=200, json=lambda: [row('far-away')]),
        Mock(status_code=200, json=lambda: {'lat': 22.0, 'lng': 105.84}),
    ]
    client = Mock(api_key='test')
    client._get_http_client.return_value = http
    outcome = resolve(client, 'Hospital E', {})
    assert outcome['tool_status'] == 'SUCCESS'
    assert outcome['place_id'] == 'far-away'
