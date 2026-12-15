"""Recognize unsupported booking requests without mistaking stations or cargo."""

import re

UNSUPPORTED = r"(?:xe máy|xe ôm|hai bánh|máy bay|tàu hỏa|tàu hoả|tàu điện|xe buýt|xe khách|xe đạp|trực thăng)"
PATTERN = re.compile(UNSUPPORTED, re.I)


def unsupported_request(text, action=None):
    """Return the requested label and a same-length sanitized NLU utterance."""
    selected = None
    spans = []
    for match in PATTERN.finditer(text):
        prefix = text[max(0, match.start() - 55):match.start()]
        clause = re.split(r"[,;.!?]|\b(?:nhưng|mà|rồi)\b", prefix, flags=re.I)[-1]
        if re.search(r"\b(?:ga|bến|sân bay|mang|chở|gửi|dắt|vận chuyển|ghi chú)\b", clause, re.I):
            continue
        if re.search(r"\b(?:không|đừng)\b", clause, re.I):
            continue
        request = re.search(r"\b(?:đặt|chọn|lấy|đổi sang|muốn đi|đi bằng|đi|cho tôi|cho mình)\s*(?:bằng\s+)?$", clause, re.I)
        bare = not text[:match.start()].strip() and not text[match.end():].strip(' .!?ạ')
        focused = (action or {}).get('target_slots') == ['vehicle_type'] and not clause.strip()
        if request or bare or focused:
            selected = match.group(0)
            spans.append((max(0, match.start() - len(clause) + request.start()) if request else match.start(), match.end()))
    cleaned = list(text)
    for start, end in spans:
        cleaned[start:end] = ' ' * (end - start)
    cleaned = ''.join(cleaned).strip(' ,;.')
    if re.fullmatch(r'(?:(?:tôi|mình|em|anh|chị)\s*)?(?:muốn\s*)?', cleaned, re.I):
        cleaned = ''
    return selected, cleaned


def enforce_result(result, text, action=None):
    label, _ = unsupported_request(text, action)
    updates = []
    for update in result.get('extracted_slots', []):
        if update['slot_name'] == 'vehicle_type':
            if update['value'] not in {'oto_4_cho', 'oto_7_cho'}:
                label = label or str(update['value'])
                continue
            if label:
                # Only a supported car actually spoken can override a refusal.
                from src.services.vehicle_advice import asked_vehicles
                if update['value'] not in asked_vehicles(text):
                    continue
                if not re.search(r'\b(?:không|đừng)\s+(?:đi\s+)?(?:xe\s+)?(?:4|bốn|7|bảy)\s+chỗ', text, re.I):
                    label = None
        updates.append(update)
    return {**result, 'extracted_slots': updates, 'unsupported_vehicle': label}
