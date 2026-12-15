"""Synthetic confirmation regressions; no customer data or live providers."""
import copy
import json
import sqlite3
from unittest.mock import Mock, patch
import pytest

from src.core.nodes.state_reducer import state_reducer_node
from src.services.nlu.extractor import run_llm_extractor
from src.services.reply_polarity import polarity
from tests.test_addressbridge_booking import state, mapped
from tests.test_loc01_location_bilingual import _runner, _say, mock_runtime  # noqa: F401


@pytest.mark.parametrize('text', ['chuẩn rồi em ơi', 'đúng rồi em ơi!', 'dạ đúng rồi ạ',
                                      '  chuẩn   rồi, em ơi.  '])
def test_natural_approval(text):
    assert polarity(text) == 'confirm'


@pytest.mark.parametrize('text', ['đúng rồi em ơi?', 'không đúng em ơi',
    'đúng rồi nhưng đổi điểm đến sang Ga Hà Nội', 'đúng rồi, xe nào phù hợp?'])
def test_mixed_or_negative_is_not_whole_approval(text):
    assert polarity(text) != 'confirm'


def context(kind='proposed_address'):
    s = state()
    s['booking_slots']['destination'] = mapped('Ga Hà Nội')['slot']
    action = {'action_type': 'confirm_slots', 'target_slots': ['destination'], 'metadata': {'type': kind}}
    s.update(last_bot_action=action, response_plan=[{'kind': 'question', 'text': 'Điểm đến đúng không?'}],
             presented_question={'action': action, 'booking_revision': 0, 'response_id': 'synthetic-question'})
    return s


def extract(s, text):
    return run_llm_extractor({'user_text': text, 'booking_slots': s['booking_slots'],
        'booking_revision': s['booking_revision'], 'last_bot_action': s['last_bot_action'],
        'presented_question': s['presented_question'], 'nlu_engine': 'legacy'})


def test_mixed_approval_confirms_previous_address():
    s = context()
    text = 'đúng rồi em, đón tôi ở 15 Lê Văn Lương Hà Nội nhé'
    result = extract(s, text)
    s.update(user_current_input=text, intents=result['intents'], turn_extracted_slots=result['extracted_slots'],
             turn_addressed_slots=result['addressed_slots'], turn_address_confirmation=result.get('address_confirmation'),
             map_service_result={'addresses': {'pickup': mapped()['slot']}})
    after = state_reducer_node(s)
    assert after['booking_slots']['destination']['status'] == 'confirmed'
    assert after['booking_slots']['pickup']['requires_confirmation']


def test_mixed_approval_selects_bridge_candidate():
    s = context('bridge_candidates')
    candidate = {'slot': mapped('Ga Hà Nội')['slot'], 'revision': 0, 'target': 'destination'}
    s['booking_slots']['destination']['candidates'] = [candidate]
    result = extract(s, 'đúng rồi em, đón tôi ở 15 Lê Văn Lương Hà Nội nhé')
    selection = [u for u in result['extracted_slots'] if u['slot_name'] == 'destination']
    assert len(selection) == 1
    assert selection[0]['metadata']['customer_confirmed_candidate']
    assert polarity(selection[0]['source_text']) == 'confirm'
    assert any(u['slot_name'] == 'pickup' for u in result['extracted_slots'])


@pytest.mark.parametrize('invalid', ['unheard', 'stale'])
def test_mixed_approval_does_not_bind_invalid_question(invalid):
    s = context()
    if invalid == 'unheard':
        s['presented_question'] = None
    else:
        s['presented_question']['booking_revision'] = -1
    result = extract(s, 'đúng rồi em, đón tôi ở 15 Lê Văn Lương Hà Nội nhé')
    s.update(intents=result['intents'], turn_extracted_slots=result['extracted_slots'],
             turn_addressed_slots=result['addressed_slots'], turn_address_confirmation=result.get('address_confirmation'))
    assert state_reducer_node(s)['booking_slots']['destination']['status'] != 'confirmed'


