"""Production conversation regressions, independent of live providers."""

from copy import deepcopy
from unittest.mock import patch

import pytest

from src.config import settings
from src.core.state import create_initial_state
from src.services.nlu.extractor import run_llm_extractor


def context(text, target='destination'):
    return {'user_text': text, 'booking_slots': create_initial_state(
        'test', '0', 'Test', '2026-10-15T15:00:00+07:00')['booking_slots'],
        'last_bot_action': {'action_type': 'confirm_slots', 'target_slots': [target],
                            'metadata': {'type': 'proposed_address'}}}


@pytest.mark.parametrize('text', ['alo', 'A lô?', 'xin chào', 'chào em ạ', 'em ơi'])
def test_greeting_is_answered_without_changing_pending_address(text):
    from src.services.qa_dispatcher import handle_chitchat
    ctx = context(text)
    before = deepcopy(ctx)
    with patch('src.services.nlu.extractor.extract_live', side_effect=AssertionError('local greeting')):
        result = run_llm_extractor(ctx)
    assert result['questions'] == [text]
    assert result['intents'] == ['ask_question']
    assert not result['extracted_slots']
    assert ctx == before
    assert 'nghe rõ' in handle_chitchat(text)['answer_text']


def test_outing_stays_useful_with_catalog_disabled(tmp_path, monkeypatch):
    from src.cli.runner import SessionRunner
    monkeypatch.setattr(settings, 'OUTING_ENABLED', False)
    monkeypatch.setattr(settings, 'GEO_DATA_PATH', str(tmp_path / 'places.json'))
    runner = SessionRunner('0', 'Test', db_path=str(tmp_path / 'booking.db'))
    assert 'ăn uống' in runner.handle_turn('Đi chơi.')
    assert runner.voice_snapshot()['booking_slots']['destination']['raw'] is None
    assert 'tỉnh hoặc thành phố' in runner.handle_turn('dạo chơi')
    assert 'địa điểm cụ thể' in runner.handle_turn('Hà Nội')
    assert runner.voice_snapshot()['outing_state']['options'] == []
    with patch('src.services.map_resolver.geo_cache.lookup_address', return_value=[]), patch(
        'src.services.map_resolver.vietmap_client.resolve_address', return_value={'tool_status': 'NOT_FOUND'}
    ) as lookup:
        runner.handle_turn('Đi Hồ Tây.')
    assert lookup.call_args.args[0] == 'Hồ Tây'
    assert runner.voice_snapshot()['outing_state'] is None


@pytest.mark.parametrize('target', ['pickup', 'destination'])
@pytest.mark.parametrize('text', ['Đi Hồ Tây.', 'đi đến Hồ Tây ở Hà Nội', 'tới Hồ Tây'])
def test_explicit_destination_overrides_pickup_focus(text, target):
    result = run_llm_extractor(context(text, target))
    update = result['extracted_slots'][0]
    assert update['slot_name'] == 'destination'
    assert update['value'].startswith('Hồ Tây')
    assert update['metadata']['operation'] == 'replace'
    assert update['source_text'] == text


def test_retired_radius_faq_cannot_override_current_policy():
    from src.services.qa_dispatcher import _dispatch_one
    stale = {'success': True, 'answer_text': 'Chỉ phục vụ trong bán kính 100 km quanh Nhà Quốc hội.'}
    with patch('src.services.qa_dispatcher.chroma_faq_client.search_faq_policy', return_value=stale):
        answer = _dispatch_one('Có giới hạn quãng đường không?', context('')['booking_slots'])
    assert answer['source'] == 'service_area_policy'
    assert 'Hà Nội' in answer['answer_text'] and '100' not in answer['answer_text']


def test_identity_is_parrotgo():
    from src.services.qa_dispatcher import handle_chitchat
    assert 'ParrotGo' in handle_chitchat('em là ai')['answer_text']
    assert 'Xanh SM' not in handle_chitchat('em là ai')['answer_text']


def test_hanoi_availability_and_retired_radius_questions_use_policy():
    from src.services.service_area import coverage_answer
    assert 'có hỗ trợ tại Hà Nội' in coverage_answer('Hồ Tây ở Hà Nội có được không?')
    assert '100' not in coverage_answer('Còn giới hạn 100 km không?')


def test_greeting_is_acknowledged_during_address_support_choice():
    from src.services.response_planner import make_response_plan
    from src.services.qa_dispatcher import handle_chitchat
    state = create_initial_state('test', '0', 'Test', '2026-10-15T15:00:00+07:00')
    action = {'action_type': 'general_reply', 'target_slots': ['destination'], 'metadata': {'type': 'support_choice'}}
    result = make_response_plan(state, action, 'Mình cho em thêm tên đường ạ?', handle_chitchat('alo'), None)
    assert [part['kind'] for part in result['response_plan']] == ['answer', 'question']
    assert 'nghe rõ' in result['response_plan'][0]['text']


