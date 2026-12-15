from unittest.mock import patch

import pytest

from src.core.state import create_initial_state, empty_address_slot
from src.core.nodes.state_reducer import state_reducer_node
from src.core.nodes.action_policy import action_policy_node
from src.services.address_dialogue import focused_reply
from src.services.address_refinement import merge_address_detail
from src.services.map_resolver import resolve_address_update
from src.services.templates import render_template_by_action


@pytest.mark.parametrize('previous,detail,expected', [
    ('Vincom, Hà Nội', 'ở phường Lê Đại Hành', 'Vincom, phường Lê Đại Hành, Hà Nội'),
    ('Vincom, phường Cầu Giấy, Hà Nội', 'không đúng, ở phường Lê Đại Hành', 'Vincom, phường Lê Đại Hành, Hà Nội'),
    ('Vincom, Hà Nội', 'Vincom Bà Triệu', 'Vincom Bà Triệu, Hà Nội'),
    ('Vincom Bà Triệu, Hà Nội', 'Bà Triệu', 'Vincom Bà Triệu, Hà Nội'),
    ('Vincom, Hà Nội', 'Bà Triệu', 'Vincom Bà Triệu, Hà Nội'),
    ('phường Lê Đại Hành, Hà Nội', 'Vincom Bà Triệu', 'Vincom Bà Triệu, phường Lê Đại Hành, Hà Nội'),
    ('Vincom, phường Cầu Giấy, Hà Nội', 'tỉnh Bắc Ninh', 'Vincom, tỉnh Bắc Ninh'),
    ('số 12 đường Nguyễn Trãi, Hà Nội', 'số nhà 20', 'số nhà 20, đường Nguyễn Trãi, Hà Nội'),
    ('số 12 ngách 3 ngõ 20 đường Nguyễn Trãi, Hà Nội', 'đường Nguyễn Huệ', 'đường Nguyễn Huệ, Hà Nội'),
    ('Vincom, Hà Nội', 'không phải Vincom Cầu Giấy mà là Vincom Bà Triệu', 'Vincom Bà Triệu, Hà Nội'),
])
def test_merge_replaces_conflicts_and_keeps_customer_context(previous, detail, expected):
    assert merge_address_detail(previous, detail) == expected


def context(target, text, kind='proposed_address'):
    return {'user_text': text, 'last_bot_action': {
        'action_type': 'general_reply' if kind == 'support_choice' else 'confirm_slots',
        'target_slots': [target], 'metadata': {'type': kind},
    }}


@pytest.mark.parametrize('target', ['pickup', 'destination', 'stopovers:0'])
@pytest.mark.parametrize('phrase', [
    'Không đúng, ở phường Lê Đại Hành',
    'Không phải Vincom Cầu Giấy mà là Vincom Bà Triệu',
    'Không biết số nhà, nhưng ở phường Lê Đại Hành',
    'Không cần chuyển máy, ở phường Lê Đại Hành',
    'Không cần chuyển máy nhưng tôi đang ở phường Lê Đại Hành',
    'Không cần chuyển tổng đài viên, ở phường Lê Đại Hành',
    'Tôi không nhớ số nhà nhưng ở phường Lê Đại Hành',
])
def test_negative_reply_with_detail_is_an_update(target, phrase):
    reply = focused_reply(context(target, phrase))
    assert reply['intents'] == ['provide_info']
    update = reply['extracted_slots'][0]
    assert update['slot_name'] == target
    assert update['metadata']['operation'] == 'augment'
    assert 'không' not in update['value'].lower()


def test_support_choice_details_and_operator_request():
    reply = focused_reply(context('destination', 'Không cần chuyển máy, ở phường Lê Đại Hành', 'support_choice'))
    assert reply['extracted_slots'][0]['slot_name'] == 'destination'
    assert focused_reply(context('destination', 'Chuyển tổng đài viên giúp tôi'))['intents'] == ['request_operator']
    assert focused_reply(context('destination', 'Không đúng'))['intents'] == ['deny']


def test_deny_refine_reconfirm_then_accept():
    state = create_initial_state('test', '0900000000', 'Test', '2026-10-12T10:00:00+07:00')
    original = empty_address_slot()
    original.update(raw='Vincom, Hà Nội', formatted='Vincom Cầu Giấy, phường Cầu Giấy, Hà Nội',
                    components={'ward': 'phường Cầu Giấy', 'province_city': 'Hà Nội'},
                    status='extracted', requires_confirmation=True)
    state['booking_slots']['destination'] = original
    state['last_bot_action'] = context('destination', '')['last_bot_action']
    state.update(intents=['deny'], clarification_response=None)
    state.update(state_reducer_node(state))
    state.update(action_policy_node(state))
    assert state['last_bot_action']['metadata']['type'] == 'support_choice'
    assert state['awaiting_support_choice']
    reply = focused_reply({**state, 'user_text': 'Không đúng, ở phường Lê Đại Hành'})
    update = reply['extracted_slots'][0]
    map_result = {'tool_status': 'SUCCESS', 'name': 'Vincom Bà Triệu',
                  'components': {'ward': 'phường Lê Đại Hành', 'province_city': 'Hà Nội'},
                  'coords': {'lat': 21.01, 'lng': 105.85}}
    with patch('src.services.map_resolver.geo_cache.lookup_address', return_value=[]), patch(
        'src.services.map_resolver.vietmap_client.resolve_address', return_value=map_result,
    ) as search:
        resolved = resolve_address_update(update, 'destination', None, state['booking_slots'])
    assert search.call_args.args[0] == 'Vincom, phường Lê Đại Hành, Hà Nội'
    assert 'Cầu Giấy' not in search.call_args.args[0]
    state.update(intents=reply['intents'], turn_extracted_slots=[update],
                 clarification_response='detail', map_service_result={'addresses': {'destination': resolved['slot']}})
    state.update(state_reducer_node(state))
    state.update(action_policy_node(state))
    assert not state['awaiting_support_choice']
    assert state['last_bot_action']['action_type'] == 'confirm_slots'
    speech = render_template_by_action(state['last_bot_action'], state['booking_slots'])
    assert 'Vincom Bà Triệu' in speech and 'Cầu Giấy' not in speech
    state.update(intents=['confirm'], turn_extracted_slots=[], map_service_result={}, clarification_response=None)
    state.update(state_reducer_node(state))
    assert state['booking_slots']['destination']['status'] == 'confirmed'


def test_refinement_does_not_inherit_unconfirmed_map_ward():
    existing = empty_address_slot()
    existing.update(raw='Vincom', components={'ward': 'phường Cầu Giấy', 'province_city': 'Hà Nội'})
    with patch('src.services.map_resolver.geo_cache.lookup_address', return_value=[]), patch(
        'src.services.map_resolver.vietmap_client.resolve_address', return_value={'tool_status': 'NOT_FOUND'},
    ) as lookup:
        resolve_address_update({'value': 'Bà Triệu', 'metadata': {'operation': 'augment'}},
                               'destination', None, {'destination': existing})
    assert lookup.call_args.args[0] == 'Vincom Bà Triệu'


def test_correct_bare_street_without_combining_two_streets():
    assert merge_address_detail('12 Nguyễn Trãi, Hà Nội', 'Nguyễn Huệ',
                                {'street': 'đường Nguyễn Trãi'}) == 'Nguyễn Huệ, Hà Nội'