@pytest.mark.parametrize('bridge_mode', ['off', 'on'])
def test_complete_journey_confirms_each_address_once(mock_runtime, tmp_path, monkeypatch, bridge_mode):
    from src.config import settings
    monkeypatch.setattr(settings, 'ADDRESSBRIDGE_MODE', bridge_mode)
    r = _runner(tmp_path)
    _, s = _say(r, 'Cho tôi đến Ga Hà Nội')
    assert s['last_bot_action']['target_slots'] == ['destination']
    _, s = _say(r, 'đúng rồi em, đón tôi ở 15 Lê Văn Lương Hà Nội nhé')
    assert s['booking_slots']['destination']['status'] == 'confirmed'
    assert s['last_bot_action']['target_slots'] == ['pickup']
    _, s = _say(r, 'chuẩn rồi em ơi')
    assert s['booking_slots']['pickup']['status'] == 'confirmed'
    assert s['last_bot_action']['target_slots'] == ['vehicle_type']
    assert s['fallback_count'] == 0
    _, s = _say(r, '4 chỗ')
    assert s['last_bot_action']['action_type'] == 'confirm_booking'
    _, s = _say(r, 'đúng rồi')
    assert s['booking_status'] == 'booked'
    with sqlite3.connect(tmp_path / 'db.sqlite3') as conn:
        assert conn.execute('select count(*) from bookings').fetchone()[0] == 1


@pytest.mark.parametrize('kind', ['proposed_address', 'bridge_candidates'])
def test_correction_of_same_address_never_confirms_replacement(kind):
    s = context(kind)
    result = extract(s, 'đúng rồi nhưng đổi điểm đến sang Hồ Gươm')
    assert result.get('address_confirmation') is None
    assert any(u['slot_name'] == 'destination' for u in result['extracted_slots'])
    s.update(intents=result['intents'], turn_extracted_slots=result['extracted_slots'],
             turn_addressed_slots=result['addressed_slots'], turn_address_confirmation=result.get('address_confirmation'),
             map_service_result={'addresses': {'destination': mapped('Hồ Gươm')['slot']}})
    assert state_reducer_node(s)['booking_slots']['destination']['requires_confirmation']


@pytest.mark.parametrize('kind', ['proposed_address', 'bridge_candidates'])
def test_live_sdk_keeps_mixed_utterance_and_binds_question(monkeypatch, kind):
    from src.config import settings
    from src.services.provider_clients import close_clients
    from src.services.nlu.providers import _provider_cooldowns
    monkeypatch.setattr(settings, 'LLM_MODE', 'cerebras')
    monkeypatch.setattr(settings, 'CEREBRAS_API_KEY', 'synthetic-key')
    close_clients()
    _provider_cooldowns.clear()
    s = context(kind)
    s['booking_slots']['destination']['candidates'] = [
        {'slot': mapped()['slot'], 'target': 'destination', 'revision': 0}]
    text = 'đúng rồi em, đón tôi ở 15 Lê Văn Lương Hà Nội nhé'
    raw = {'intents': ['confirm', 'provide_info'], 'extracted_slots': [
        {'slot_name': 'pickup', 'value': '15 Lê Văn Lương Hà Nội',
         'source_text': '15 Lê Văn Lương Hà Nội', 'metadata': {'operation': 'replace'}}],
        'addressed_slots': ['pickup']}
    client = Mock()
    client.chat.completions.create.return_value.choices = [Mock(message=Mock(content=json.dumps(raw)))]
    try:
        with patch('openai.OpenAI', return_value=client):
            result = extract(s, text)
        assert result['address_confirmation']['target'] == 'destination'
        assert client.chat.completions.create.call_count == 1
        assert client.chat.completions.create.call_args.kwargs['messages'][1]['content'] == text
    finally:
        close_clients()


