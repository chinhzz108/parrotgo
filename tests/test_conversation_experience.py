"""Behavioral regressions for complete turns and exactly one offered decision."""

from copy import deepcopy
from unittest.mock import Mock, patch

import pytest

from src.config import settings
from src.core.graph import build_parrotgo_graph
from src.core.state import create_initial_state
from src.core.validators import validate_extractor_output
from src.services.nlu.extractor import run_llm_extractor
from src.services.qa_dispatcher import dispatch_questions
from src.services.utterance import RESUME_MESSAGE
from test_booking_suggestions import address, awaiting_pickup, ready_trip


@pytest.fixture
def chat(monkeypatch):
    monkeypatch.setattr(settings, 'LLM_MODE', 'mock')
    monkeypatch.setattr(settings, 'MAP_MODE', 'mock')
    monkeypatch.setattr(settings, 'RAG_ENABLED', False)
    graph = build_parrotgo_graph(db_manager=Mock(), persist=False)
    class Chat:
        state = create_initial_state('ux-test', '0900000000', 'Test', '2026-10-13T15:00:00+07:00', crm_profile={})
        def say(self, text):
            self.state = graph.invoke({**self.state, 'user_current_input':text}, {'configurable':{'thread_id':'ux-test'}})
            return self.state['final_response_text']
    return Chat()


def test_answer_and_confirmation_offer_only_one_decision(chat):
    awaiting_pickup(chat)
    before = deepcopy(chat.state['booking_slots'])
    reply = chat.say('Có 5 người thì đi xe nào?')
    assert chat.state['booking_slots'] == before
    assert reply.count('?') == 1
    assert 'bảy chỗ' in reply and 'đúng không' in reply
    assert chat.state['pending_suggestion'] is None
    assert chat.state['deferred_suggestion']['options'] == ['oto_7_cho']
    chat.say('Vâng')
    assert chat.state['booking_slots']['pickup']['status'] == 'confirmed'
    assert chat.state['booking_slots']['vehicle_type']['value'] is None


@pytest.mark.parametrize('utterance', ['Nói lại giúp tôi','Không nghe rõ','Nhắc lại','Nói chậm','Nói bình thường','Em nói chậm hơn một chút giúp tôi nhé'])
def test_controls_never_become_an_address(chat, utterance):
    awaiting_pickup(chat)
    chat.say('Có 5 người thì đi xe nào?')
    before = deepcopy(chat.state['booking_slots'])
    revision = chat.state['booking_revision']
    question = chat.state['presented_question']['text']
    reply = chat.say(utterance)
    assert chat.state['booking_slots'] == before
    assert chat.state['booking_revision'] == revision
    assert chat.state['turn_extracted_slots'] == []
    assert chat.state['fallback_count'] == 0
    assert reply == question
    assert chat.state['speech_rate'] == (.85 if 'chậm' in utterance else 1.0)


def test_speed_persists_and_can_be_reset(chat):
    chat.say('Nói chậm')
    assert chat.state['speech_rate'] == .85
    chat.say('Chọn xe 7 chỗ')
    assert chat.state['speech_rate'] == .85
    chat.say('Nói bình thường')
    assert chat.state['speech_rate'] == 1.0


def test_speed_control_bundled_with_fast_selection(chat):
    chat.say('Nói chậm, chọn xe 7 chỗ')
    assert chat.state['speech_rate'] == .85
    assert chat.state['booking_slots']['vehicle_type']['value'] == 'oto_7_cho'


def test_control_bundled_with_new_question_answers_the_question(chat):
    reply = chat.say('Nói chậm, xe 4 chỗ chở mấy người?')
    assert '4 hành khách' in reply
    assert chat.state['speech_rate'] == .85


def test_multiple_state_questions_are_all_answered(chat):
    reply = chat.say('Điểm đón ở đâu và giờ đón lúc mấy giờ?')
    answers = chat.state['qa_response']['metadata']['answers']
    assert len(answers) == 2
    assert answers[0]['metadata']['slot'] == 'pickup'
    assert answers[1]['metadata']['slot'] == 'pickup_time'
    assert 'chưa cung cấp điểm đón' in reply and 'thời gian đón chưa xác định' in reply


def test_multiple_domains_are_all_answered(chat):
    reply = chat.say('Xe 4 chỗ chở mấy người và chuyến đi mất bao lâu?')
    assert len(chat.state['qa_response']['metadata']['answers']) == 2
    assert '4 hành khách' in reply and 'chưa ước tính' in reply
    assert reply.count('?') == 1
    assert chat.state['pending_suggestion'] is None


