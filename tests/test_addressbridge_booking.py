"""Synthetic booking regressions; no customer transcript or live provider."""
import asyncio
import copy
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from src.config import settings
from src.core.state import create_initial_state, empty_address_slot
from src.core.nodes.state_reducer import state_reducer_node
from src.services.addressbridge_runtime import proposals, session_configuration
from src.addressbridge.resources_data import validated_catalog
from src.services.map_resolver import resolve_address_update
from src.services.nlu.extractor import run_llm_extractor


def state():
    return create_initial_state('synthetic', '0', 'Test', '2026-10-16T08:00:00+07:00')


def mapped(name='Lotte Mall West Lake Hanoi'):
    slot = empty_address_slot()
    slot.update(address_name=name, formatted=name + ', Hà Nội', raw=name,
                coords={'lat': 21.04, 'lng': 105.8}, components={'ward': 'Tây Hồ', 'province_city': 'Hà Nội'},
                service_area_allowed=True, location_precision='poi', requires_confirmation=True, status='extracted')
    return {'slot': slot, 'tool_status': 'SUCCESS'}


def test_workbook_build_is_reproducible_and_preserves_collisions(tmp_path):
    from scripts.build_addressbridge_catalog import build, ROOT
    source = ROOT / 'src/addressbridge/parrotgo_doc_sai_ten.xlsx'
    body = build(source, tmp_path / 'one')
    build(source, tmp_path / 'two')
    assert len(body['entries']) == 213
    assert len({e['id'] for e in body['entries']}) == 213
    aliases = defaultdict(set)
    for entry in body['entries']:
        assert entry['source_sha256'] == hashlib.sha256(source.read_bytes()).hexdigest()
        assert entry['verification_status'] == 'candidate_only'
        assert 'coords' not in entry
        for alias in entry['aliases']:
            aliases[alias.casefold()].add(entry['canonical'])
    assert len(aliases) == 1042
    assert sum(len(v) > 1 for v in aliases.values()) == 8
    for p in (tmp_path / 'one').rglob('*'):
        if p.is_file():
            assert p.read_bytes() == (tmp_path / 'two' / p.relative_to(tmp_path / 'one')).read_bytes()


@pytest.mark.parametrize('text,house,alley,lane', [
    ('Ngõ 12 phố Thử Nghiệm, Hà Nội', None, '12', None),
    ('Số 12A-14 ngõ 4 ngách 3 phố Thử Nghiệm, Hà Nội', '12A-14', '4', '3'),
    ('Đường 3 Tháng 2, Hà Nội', None, None, None),
    ('Tòa S102 khu đô thị Thử Nghiệm, Hà Nội', None, None, None),
])
def test_parser_preserves_numeric_roles(text, house, alley, lane):
    from src.addressbridge.parser import parse_address
    result = parse_address(text)
    assert (result.house_number, result.alley_number, result.sub_alley_number) == (house, alley, lane)
    assert result.original_input == text


def test_aliases_keep_details_and_exclude_other_provinces():
    result = proposals('cổng 2 lốt te mon, tòa A, Hà Nội')
    assert result and all(p['query'].startswith('cổng 2 ') and p['query'].endswith(', tòa A, Hà Nội') for p in result)
    assert not proposals('lốt te mon, Hải Phòng')
    assert not proposals('lốt te monxyz, Hà Nội')
    from src.services.addressbridge_runtime import local_analysis
    from unittest.mock import patch
    with patch('src.addressbridge.resolver.resolve', side_effect=AssertionError('Hanoi crosswalk must not handle other provinces')):
        legacy_aliases, analysis = local_analysis('vinh quang, Hải Phòng')
        assert legacy_aliases and analysis is None


def test_missing_resources_disable_new_sessions_without_network(tmp_path, monkeypatch):
    import src.addressbridge.resources_data as resources
    monkeypatch.setattr(resources, 'RESOURCE_ROOT', tmp_path)
    monkeypatch.setattr(settings, 'ADDRESSBRIDGE_MODE', 'on')
    validated_catalog.cache_clear()
    try:
        assert session_configuration() == {'addressbridge_mode': 'off', 'addressbridge_version': None}
    finally:
        validated_catalog.cache_clear()