def test_mixed_provider_error_does_not_fall_back(monkeypatch):
    from src.config import settings
    from src.services.nlu.errors import ExtractorServiceError
    monkeypatch.setattr(settings, 'LLM_MODE', 'cerebras')
    with (patch('src.services.nlu.extractor.validate_provider_configuration'), patch(
        'src.services.nlu.extractor.extract_live', side_effect=ExtractorServiceError('cerebras', 'timeout')),
        patch('src.services.nlu.extractor.mock_extract', side_effect=AssertionError('no mock fallback'))):
        with pytest.raises(ExtractorServiceError, match='timeout'):
            extract(context(), 'đúng rồi em, đón tôi ở 15 Lê Văn Lương Hà Nội nhé')


@pytest.mark.parametrize('invalid', [None, 'stale', 'wrong_target', 'missing'])
def test_model_reference_for_mixed_confirmation(monkeypatch, invalid):
    from src.services.nlu.model import validate
    from src.services.nlu.errors import ExtractorServiceError
    s = context()
    text = 'đúng rồi em, đón tôi ở 15 Lê Văn Lương Hà Nội nhé'
    ref = {'kind': 'question', 'response_id': 'synthetic-question', 'revision': 0, 'target': 'destination'}
    if invalid == 'stale':
        ref['revision'] = -1
    elif invalid == 'wrong_target':
        ref['target'] = 'pickup'
    raw = {'intents': ['confirm', 'provide_info'],
           'intent_sources': {'confirm': 'đúng rồi em', 'provide_info': 'đón tôi ở 15 Lê Văn Lương Hà Nội nhé'},
           'references': [] if invalid == 'missing' else [ref], 'addressed_slots': ['pickup'],
           'extracted_slots': [{'slot_name': 'pickup', 'value': '15 Lê Văn Lương Hà Nội',
                               'source_text': '15 Lê Văn Lương Hà Nội', 'metadata': {'operation': 'replace'}}]}
    ctx = {'nlu_engine': 'model_v2', 'user_text': text, 'booking_slots': s['booking_slots'],
           'booking_revision': 0, 'presented_question': s['presented_question']}
    if invalid:
        with pytest.raises(ExtractorServiceError):
            validate(raw, ctx)
        return
    result = validate(raw, ctx)
    s.update(nlu_engine='model_v2', turn_nlu_engine='model_v2', intents=result['intents'], turn_references=result['references'],
             turn_extracted_slots=result['extracted_slots'], turn_addressed_slots=result['addressed_slots'],
             map_service_result={'addresses': {'pickup': mapped()['slot']}})
    assert state_reducer_node(s)['booking_slots']['destination']['status'] == 'confirmed'


@pytest.mark.parametrize('mixed', [False, True])
@pytest.mark.parametrize('engine', ['legacy', 'model_v2'])
def test_real_bridge_candidate_is_confirmed_once(mock_runtime, tmp_path, monkeypatch, mixed, engine):
    from src.config import settings
    monkeypatch.setattr(settings, 'ADDRESSBRIDGE_MODE', 'on')
    monkeypatch.setattr(settings, 'NLU_ENGINE', engine)
    r = _runner(tmp_path)
    r.initialize_greeting('Xe đón ở đâu?')
    s = r.voice_snapshot()
    address = mapped('Ga Hà Nội')['slot']
    candidate = {'slot': copy.deepcopy(address), 'revision': s['booking_revision'],
                 'target': 'destination', 'id': 'synthetic-candidate', 'source': 'synthetic'}
    address.update(candidates=[candidate], status='needs_clarification', clarification_kind='bridge_candidates')
    s['booking_slots']['destination'] = address
    action = {'action_type': 'clarify_address', 'target_slots': ['destination'], 'metadata': {'type': 'bridge_candidates'}}
    question = {'action': action, 'booking_revision': s['booking_revision'], 'response_id': 'bridge-question',
                'candidate_choices': [{'target': 'destination', 'index': 0}]}
    r.graph.update_state({'configurable': {'thread_id': r.session_id}}, {
        'booking_slots': s['booking_slots'], 'last_bot_action': action, 'presented_question': question,
        'addressbridge_mode': 'on', 'response_plan': [{'kind': 'question', 'text': 'Điểm đến đúng không?'}]})
    text = 'đúng rồi em, đón tôi ở 15 Lê Văn Lương Hà Nội nhé' if mixed else 'chuẩn rồi em ơi'
    if engine == 'model_v2':
        approval = 'đúng rồi em' if mixed else text
        refs = [{'kind': kind, 'response_id': 'bridge-question', 'revision': s['booking_revision'],
                 'target': 'destination', **({'index': 0} if kind == 'candidate' else {})}
                for kind in ['question', 'candidate']]
        updates = [{'slot_name': 'destination', 'value': approval, 'source_text': approval,
                    'metadata': {'operation': 'replace', 'bridge_selection': 0}}]
        if mixed:
            updates.append({'slot_name': 'pickup', 'value': '15 Lê Văn Lương Hà Nội',
                            'source_text': '15 Lê Văn Lương Hà Nội', 'metadata': {'operation': 'replace'}})
        proposal = {'intents': ['confirm', 'provide_info'], 'intent_sources': {'confirm': approval, 'provide_info': text},
                    'extracted_slots': updates, 'addressed_slots': ['pickup'] if mixed else [], 'references': refs}
        monkeypatch.setattr('src.services.nlu.model.infer', Mock(return_value=proposal))
    _, after = _say(r, text)
    assert after['booking_slots']['destination']['status'] == 'confirmed'
    assert not after['booking_slots']['destination']['requires_confirmation']
    assert not after['booking_slots']['destination']['candidates']
    assert after['last_bot_action']['target_slots'] == ['pickup']


