"""Conservative whole-turn place replies; do not strip arbitrary unknown words."""

import re
from src.db.in_memory_cache import normalize_geo_key
from src.services.nlu.rules import _result, _address_metadata, _has_question, VEHICLE_PATTERN, TIME_PATTERN

KNOWN_PLACES = ('Hồ Tây', 'Hồ Gươm', 'Lăng Bác', 'Vincom', 'AEON Mall', 'Keangnam')
EDGE_NOISE = r'(?:ờ|ừm|ừ|à|ơ|ờm|dạ|ạ|nhé|nhá|abc|xyz|bla|blah|cái gì ấy)'


def _place_only(value, name):
    """The value is the known place itself, optionally followed by its province/city or a location qualifier."""
    from src.services.service_area import explicit_province
    raw = normalize_geo_key(value).replace(normalize_geo_key(name), ' ', 1)
    rest = raw.strip(' ,.;')
    return (not rest or bool(explicit_province(rest)) or raw.lstrip().startswith(',')
            or bool(re.match(r'(?:o|tai|gan|canh|doi dien|cong|sanh|toa|tang|pho|duong|quan|phuong|khu)\b', rest)))


def short_address(context):
    text = str(context.get('user_text') or '').strip()
    action = context.get('last_bot_action') or {}
    pending = context.get('pending_address_phrase')
    if pending and (action.get('metadata') or {}).get('type') == 'address_role':
        reply = text.lower().strip(' ,.!?')
        role = None
        if not re.search(r'\b(?:không|đừng|chưa)\b', reply) and not _has_question(text.lower()):
            if re.fullmatch(r'(?:(?:chỗ|nơi|địa điểm) (?:đó|đấy) là )?(?:điểm đón|đón(?:(?: ở| tại)? (?:đó|đấy|chỗ đó))?)', reply):
                role = 'pickup'
            elif re.fullmatch(r'(?:(?:chỗ|nơi|địa điểm) (?:đó|đấy) là )?(?:điểm đến|(?:đi )?đến(?: (?:đó|đấy|chỗ đó))?)', reply):
                role = 'destination'
        if role:
            update = {'slot_name':role, 'value':pending, 'source_text':text,
                      'metadata':{**_address_metadata(pending, role), 'role_answer':True}}
            return _result(['provide_info'], [update], [role])
    if not text or _has_question(text.lower()):
        return None
    # Whole-turn extraction owns additional requests, counts and times. A known
    # POI somewhere in a mixed utterance must not consume the other information.
    from src.services.utterance import clauses
    if len(clauses(text)) > 1 or VEHICLE_PATTERN.search(text) or TIME_PATTERN.search(text) or re.search(r'\b\d+\s+(?:người|khách)\b', text, re.I):
        return None
    targets = action.get('target_slots') or []
    target = targets[0] if len(targets) == 1 and (targets[0] in {'pickup','destination'} or targets[0].startswith('stopovers:')) else None
    low = text.lower()
    if re.search(r'\b(?:hủy|nhân viên|nói lại|nhắc lại|nói chậm|ghi chú|đón tôi|tôi ở|cho tôi đi|điểm đến|điểm đón)\b', low):
        return None
    # The original utterance remains the source; only recognized edge tokens go.
    from src.services.address_refinement import clean_address_detail
    value = clean_address_detail(text)
    value = re.sub(r'^(?:' + EDGE_NOISE + r'[\s,.;]*)+', '', value, flags=re.I)
    value = re.sub(r'(?:[\s,.;]+' + EDGE_NOISE + r')+[.!]*$', '', value, flags=re.I).strip(' ,;.')
    destination_request = bool(re.match(r'^(?:đi(?:\s+đến)?|đến|tới)\s+', value, re.I))
    if destination_request:
        value = re.sub(r'^(?:đi(?:\s+đến)?|đến|tới)\s+', '', value, flags=re.I).strip(' .!')
        target = 'destination'
    # PR-09E.1 (B8): an explicit pickup command names its role like a destination command does.
    pickup_request = bool(re.match(r'^đón(?:\s+(?:ở|tại))?\s+', value, re.I))
    if pickup_request:
        value = re.sub(r'^đón(?:\s+(?:ở|tại))?\s+', '', value, flags=re.I).strip(' .!')
        target = 'pickup'
    names = [name for name in KNOWN_PLACES if re.search(r'\b' + re.escape(normalize_geo_key(name)) + r'\b', normalize_geo_key(value))]
    if len(names) > 1:
        return _result(['unclear'], [], [])
    if names and not _place_only(value, names[0]):
        return None  # PR-09E.1: "Hồ Gươm đẹp quá" mentions a place; whole-turn extraction decides what it means.
    descriptive = bool(re.match(r'^(?:vincom|aeon|b[ảà]o tàng|bệnh viện|trường|tòa nhà|chung cư)\b', value, re.I))
    if not names and not descriptive:
        return None
    if re.match(r'^(?:không|sai|nhầm|đổi|ở |tại )', value, re.I):
        return None  # Existing focused correction rules own these.
    if not target:
        if names or descriptive:
            return {**_result(['chit_chat'], [], []), 'address_role_needed':value}
        return None
    if action.get('action_type') not in {'ask_slot','clarify_address','confirm_slots','general_reply'}:
        return None
    metadata = _address_metadata(value, target)
    metadata['operation'] = 'replace' if destination_request or pickup_request or action.get('action_type') == 'ask_slot' else 'augment'
    return _result(['provide_info'], [{'slot_name':target,'value':value,'source_text':text,'metadata':metadata}], [target], 'detail')