def test_packaged_data_is_independent_of_mutable_data_volume():
    from src.addressbridge.candidate_retriever import ROOT
    from src.addressbridge.resolver import resolve
    assert ROOT == Path(__file__).resolve().parents[1] / 'src/addressbridge/resources'
    assert validated_catalog()['catalog_version']
    result = resolve('22 phố Báo Khánh, Hàng Trống, Hoàn Kiếm, Hà Nội')
    assert len(result['successors']) == 2 and result['coordinates'] is None


def test_packaged_facade_imports_with_empty_external_data(tmp_path):
    import os
    import shutil
    import subprocess
    import sys
    root = Path(__file__).resolve().parents[1]
    package = tmp_path / 'src'
    package.mkdir()
    (package / '__init__.py').write_text('', encoding='utf-8')
    shutil.copytree(root / 'src/addressbridge', package / 'addressbridge', ignore=shutil.ignore_patterns('__pycache__', '*.xlsx'))
    (package / 'services').mkdir()
    (package / 'services/__init__.py').write_text('', encoding='utf-8')
    shutil.copy(root / 'src/services/addressbridge.py', package / 'services/addressbridge.py')
    (tmp_path / 'data').mkdir()
    command = "from src.services.addressbridge import resolve_hanoi_address; from src.addressbridge.resources_data import validated_catalog; assert len(validated_catalog()['entries'])==213; r=resolve_hanoi_address('22 ph\\u1ed1 B\\u00e1o Kh\\u00e1nh, H\\u00e0ng Tr\\u1ed1ng, Ho\\u00e0n Ki\\u1ebfm, H\\u00e0 N\\u1ed9i'); assert len(r['successors'])==2 and r['coordinates'] is None"
    result = subprocess.run([sys.executable, '-c', command], cwd=tmp_path,
        env={**os.environ, 'PYTHONPATH': str(tmp_path)}, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


def test_corrupt_checksum_disables_bridge_without_affecting_legacy(tmp_path, monkeypatch):
    import src.addressbridge.resources_data as resources
    import shutil
    shutil.copytree(resources.RESOURCE_ROOT, tmp_path / 'resources')
    (tmp_path / 'resources/speech_places.v1.json').write_text('{}', encoding='utf-8')
    monkeypatch.setattr(resources, 'RESOURCE_ROOT', tmp_path / 'resources')
    monkeypatch.setattr(settings, 'ADDRESSBRIDGE_MODE', 'on')
    validated_catalog.cache_clear()
    try:
        assert session_configuration()['addressbridge_mode'] == 'off'
    finally:
        validated_catalog.cache_clear()


def test_bridge_proposal_cannot_confirm_or_commit_without_current_choice(monkeypatch):
    import src.services.map_resolver as resolver
    from src.services.addressbridge_runtime import bridge_result
    s = state()
    failed = {'slot': empty_address_slot(), 'tool_status': 'NOT_FOUND'}
    lookup = Mock(return_value=mapped())
    lookup.street_candidates = None
    version = validated_catalog()['catalog_version']
    result = bridge_result('lốt te mon, Hà Nội', failed, lookup, target='pickup', revision=4, version=version)
    assert result['tool_status'] == 'AMBIGUOUS'
    assert not result['slot']['coords'] and not result['slot']['requires_confirmation']
    s['booking_slots']['pickup'] = result['slot']
    update = {'value': 'đúng rồi', 'source_text': 'đúng rồi', 'metadata': {
        'bridge_selection': 0, '_bridge_mode': 'on', '_bridge_revision': 5}}
    assert resolve_address_update(update, 'pickup', None, s['booking_slots'])['tool_status'] == 'AMBIGUOUS'
    update['metadata']['_bridge_revision'] = 4
    chosen = resolve_address_update(update, 'pickup', None, s['booking_slots'])
    assert chosen['tool_status'] == 'SUCCESS' and chosen['slot']['requires_confirmation']
    update['source_text'] = 'không đúng'
    assert resolve_address_update(update, 'pickup', None, s['booking_slots'])['tool_status'] == 'AMBIGUOUS'


def test_shadow_keeps_original_result_and_makes_no_extra_map_call(monkeypatch):
    import src.services.map_resolver as resolver
    base = mapped()
    legacy = Mock(return_value=base)
    monkeypatch.setattr(resolver, '_resolve_address_update', legacy)
    update = {'value': 'lốt te mon, Hà Nội', 'metadata': {'_bridge_mode': 'shadow'}}
    assert resolve_address_update(update, 'pickup', None, state()['booking_slots']) is base
    legacy.assert_called_once()


@pytest.mark.parametrize('answer,value', [('4', 'oto_4_cho'), ('7', 'oto_7_cho'), ('bảy', 'oto_7_cho')])
def test_short_vehicle_choice_is_contextual(answer, value, monkeypatch):
    monkeypatch.setattr(settings, 'LLM_MODE', 'mock')
    context = {'user_text': answer, 'booking_slots': state()['booking_slots'],
               'last_bot_action': {'action_type': 'ask_slot', 'target_slots': ['vehicle_type']}}
    result = run_llm_extractor(context)
    assert result['extracted_slots'][0]['value'] == value
    context['last_bot_action']['target_slots'] = ['pickup']
    assert not any(u['slot_name'] == 'vehicle_type' for u in run_llm_extractor(context)['extracted_slots'])


def test_hesitant_confirmation_never_becomes_address_or_bypasses_delivery(monkeypatch):
    from src.services.voice_controller import classify
    action = {'action_type': 'confirm_slots', 'target_slots': ['destination'], 'metadata': {'type': 'proposed_address'}}
    context = {'user_text': 'Ừm đúng rồi.', 'last_bot_action': action, 'booking_slots': state()['booking_slots']}
    monkeypatch.setattr(settings, 'LLM_MODE', 'mock')
    result = run_llm_extractor(context)
    assert 'confirm' in result['intents'] and not result['extracted_slots']
    assert classify(context['user_text'], question_delivered=False, action=action) == 'backchannel'
    assert classify(context['user_text'], question_delivered=True, action=action) == 'content'


def test_outside_area_replacement_drops_old_province_and_preserves_other_slot(monkeypatch):
    import src.services.map_resolver as resolver
    slots = state()['booking_slots']
    slots['pickup'].update(raw='12 đường Thử Nghiệm, Hồ Chí Minh', clarification_kind='out_of_area')
    before = copy.deepcopy(slots['destination'])
    lookup = Mock(return_value={'tool_status': 'NOT_FOUND'})
    monkeypatch.setattr(resolver.geo_cache, 'lookup_address', lambda q: [])
    monkeypatch.setattr(resolver.vietmap_client, 'resolve_address', lookup)
    result = resolve_address_update({'value': 'Sân bay Nội Bài, Hà Nội', 'metadata': {'operation': 'augment'}}, 'pickup', None, slots)
    assert 'Hồ Chí Minh' not in result['slot']['raw']
    assert lookup.called and slots['destination'] == before


def test_unresolved_address_change_blocks_old_confirmation_even_with_vehicle_update():
    s = state()
    s.update(intents=['confirm', 'change_info'], user_current_input='Đồng ý, đổi điểm đến giúp tôi',
             turn_extracted_slots=[{'slot_name': 'vehicle_type', 'value': 'oto_7_cho', 'metadata': {}}],
             last_bot_action={'action_type': 'confirm_booking', 'target_slots': ['pickup', 'destination'], 'metadata': {'booking_revision': 0}})
    result = state_reducer_node(s)
    assert result['pending_address_edits'] == ['destination']
    assert not result['ready_to_book'] and result['booking_status'] != 'booking_pending'


def test_semantic_no_progress_counts_raw_changes_but_excludes_questions():
    s = state()
    s['booking_slots']['pickup'].update(status='needs_clarification', clarification_kind='out_of_area')
    s.update(last_bot_action={'action_type': 'clarify_address', 'target_slots': ['pickup'], 'metadata': {'type': 'out_of_area'}}, intents=['provide_info'])
    for index in range(3):
        s['turn_extracted_slots'] = [{'slot_name': 'pickup', 'value': 'another raw ' + str(index), 'metadata': {}}]
        s.update(state_reducer_node(s))
    assert s['address_progress']['pickup'] == 3 and s['awaiting_support_choice']
    s['intents'] = ['ask_question']
    result = state_reducer_node(s)
    assert result['address_progress']['pickup'] == 3


def test_map_budget_and_deadline_propagate_into_parallel_workers(monkeypatch):
    from src.services.map_budget import RequestBudget, use_budget, consume
    from src.services.map_execution import ordered_map
    from src.services.deadline import run_before, remaining
    from time import perf_counter
    monkeypatch.setattr(settings, 'MAP_PARALLEL_ENABLED', True)
    budget = RequestBudget(6)
    with use_budget(budget):
        assert run_before(perf_counter() + 1, ordered_map, lambda _: (consume(), remaining(30))[1], range(6))
        with pytest.raises(TimeoutError):
            consume()
    assert budget.left == 0


def test_resume_choice_retains_tail_and_processes_it_once(monkeypatch):
    from src.services.voice_controller import VoiceController, resume_choice
    text = 'Tôi muốn đặt mới, đón tại địa điểm thử nghiệm'
    assert resume_choice(text) == ('new', 'đón tại địa điểm thử nghiệm')
    async def exercise():
        c = SimpleNamespace(resuming=False, closed=False, final_parts=[text], pending_action={},
            user_finished=0, user_speaking=False, partial='', segments=[], terminal=False,
            session=SimpleNamespace(clear_user_turn=Mock()), resume_offer={'test': True},
            resume_choice_failed=AsyncMock(), begin_turn=AsyncMock(return_value=1), launch_process=Mock())
        async def choose(choice):
            c.resume_offer = None
            return True
        c.choose_resume = AsyncMock(side_effect=choose)
        monkeypatch.setattr('src.services.voice_controller.asyncio.sleep', AsyncMock())
        await VoiceController._endpoint(c)
        c.choose_resume.assert_awaited_once_with('new')
        c.launch_process.assert_called_once_with('đón tại địa điểm thử nghiệm', 1)
    asyncio.run(exercise())


def test_graph_nodes_offer_and_apply_only_current_bridge_choice(monkeypatch):
    import src.services.map_resolver as resolver
    from src.core.nodes.map_service import map_service_node
    from src.core.nodes.action_policy import action_policy_node
    monkeypatch.setattr(settings, 'ADDRESSBRIDGE_MODE', 'on')
    monkeypatch.setattr(settings, 'LLM_MODE', 'mock')
    s = state()
    def lookup(update, *args):
        if update['value'].startswith('lốt'):
            return {'slot': empty_address_slot(), 'tool_status': 'NOT_FOUND'}
        return mapped()
    monkeypatch.setattr(resolver, '_resolve_address_update', lookup)
    s.update(intents=['provide_info'], turn_extracted_slots=[{'slot_name': 'pickup', 'value': 'lốt te mon, Hà Nội', 'metadata': {}}])
    s.update(map_service_node(s))
    s.update(state_reducer_node(s))
    s.update(action_policy_node(s))
    assert s['last_bot_action']['metadata']['type'] == 'bridge_candidates'
    candidates = s['booking_slots']['pickup']['candidates']
    assert candidates[0]['revision'] == s['booking_revision']
    result = run_llm_extractor({'user_text': 'đúng rồi', 'booking_slots': s['booking_slots'],
        'booking_revision': s['booking_revision'], 'last_bot_action': s['last_bot_action']})
    assert result['extracted_slots'][0]['metadata']['bridge_selection'] == 0
    s.update(intents=result['intents'], turn_extracted_slots=result['extracted_slots'])
    s.update(map_service_node(s))
    s.update(state_reducer_node(s))
    assert not s['booking_slots']['pickup']['requires_confirmation']
    assert s['booking_slots']['pickup']['status'] == 'confirmed'
    assert not s['booking_slots']['pickup']['candidates']
    assert s['booking_slots']['pickup']['raw'] == 'lốt te mon, Hà Nội'
    assert s['booking_status'] != 'booking_pending'


def test_bridge_template_and_presented_question_expose_only_top_candidate():
    from src.services.templates import render_template_by_action
    from src.services.response_planner import make_response_plan
    s = state()
    s['booking_slots']['pickup'].update(
        status='needs_clarification', clarification_kind='bridge_candidates',
        candidates=[
            {'formatted': 'Đại học Bách Khoa, 1 Đại Cồ Việt'},
            {'formatted': 'Đại học Bách Khoa, Giải Phóng'},
        ],
    )
    action = {'action_type': 'clarify_address', 'target_slots': ['pickup'],
              'metadata': {'type': 'bridge_candidates'}}
    text = render_template_by_action(action, s['booking_slots'])
    assert '1 Đại Cồ Việt' in text
    assert 'Giải Phóng' not in text
    assert 'phương án' not in text.lower()
    plan = make_response_plan(s, action, text, {}, None)
    assert plan['presented_question']['candidate_choices'] == [{'target': 'pickup', 'index': 0}]


def test_provider_failure_in_bridge_is_not_a_false_miss_or_mock():
    from src.services.addressbridge_runtime import bridge_result
    base = {'slot': empty_address_slot(), 'tool_status': 'NOT_FOUND'}
    failure = {'slot': empty_address_slot(), 'tool_status': 'API_ERROR'}
    lookup = Mock(return_value=failure)
    assert bridge_result('lốt te mon, Hà Nội', base, lookup, target='pickup', revision=0,
                         version=validated_catalog()['catalog_version']) is failure


def test_explicit_operator_request_wins_before_address_routing(monkeypatch):
    monkeypatch.setattr(settings, 'LLM_MODE', 'groq')
    monkeypatch.setattr('src.services.nlu.extractor.extract_live', Mock(side_effect=AssertionError('No live calls allowed')))
    context = {'user_text': 'Cho tôi gặp tổng đài viên, điểm đến chưa đúng', 'booking_slots': state()['booking_slots']}
    result = run_llm_extractor(context)
    assert result['intents'] == ['request_operator'] and not result['extracted_slots']


def test_distance_synonym_reaches_tool_and_total_fare_is_explicit():
    from src.services.qa_dispatcher import execute_route_qa_tool, _dispatch_one
    assert execute_route_qa_tool('Lộ trình khoảng bao nhiêu km nhỉ?', state()['booking_slots']) is not None
    result = _dispatch_one('Tổng tiền chuyến này là bao nhiêu?', state()['booking_slots'])
    assert result['source'] == 'total_fare_unavailable' and 'chưa có giá tổng' in result['answer_text']


def test_candidate_choice_requires_a_presented_question():
    from src.services.address_dialogue import focused_reply
    s = state()
    s['booking_slots']['pickup']['candidates'] = [{'target': 'pickup', 'revision': 0}]
    result = focused_reply({'user_text': '1', 'booking_revision': 0, 'booking_slots': s['booking_slots'],
        'presented_question': None, 'last_bot_action': {'action_type': 'clarify_address', 'target_slots': ['pickup'], 'metadata': {'type': 'bridge_candidates'}}})
    assert result['intents'] == ['unclear'] and not result['extracted_slots']


def test_session_mode_is_pinned_and_legacy_checkpoint_defaults_off(monkeypatch):
    from src.core.nodes.session_init import session_init_node
    monkeypatch.setattr(settings, 'ADDRESSBRIDGE_MODE', 'off')
    current = state()
    monkeypatch.setattr(settings, 'ADDRESSBRIDGE_MODE', 'on')
    assert state()['addressbridge_mode'] == 'on'
    current['crm_profile'] = {}
    assert session_init_node(current)['addressbridge_mode'] == 'off'
    del current['addressbridge_mode']
    assert session_init_node(current)['addressbridge_mode'] == 'off'


def test_http_request_limit_is_shared_and_cache_does_not_consume(monkeypatch):
    from src.services.map_budget import RequestBudget, use_budget
    from src.services.vietmap_v4 import _get_json
    from src.services.ttl_cache import TTLCache
    transport = Mock()
    transport.get.return_value = SimpleNamespace(status_code=200, json=lambda: [{'ref_id': 'synthetic'}])
    client = SimpleNamespace(api_key='synthetic-test-key', _v4_cache=TTLCache(), _get_http_client=lambda: transport)
    monkeypatch.setattr(settings, 'MAP_CACHE_TTL_SECONDS', 300)
    budget = RequestBudget(6)
    with use_budget(budget):
        for i in range(6):
            _get_json(client, 'https://example.invalid/autocomplete/v4', {'text': str(i)})
        _get_json(client, 'https://example.invalid/autocomplete/v4', {'text': '0'})
        with pytest.raises(TimeoutError):
            _get_json(client, 'https://example.invalid/autocomplete/v4', {'text': 'seventh'})
    assert transport.get.call_count == 6