@pytest.mark.parametrize('separator', [', ', ' và ', ' '])
def test_polite_request_does_not_lose_pickup(chat, separator):
    chat.say('Chọn xe 7 chỗ' + separator + 'đón tôi tại Ga Hà Nội được không?')
    slots = chat.state['booking_slots']
    assert slots['vehicle_type']['value'] == 'oto_7_cho'
    assert slots['pickup']['raw'] == 'Ga Hà Nội'
    assert slots['pickup']['requires_confirmation']
    assert chat.state['booking_status'] != 'booking_pending'


def test_many_details_have_clean_boundaries(chat):
    chat.say('Đón tôi tại Ga Hà Nội, đến Bệnh viện E, chọn xe 7 chỗ, đi 5 người, đi ngay, ghi chú có vali, giá bao nhiêu?')
    slots = chat.state['booking_slots']
    assert slots['pickup']['raw'] == 'Ga Hà Nội'
    assert slots['destination']['raw'] == 'Bệnh viện E'
    assert slots['vehicle_type']['value'] == 'oto_7_cho'
    assert slots['passengers']['value'] == 5
    assert slots['pickup_time']['value'] == 'now'
    assert slots['general_note'] == 'có vali'
    assert chat.state['turn_questions'] == ['giá bao nhiêu?']


def test_statement_passengers_are_used_for_advice(chat):
    reply = chat.say('Tôi đi 5 người, xe nào phù hợp?')
    assert chat.state['booking_slots']['passengers']['value'] == 5
    assert 'với 5 người' in reply and 'bảy chỗ' in reply
    assert 'bốn chỗ' not in reply
    assert chat.state['booking_slots']['vehicle_type']['value'] is None


def test_hypothetical_passengers_never_update_booking(chat):
    before = deepcopy(chat.state['booking_slots'])
    chat.say('Nếu đi 5 người thì chọn xe nào?')
    assert chat.state['booking_slots'] == before


def test_declining_deferred_vehicle_does_not_deny_pickup(chat):
    awaiting_pickup(chat)
    chat.say('Có 5 người thì đi xe nào?')
    before = deepcopy(chat.state['booking_slots'])
    chat.say('Không chọn xe 7 chỗ')
    assert chat.state['booking_slots'] == before
    assert chat.state['deferred_suggestion'] is None
    assert chat.state['pending_suggestion'] is None


def test_negative_choice_and_positive_correction_use_only_last_positive(chat):
    chat.say('Không muốn chọn xe 7 chỗ, lấy xe 4 chỗ')
    assert chat.state['booking_slots']['vehicle_type']['value'] == 'oto_4_cho'


def test_conjunction_inside_address_is_preserved(chat):
    chat.say('Đón tôi tại Trung tâm Văn hóa và Thể thao, Hà Nội')
    assert chat.state['booking_slots']['pickup']['raw'] == 'Trung tâm Văn hóa và Thể thao, Hà Nội'


def test_repeat_bundled_with_change_preserves_change(chat):
    awaiting_pickup(chat)
    chat.say('Nói lại giúp tôi, đổi điểm đón sang Hồ Gươm')
    assert chat.state['booking_slots']['pickup']['raw'] == 'Hồ Gươm'
    assert 'Hồ Gươm' in chat.state['booking_slots']['pickup']['formatted']
    assert chat.state['booking_slots']['pickup']['requires_confirmation']


def test_long_answer_defers_confirmation_and_ack_only_resumes(chat, monkeypatch):
    ready_trip(chat)
    answer = ' '.join(['Thông tin chính sách đã được xác minh.'] * 12)
    monkeypatch.setattr('src.services.qa_dispatcher.chroma_faq_client.search_faq_policy', lambda *a, **k: {
        'category':'static_faq','success':True,'answer_text':answer,'source':'test','metadata':{}})
    reply = chat.say('Có được hút thuốc không?')
    assert reply == answer
    assert chat.state['presented_question'] is None
    assert chat.state['resume_after_answer']
    chat.say('Vâng')
    assert chat.state['booking_status'] == 'confirming'
    assert chat.state['presented_question']['action']['action_type'] == 'confirm_booking'
    chat.say('Vâng')
    assert chat.state['booking_status'] == 'booking_pending'


def test_deferred_answer_timeout_does_not_increase_fallback(chat, monkeypatch):
    monkeypatch.setattr('src.services.qa_dispatcher.chroma_faq_client.search_faq_policy', lambda *a, **k: {
        'category':'static_faq','success':True,'answer_text':'Một ý. Hai ý. Ba ý. Bốn ý.','source':'test','metadata':{}})
    chat.say('Có được hút thuốc không?')
    assert chat.state['resume_after_answer']
    chat.say(RESUME_MESSAGE)
    assert chat.state['fallback_count'] == 0
    assert not chat.state['resume_after_answer']
    assert chat.state['presented_question'] is not None


