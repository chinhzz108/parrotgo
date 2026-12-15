import os
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for key, value in {
    'LLM_MODE': 'mock', 'MAP_MODE': 'mock', 'RAG_ENABLED': 'false',
    'ADDRESSBRIDGE_MODE': 'off',
    'PERSISTENT_DB_PATH': str(ROOT/'.tmp/call-fix-review-20261016/routing-bookings.sqlite3'),
    'ADMISSION_DB_PATH': str(ROOT/'.tmp/call-fix-review-20261016/routing-admission.sqlite3'),
}.items():
    os.environ[key] = value
import json
from unittest.mock import patch
from src.config import settings
from src.core.state import create_initial_state
from src.services.nlu.extractor import run_llm_extractor
rows = []
texts = {'change_time': 'Đổi giờ đón sang ngay bây giờ.',
         'repeat_and_change_vehicle': 'Nói lại giúp tôi, đổi sang xe 7 chỗ.',
         'repeat_information': 'Cho tôi nghe lại thông tin.', 'noise': 'ờ à xờ rờ'}
for mode in ['mock', 'groq']:
    settings.LLM_MODE = mode
    for name, text in texts.items():
        context = {'user_text': text, 'booking_slots': create_initial_state(
            'synthetic', '0', 'Synthetic', '2026-10-16T08:00:00+07:00')['booking_slots'],
            'last_bot_action': {'action_type': 'ask_slot', 'target_slots': ['pickup'], 'metadata': {}}}
        with patch('src.services.nlu.extractor.validate_provider_configuration'), patch(
            'src.services.nlu.extractor.extract_live', side_effect=AssertionError('provider_intercepted')):
            try:
                r = run_llm_extractor(context)
                row = {'case': name, 'input': text, 'configured_mode': mode, 'provider_needed': False,
                       'intents': r['intents'], 'updates': [{k: u.get(k) for k in ['slot_name', 'value']}
                                                          for u in r['extracted_slots']]}
            except AssertionError as exc:
                if str(exc) != 'provider_intercepted':
                    raise
                row = {'case': name, 'input': text, 'configured_mode': mode, 'provider_needed': True,
                       'result': 'not_evaluated_without_provider'}
        rows.append(row)
payload = {'scope': 'UTF-8 synthetic inputs; Groq mode only probes routing with extract_live intercepted; no network or SDK calls.', 'checks': rows}
(ROOT/'reports/call-fix-review-20261016-routing.json').write_text(
    json.dumps(payload, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
print(json.dumps(payload, ensure_ascii=False, indent=2))