@pytest.mark.parametrize('text', ['đúng rồi em ơi, chọn xe 7 chỗ', 'đúng rồi em, đi ngay'])
def test_other_slot_update_keeps_address_confirmation(text):
    s = context()
    result = extract(s, text)
    s.update(intents=result['intents'], turn_extracted_slots=result['extracted_slots'],
             turn_addressed_slots=result['addressed_slots'], turn_address_confirmation=result.get('address_confirmation'))
    after = state_reducer_node(s)
    assert after['booking_slots']['destination']['status'] == 'confirmed'
    assert not after['booking_slots']['destination']['requires_confirmation']


@pytest.mark.parametrize('detail', ['incomplete', 'pickup_detail', 'denied'])
def test_confirmation_preserves_required_address_detail(detail):
    s = context()
    slot = s['booking_slots']['destination']
    if detail == 'incomplete':
        slot['components'] = {}
    elif detail == 'pickup_detail':
        slot['needs_pickup_detail'] = True
    result = extract(s, 'không đúng' if detail == 'denied' else 'chuẩn rồi em ơi')
    s.update(intents=result['intents'], turn_extracted_slots=result['extracted_slots'],
             turn_addressed_slots=result['addressed_slots'], turn_address_confirmation=result.get('address_confirmation'))
    after = state_reducer_node(s)['booking_slots']['destination']
    assert after['status'] != 'confirmed'
    if detail == 'pickup_detail':
        assert after['clarification_kind'] == 'pickup_detail'


@pytest.mark.parametrize('invalid', ['unheard', 'stale', 'unresolved'])
def test_bridge_metadata_cannot_bypass_question_or_map_guard(invalid):
    s = context('bridge_candidates')
    s['booking_slots']['destination']['candidates'] = [
        {'slot': mapped()['slot'], 'target': 'destination', 'revision': 0}]
    selected = mapped()['slot']
    if invalid == 'unheard':
        s['presented_question'] = None
    elif invalid == 'stale':
        s['presented_question']['booking_revision'] = -1
    else:
        selected = copy.deepcopy(s['booking_slots']['destination'])
    s.update(intents=['provide_info'], turn_extracted_slots=[{'slot_name': 'destination', 'value': 'đúng rồi',
        'source_text': 'đúng rồi', 'metadata': {'bridge_selection': 0, 'customer_confirmed_candidate': True}}],
        map_service_result={'addresses': {'destination': selected}})
    assert state_reducer_node(s)['booking_slots']['destination']['status'] != 'confirmed'
