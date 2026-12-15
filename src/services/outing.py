"""Optional, sourced outing advice; reducer owns its state, never auto-books."""

import copy
import json
import re
from functools import lru_cache
from pathlib import Path

from src.config import settings
from src.services.service_area import explicit_province, province_key
from src.services.nlu.rules import _result


@lru_cache(maxsize=1)
def places():
    path = Path(__file__).with_name('catalogs') / 'outing_places.v1.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    if data['schema_version'] != 1:
        raise ValueError('Unsupported outing catalog')
    return [{**place, 'checked_at':data['checked_at']} for place in data['places']]


def interpret_outing(context):
    text = str(context.get('user_text') or '').strip()
    active = context.get('outing_state')
    start = bool(re.search(r'\b(?:đi chơi|gợi ý (?:chỗ|nơi|địa điểm)|đi đâu chơi)\b', text, re.I))
    if not start and not active:
        return None
    if active and re.search(r'\b(?:bỏ qua|thôi|không cần|không thích|đặt xe|đón tôi|điểm đến|điểm đón|hủy|nói lại|nói chậm)\b', text, re.I):
        return None
    # Explicit destinations leave advice and return to address confirmation.
    if active and re.match(r'^(?:(?:cho tôi|tôi muốn)\s+)?(?:đi|đến|tới)\s+(?!chơi\b|ăn\b|uống\b|mua sắm\b|dạo\b|tham quan\b|đâu\b)', text, re.I):
        return None
    # Independent questions continue through QA; the reducer keeps advice.
    from src.services.nlu.rules import _has_question
    if active and not start and _has_question(text.lower()):
        return None
    event = {'start': start}
    activity = next((name for name, pattern in [('shopping',r'mua sắm'),('dining',r'ăn uống|đi ăn|ăn gì|uống|cà phê'),('sightseeing',r'dạo|tham quan|ngắm|di tích|bảo tàng')]
                     if re.search(pattern,text,re.I)), None)
    if activity:
        event['activity'] = activity
    area = explicit_province(text)
    if not area:
        from src.db.in_memory_cache import normalize_geo_key
        from src.services.admin_normalizer import POST_MERGER_PROVINCES, PROVINCE_MERGER_MAP
        key = normalize_geo_key(text)
        mentioned = {province for alias, province in {**POST_MERGER_PROVINCES, **PROVINCE_MERGER_MAP}.items()
                     if re.search(r'\b' + re.escape(alias) + r'\b',key)}
        if len(mentioned) == 1:
            area = mentioned.pop()
    if area:
        event['province'] = area
    current_question = context.get('presented_question')
    if active and active.get('options') and current_question and (current_question.get('action', {}).get('metadata') or {}).get('type') == 'outing':
        options = active['options']
        selected = [p for p in options if p['name'].casefold() in text.casefold()
                    and (re.search(r'\b(?:chọn|đi|đến|lấy)\b',text,re.I) or text.casefold().strip(' .!') == p['name'].casefold())
                    and not re.search(r'\b(?:không|đừng|chưa)\b',text,re.I)]
        ordinal = re.fullmatch(r'(?:(?:chọn|đi|đến|cho tôi đến)\s+)?(?:(?:địa điểm|chỗ|số|thứ)\s+)?(1|2|một|hai|đầu tiên|thứ nhất|thứ hai)[.!]*', text, re.I)
        if ordinal:
            index = 0 if ordinal[1].lower() in {'1','một','đầu tiên','thứ nhất'} else 1
            selected = options[index:index+1]
        if len(selected) == 1:
            place = selected[0]
            value = place['name'] + ', ' + place['address']
            result = _result(['provide_info'], [{'slot_name':'destination','value':value,'source_text':text,
                             'metadata':{'operation':'replace','raw_full':value,'outing_place_id':place['id']}}], ['destination'])
            return {**result, 'outing_event':{'selected':place['id']}}
    return {**_result(['chit_chat'], [], []), 'outing_event':event}


def reduce_outing(state):
    old = copy.deepcopy(state.get('outing_state'))
    text = state.get('user_current_input','')
    event = state.get('outing_event')
    if event and event.get('selected'):
        return None
    if not event:
        if state.get('turn_extracted_slots') or (set(state.get('intents') or []) & {'cancel','request_operator'}) or ((state.get('turn_nlu_engine') or state.get('nlu_engine')) != 'model_v2' and re.search(r'\b(?:bỏ qua|thôi|không cần|không thích|không chọn|đặt xe|hủy)\b', text, re.I)):
            return None
        return old
    if event.get('dismiss'):
        return None
    current = {} if event.get('start') else old or {}
    for key in ('activity','province'):
        if event.get(key):
            current[key] = event[key]
    if not current.get('province'):
        pickup = state['booking_slots']['pickup']
        if pickup.get('status') == 'confirmed':
            current['province'] = (pickup.get('components') or {}).get('province_city')
    current['options'] = copy.deepcopy([p for p in places() if p['activity'] == current.get('activity') and province_key(p['province']) == province_key(current.get('province'))][:2]) if settings.OUTING_ENABLED else []
    return current


def render_outing(current):
    if not current.get('activity'):
        return 'Mình muốn đi ăn uống, mua sắm hay dạo chơi, tham quan ạ?'
    if not current.get('province'):
        return 'Mình muốn tìm địa điểm ở tỉnh hoặc thành phố nào ạ?'
    options = current.get('options') or []
    if not options:
        return 'Em chưa có gợi ý phù hợp ở khu vực này. Mình muốn đi đến địa điểm cụ thể nào ạ?'
    names = ' hay '.join(p['name'] for p in options)
    return f"Ở {current['province']}, em có gợi ý {names}. Mình muốn chọn địa điểm nào ạ?"
