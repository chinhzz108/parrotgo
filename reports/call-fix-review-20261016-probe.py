"""Synthetic mechanism checks only; never loads customer transcript or keys."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / '.tmp/call-fix-review-20261016'
WORK.mkdir(parents=True, exist_ok=True)
for key, value in {
    'LLM_MODE': 'mock', 'MAP_MODE': 'mock', 'RAG_ENABLED': 'false',
    'ADDRESSBRIDGE_MODE': 'off',
    'PERSISTENT_DB_PATH': str(WORK / 'probe-bookings.sqlite3'),
    'ADMISSION_DB_PATH': str(WORK / 'probe-admission.sqlite3'),
}.items():
    os.environ[key] = value

import sys
sys.path.insert(0, str(ROOT))
import csv
import hashlib
import json
from unittest.mock import Mock, patch
from src.config import settings
from src.core.state import create_initial_state
from src.services.nlu.extractor import run_llm_extractor
from src.services.fast_extract import simple_reply
from src.services.map_resolver import resolve_address_update
from src.services.qa_dispatcher import execute_route_qa_tool
from src.services.voice_controller import resume_choice, classify

def slots():
    return create_initial_state('synthetic-review', '0', 'Synthetic',
                                '2026-10-16T08:00:00+07:00')['booking_slots']

checks = []
def record(name, passed, observed, scope='historical_defect_mechanism'):
    checks.append(dict(name=name, passed=bool(passed), observed=observed, scope=scope))

action = dict(action_type='confirm_slots', target_slots=['destination'],
              metadata={'type': 'proposed_address'})
settings.LLM_MODE = 'groq'
with patch('src.services.nlu.extractor.validate_provider_configuration'), \
     patch('src.services.nlu.extractor.extract_live', side_effect=AssertionError('Network forbidden')) as provider:
    r = run_llm_extractor(dict(user_text='Ừm đúng rồi.', booking_slots=slots(), last_bot_action=action))
    record('hesitant_approval', 'confirm' in r['intents'] and not r['extracted_slots'] and provider.call_count == 0,
           {'intents': r['intents'], 'slot_count': len(r['extracted_slots']), 'model_calls': provider.call_count})

ctx = dict(user_text='7', booking_slots=slots(),
           last_bot_action=dict(action_type='ask_slot', target_slots=['vehicle_type']))
r = simple_reply(ctx)
record('bare_vehicle_digit', bool(r and r['extracted_slots'][0]['value'] == 'oto_7_cho'),
       {'vehicle': r['extracted_slots'][0]['value'] if r else None})

choice, tail = resume_choice('Yêu cầu mới, đón tại địa điểm thử nghiệm')
record('resume_with_business_tail', choice == 'new' and tail == 'đón tại địa điểm thử nghiệm',
       {'choice': choice, 'tail_preserved': tail == 'đón tại địa điểm thử nghiệm'})

existing = slots()
existing['destination'].update(raw='12 đường Thử Nghiệm, Hồ Chí Minh',
                               status='needs_clarification', clarification_kind='out_of_area')
with patch('src.services.map_resolver.geo_cache.lookup_address', return_value=[]), \
     patch('src.services.map_resolver.vietmap_client.resolve_address', return_value={'tool_status': 'NOT_FOUND'}) as maps:
    r = resolve_address_update({'value': 'Sân bay Nội Bài', 'metadata': {'operation': 'augment'}},
                               'destination', None, existing)
    retained = 'Hồ Chí Minh' in r['slot']['raw']
    record('outside_area_replacement_reaches_map', maps.call_count == 1 and not retained,
           {'map_calls': maps.call_count, 'retained_rejected_province': retained})

r = execute_route_qa_tool('Lộ trình khoảng bao nhiêu km nhỉ?', slots())
record('natural_distance_routing', r is not None and r['source'] == 'route_tool',
       {'matched': r is not None, 'source': r.get('source') if r else None})

with patch('src.services.map_resolver.geo_cache.lookup_address', return_value=[]), \
     patch('src.services.map_resolver.vietmap_client.resolve_address', return_value={'tool_status': 'NOT_FOUND'}) as maps:
    resolve_address_update({'value': 'Địa điểm thử nghiệm', 'metadata': {'operation': 'replace'}},
                           'destination', 'Hà Nội', slots())
    args, kwargs = maps.call_args
    propagated = 'Hà Nội' in args[0] or kwargs.get('address_city') == 'Hà Nội'
    record('session_city_soft_hint', propagated,
           {'session_city_forwarded_as_query_or_keyword': propagated})

ctx['last_bot_action']['target_slots'] = ['pickup']
r = simple_reply(ctx)
record('digit_does_not_select_vehicle_outside_focus', r is None or not any(
    u['slot_name'] == 'vehicle_type' for u in r['extracted_slots']), {}, 'control')
before = classify('Đúng rồi', question_delivered=False, action=action)
after = classify('Đúng rồi', question_delivered=True, action=action)
record('delivery_guard_preserved', before == 'backchannel' and after == 'content',
       {'before_delivery': before, 'after_delivery': after}, 'control')

old = json.loads((ROOT/'outputs/call-analysis-20261015/metrics.json').read_text(encoding='utf-8'))
sources = {}
for name, expected in old['source_files'].items():
    p = ROOT/'parrotgo_data_user'/name
    with p.open(encoding='utf-8-sig', newline='') as stream:
        count = sum(1 for _ in csv.DictReader(stream))
    digest = hashlib.sha256(p.read_bytes()).hexdigest()
    sources[name] = {'rows': count, 'sha256': digest, 'matches_previous':
                     count == expected['rows'] and digest == expected['sha256']}
output = {'scope': 'Synthetic offline checks; no historical transcript replay or live/audio evaluation',
          'source_files': sources, 'checks': checks,
          'mechanisms_pass': sum(c['passed'] for c in checks if c['scope'] == 'historical_defect_mechanism'),
          'mechanisms_total': sum(c['scope'] == 'historical_defect_mechanism' for c in checks),
          'controls_pass': sum(c['passed'] for c in checks if c['scope'] == 'control')}
target = ROOT/'reports/call-fix-review-20261016-probes.json'
target.write_text(json.dumps(output, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
print(json.dumps(output, ensure_ascii=False, indent=2))
