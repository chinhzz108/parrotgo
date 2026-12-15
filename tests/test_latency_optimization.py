import json
from unittest.mock import Mock, patch

import httpx
import pytest

from src.config import settings
from src.services.fast_extract import simple_reply
from src.services.llm_extractor import run_llm_extractor, _build_live_prompt, ExtractorServiceError
from src.services.provider_clients import provider_client, close_clients
from src.services.ttl_cache import TTLCache
from src.services.vietmap_client import VietmapClient
from src.services.vietmap_v4 import resolve
from src.services.voice_tuning import endpoint_delay


@pytest.mark.parametrize('phrase,slot,value', [
    ('4 chỗ', 'vehicle_type', 'oto_4_cho'), ('xe 7 chỗ ạ', 'vehicle_type', 'oto_7_cho'),
    ('đổi sang xe máy', None, 'xe máy'), ('đi ngay', 'pickup_time', 'now'),
    ('2 người', 'passengers', 2), ('mình đi ba người', 'passengers', 3),
])
def test_simple_inputs_never_call_provider(monkeypatch, phrase, slot, value):
    monkeypatch.setattr(settings, 'LLM_MODE', 'groq')
    with patch('src.services.provider_clients.provider_client', side_effect=AssertionError('unexpected remote request')):
        reply = run_llm_extractor({'user_text': phrase})
    if slot is None:
        assert reply['unsupported_vehicle'] == value
        assert reply['extracted_slots'] == []
    else:
        assert reply['extracted_slots'][0]['slot_name'] == slot
        assert reply['extracted_slots'][0]['value'] == value


@pytest.mark.parametrize('phrase', [
    '4 chỗ, đón tại Vincom', 'không lấy xe 4 chỗ', 'xe 4 chỗ được không?',
    'đúng nhưng đổi điểm đến', 'không, ở phường Lê Đại Hành', '2 người, đi lúc 9 giờ',
    'ừ đúng rồi nhưng đổi điểm đến', 'ừ đúng rồi?', 'ừ không đúng',
])
def test_mixed_or_negated_inputs_are_not_accepted_by_simple_rules(phrase):
    assert simple_reply({'user_text': phrase, 'last_bot_action': {'action_type': 'confirm_booking'}}) is None


def test_confirmation_and_cancel_keep_existing_context():
    assert simple_reply({'user_text': 'đúng rồi', 'last_bot_action': {'action_type': 'confirm_booking'}})['intents'] == ['confirm']
    assert simple_reply({'user_text': 'không hủy', 'last_bot_action': {'action_type': 'confirm_cancel'}})['intents'] == ['deny']
    assert simple_reply({'user_text': 'đúng rồi'}) is None


def test_cache_expires_is_bounded_and_returns_independent_values():
    now = [0]
    cache = TTLCache(max_entries=2, clock=lambda: now[0])
    cache.put('a', {'values': [1]}, 5)
    cache.get('a')['values'].append(2)
    assert cache.get('a') == {'values': [1]}
    cache.put('b', 2, 5)
    cache.put('c', 3, 5)
    assert cache.get('a') is None
    now[0] = 6
    assert cache.get('b') is None


def test_client_is_reused_and_retired_after_last_lease():
    close_clients()
    first, second = Mock(), Mock()
    factory = Mock(return_value=first)
    with provider_client('test', ('profile1',), factory) as outer:
        with provider_client('test', ('profile1',), factory) as inner:
            assert outer is inner
        with provider_client('test', ('profile2',), lambda: second):
            first.close.assert_not_called()
    first.close.assert_called_once()
    factory.assert_called_once()
    close_clients()
    second.close.assert_called_once()


def provider_json():
    return json.dumps({'intents': ['provide_info'], 'primary_intent': 'provide_info',
                       'extracted_slots': [], 'addressed_slots': [], 'clarification_response': None,
                       'confidence': 0.9})


@pytest.mark.parametrize('error', [httpx.ReadTimeout('timeout'), RuntimeError('network failure')])
def test_gemini_network_error_is_not_retried(monkeypatch, error):
    monkeypatch.setattr(settings, 'LLM_MODE', 'gemini')
    monkeypatch.setattr(settings, 'GEMINI_API_KEY', 'test-key')
    client = Mock()
    client.models.generate_content.side_effect = error
    close_clients()
    with patch('google.genai.Client', return_value=client):
        with pytest.raises(ExtractorServiceError):
            run_llm_extractor({'user_text': 'đón tôi tại một địa chỉ mới'})
    assert client.models.generate_content.call_count == 1
    close_clients()