def test_one_qa_failure_does_not_drop_other_question(chat):
    with patch('src.services.qa_dispatcher._dispatch_one', side_effect=[RuntimeError('offline'),
               {'category':'session_state','success':True,'answer_text':'Giờ đón chưa xác định.','source':'session_state','metadata':{}}]):
        reply = dispatch_questions('Điểm đón ở đâu và giờ đón lúc mấy giờ?', chat.state['booking_slots'])
    assert len(reply['metadata']['answers']) == 2
    assert not reply['success']
    assert 'chưa xử lý được' in reply['answer_text'] and 'Giờ đón' in reply['answer_text']


def test_mixed_live_turn_uses_one_full_utterance_request(monkeypatch):
    monkeypatch.setattr(settings, 'LLM_MODE', 'groq')
    text = 'Đón tôi tại Ga Hà Nội, chọn xe 7 chỗ, xe 4 chỗ giá bao nhiêu?'
    result = {'intents':['provide_info','ask_question'],'primary_intent':'provide_info','extracted_slots':[],
              'addressed_slots':[],'clarification_response':None,'confidence':1.0,'questions':['xe 4 chỗ giá bao nhiêu?']}
    with patch('src.services.nlu.extractor.validate_provider_configuration'), patch('src.services.nlu.extractor.extract_live', return_value=result) as provider:
        assert run_llm_extractor({'user_text':text})['questions'] == result['questions']
    provider.assert_called_once()
    assert provider.call_args.args[0]['user_text'] == text


def test_validator_rejects_invented_source_and_question():
    output = {'intents':['provide_info'],'extracted_slots':[{'slot_name':'pickup','value':'Invented','source_text':'Invented','metadata':{}}],
              'questions':['Invented question?']}
    result = validate_extractor_output(output, {'user_text':'Đón tôi ở Ga Hà Nội'})
    assert result['extracted_slots'] == [] and result['questions'] == []


def test_repeat_only_requested_answer_section(chat):
    chat.say('Xe 4 chỗ chở mấy người và chuyến đi mất bao lâu?')
    before = deepcopy(chat.state['booking_slots'])
    reply = chat.say('Nhắc lại phần sức chứa giúp tôi')
    assert '4 hành khách' in reply
    assert 'ước tính' not in reply
    assert chat.state['booking_slots'] == before


def test_long_answers_are_split_without_losing_sentences(chat, monkeypatch):
    answer = 'Một ý. Hai ý. Ba ý. Bốn ý. Năm ý.'
    monkeypatch.setattr('src.services.qa_dispatcher.chroma_faq_client.search_faq_policy', lambda *a, **k: {
        'category':'static_faq','success':True,'answer_text':answer,'source':'test','metadata':{}})
    assert chat.say('Có được hút thuốc không?') == answer
    assert len(chat.state['response_plan']) == 3
    assert all(part['kind'] == 'answer' for part in chat.state['response_plan'])
    assert chat.state['presented_question'] is None


def test_incomplete_provider_poi_is_confirmed_then_asks_missing_ward(chat):
    chat.say('Đón tôi tại Hồ Gươm')
    slot = chat.state['booking_slots']['pickup']
    assert slot['address_name'] == 'Hồ Gươm'
    assert slot['requires_confirmation']
    assert not chat.state['ready_to_book']
    chat.say('Vâng')
    slot = chat.state['booking_slots']['pickup']
    assert slot['status'] == 'needs_clarification'
    assert slot['clarification_kind'] == 'need_ward'
    assert slot['components'].get('ward') is None


def test_unoffered_confirmation_with_update_never_confirms_address(chat, monkeypatch):
    awaiting_pickup(chat)
    monkeypatch.setattr('src.services.qa_dispatcher.chroma_faq_client.search_faq_policy', lambda *a, **k: {
        'category':'static_faq','success':True,'answer_text':'Một ý. Hai ý. Ba ý. Bốn ý.','source':'test','metadata':{}})
    chat.say('Có được hút thuốc không?')
    assert chat.state['presented_question'] is None
    chat.say('Điểm đón đúng rồi và chọn xe 7 chỗ')
    assert chat.state['booking_slots']['pickup']['requires_confirmation']
    assert chat.state['booking_slots']['vehicle_type']['value'] == 'oto_7_cho'