@pytest.mark.parametrize('spoken, expected', [
    ('ô sừn pạt Gia Lâm', 'Ocean Park Gia Lâm'),
    ('e on mon Long Biên', 'Aeon Mall Long Biên'),
    ('lốt te mon Tây Hồ', 'Lotte Mall Tây Hồ'),
    ('Lăng Bác', 'Lăng Chủ tịch Hồ Chí Minh'),
])
def test_spoken_poi_aliases_are_normalized_conservatively(spoken, expected):
    from src.services.maps.normalization import preprocess_spoken_address
    assert preprocess_spoken_address(spoken) == expected


def test_booking_address_update_clears_stale_location_question():
    from src.core.nodes.state_reducer import state_reducer_node
    s = create_initial_state('test', '0', 'Test', '2026-10-15T15:00:00+07:00')
    s.update(
        pending_location_query='Hồ Tây', intents=['provide_info'],
        turn_extracted_slots=[{'slot_name': 'destination', 'value': 'Lăng Bác',
                               'source_text': 'Cho tôi đi Lăng Bác', 'metadata': {}}],
        map_service_result={'addresses': {}},
    )
    assert state_reducer_node(s)['pending_location_query'] is None
def test_confirming_destination_acknowledges_it_before_returning_to_pickup():
    from src.services.response_planner import make_response_plan
    from src.services.templates import render_template_by_action

    s = create_initial_state('transition', '0900000000', 'Khách', '2026-10-17T21:29:29+07:00')
    s['booking_slots']['destination'].update(
        raw='Bệnh viện E', formatted='Bệnh viện E, Phường Nghĩa Đô, Thành phố Hà Nội',
        status='confirmed', requires_confirmation=False,
    )
    s['booking_slots']['pickup'].update(
        raw='Hạ Long', status='needs_clarification', clarification_kind='need_place',
        input_level='place', components={'ward': 'Đặc khu Vân Đồn', 'province_city': 'Tỉnh Quảng Ninh'},
    )
    s.update(
        intents=['confirm'],
        turn_previous_action={'action_type': 'confirm_slots', 'target_slots': ['destination'],
                              'metadata': {'type': 'proposed_address'}},
    )
    action = {'action_type': 'clarify_address', 'target_slots': ['pickup'],
              'metadata': {'type': 'need_place'}}
    question = render_template_by_action(action, s['booking_slots'])
    plan = make_response_plan(s, action, question, {}, None)['response_plan']

    assert plan[0]['kind'] == 'answer'
    assert 'xác nhận điểm đến là Bệnh viện E' in plan[0]['text']
    assert plan[-1]['kind'] == 'question'
    assert 'điểm đón là Hạ Long' in plan[-1]['text']


def test_confirming_destination_uses_english_acknowledgement_for_english_session():
    from src.services.response_planner import make_response_plan
    from src.services.templates import render_template_by_action

    s = create_initial_state('transition-en', '0900000000', 'Customer', '2026-10-17T21:29:29+07:00')
    s['response_language'] = 'en'
    s['booking_slots']['destination'].update(
        raw='Benh vien E', formatted='Benh vien E, Hanoi',
        status='confirmed', requires_confirmation=False,
    )
    s['booking_slots']['pickup'].update(
        raw='Ha Long', status='needs_clarification', clarification_kind='need_place',
        input_level='place', components={'province_city': 'Quang Ninh'},
    )
    s.update(
        intents=['confirm'],
        turn_previous_action={'action_type': 'confirm_slots', 'target_slots': ['destination'],
                              'metadata': {'type': 'proposed_address'}},
    )
    action = {'action_type': 'clarify_address', 'target_slots': ['pickup'],
              'metadata': {'type': 'need_place'}}
    question = render_template_by_action(action, s['booking_slots'])
    plan = make_response_plan(s, action, question, {}, None)['response_plan']

    assert plan[0]['text'].startswith("I've confirmed your destination")
    assert 'xác nhận' not in plan[0]['text']
@pytest.mark.parametrize('question', [
    'Những loại ô tô nào?',
    'Có các loại ô tô nào?',
    'Tổng đài có ô tô gì?',
])
def test_vehicle_catalog_questions_do_not_fall_through_to_rag(question):
    from src.services.qa_dispatcher import dispatch_questions
    answer = dispatch_questions(question, context('')['booking_slots'])
    assert answer['source'] == 'vehicle_capacity_config'
    assert answer['success'] is True
    assert 'ô tô bốn chỗ' in answer['answer_text']
    assert 'ô tô bảy chỗ' in answer['answer_text']
    assert 'quy định' not in answer['answer_text']