def test_rejected_thinking_setting_retries_only_with_remaining_budget(monkeypatch):
    from google.genai.errors import ClientError
    monkeypatch.setattr(settings, 'LLM_MODE', 'gemini')
    monkeypatch.setattr(settings, 'GEMINI_API_KEY', 'test-key')
    monkeypatch.setattr(settings, 'GEMINI_THINKING_BUDGET', 0)
    client = Mock()
    client.models.generate_content.side_effect = [ClientError(400, {'message': 'thinking configuration unsupported'}), Mock(text=provider_json())]
    close_clients()
    with patch('google.genai.Client', return_value=client), patch('src.services.nlu.providers.monotonic', side_effect=[100, 102]):
        run_llm_extractor({'user_text': 'đón tôi tại một địa chỉ mới'})
    config = client.models.generate_content.call_args.kwargs['config']
    assert config.thinking_config is None
    assert config.http_options.timeout == int((settings.LLM_TIMEOUT_SECONDS - 2) * 1000)
    close_clients()


def test_prompt_omits_map_payload_but_keeps_customer_correction_context():
    prompt = _build_live_prompt({'booking_slots': {'destination': {
        'raw': 'Vincom, Hà Nội', 'clarification_kind': 'support_choice',
        'components': {'ward': 'phường Cầu Giấy'}, 'candidates': [{'ref_id': 'unneeded-reference'}],
        'coords': {'lat': 21.0, 'lng': 105.0},
    }}})
    assert 'unneeded-reference' not in prompt and '"coords"' not in prompt
    assert 'Vincom' in prompt and 'support_choice' in prompt and 'Cầu Giấy' in prompt


def autocomplete(ref='first'):
    return [{'ref_id': ref, 'name': 'Hospital', 'display': 'Hospital, Ward A, Hà Nội',
             'city': 'Hà Nội', 'ward': 'Ward A'}]


def test_map_cache_reuses_place_but_new_query_searches_again(monkeypatch):
    monkeypatch.setattr(settings, 'MAP_CACHE_TTL_SECONDS', 300)
    client = VietmapClient(mode='live', api_key='test-key')
    http = Mock()
    http.get.side_effect = [Mock(status_code=200, json=lambda: autocomplete()),
                            Mock(status_code=200, json=lambda: {'lat': 21.03, 'lng': 105.84}),
                            Mock(status_code=200, json=lambda: autocomplete())]
    client._client = http
    http.is_closed = False
    assert resolve(client, 'Hospital', {})['place_id'] == 'first'
    assert resolve(client, 'Hospital', {})['place_id'] == 'first'
    assert http.get.call_count == 2
    assert resolve(client, 'Hospital, phường mới', {})['place_id'] == 'first'
    assert http.get.call_count == 3
    assert 'phường mới' in http.get.call_args.kwargs['params']['text']


def test_map_cache_never_hides_http_failures():
    client = VietmapClient(mode='live', api_key='test-key')
    client._client = Mock(is_closed=False)
    client._client.get.return_value = Mock(status_code=503)
    assert resolve(client, 'Hospital', {})['tool_status'] == 'API_ERROR'
    assert resolve(client, 'Hospital', {})['tool_status'] == 'API_ERROR'
    assert client._client.get.call_count == 2


def test_address_corrections_get_more_pause_allowance_than_booking_approval():
    assert endpoint_delay({'action_type': 'confirm_slots'}) > endpoint_delay({'action_type': 'confirm_booking'})


def test_cache_still_checks_province_coverage_and_ignores_legacy_radius(monkeypatch):
    client = VietmapClient(mode='live', api_key='test-key')
    client._client = Mock(is_closed=False)
    client._client.get.side_effect = [Mock(status_code=200, json=lambda: autocomplete()),
                                    Mock(status_code=200, json=lambda: {'lat': 21.03, 'lng': 105.84})]
    assert resolve(client, 'Hospital', {})['tool_status'] == 'SUCCESS'
    monkeypatch.setattr(settings, 'SERVICE_RADIUS_METERS', 1)
    outcome = resolve(client, 'Hospital', {'selected_candidate': {'ref_id': 'first', 'name': 'Hospital', 'components': {'province_city': 'Hà Nội'}}})
    assert outcome['tool_status'] == 'SUCCESS'
    outcome = resolve(client, 'Hospital', {'selected_candidate': {'ref_id': 'first', 'name': 'Hospital', 'components': {'province_city': 'Thái Nguyên'}}})
    assert outcome['tool_status'] == 'SUCCESS'
    outcome = resolve(client, 'Hospital', {'selected_candidate': {'ref_id': 'first', 'name': 'Hospital', 'components': {'province_city': 'Singapore'}}})
    assert outcome['tool_status'] == 'NOT_FOUND' and outcome['clarification_kind'] == 'out_of_area'
    assert client._client.get.call_count == 2
