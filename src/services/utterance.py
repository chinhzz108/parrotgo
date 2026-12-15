"""Conservative boundaries for whole-turn NLU and ordered question handling.

Commas inside addresses and conjunctions inside names are preserved. Only a
recognizable independent request/question starts a new clause.
"""

import re

START = (
    r"(?:đón\s+(?:(?:tôi|mình|em|anh|chị|bác|cháu|con|ông|bà|cô|chú)\s+)?(?:ở|tại)|đến\s+|đi đến\s+|"
    r"(?:chọn|lấy|đổi(?:\s+sang)?)\s+(?:xe|ô tô|điểm đón|điểm đến)|"
    r"cho\s+(?:tôi|mình|em)\s+(?:xe\s+|ô tô\s+)?(?:4|7|bốn|bảy)\s+chỗ|"
    r"(?:tôi|mình|chúng tôi)\s+(?:đi|có)\s+\d+\s+(?:người|khách)|"
    r"(?:đi\s+)?\d+\s+(?:người|khách)|ghi nhận\s+|"
    r"đi ngay\b|đón ngay\b|ghi chú\b|lưu ý\b|dặn tài xế\b|"
    r"(?:xe\s+)?(?:4|7|bốn|bảy)\s+chỗ|xe nào\b|loại xe nào\b|"
    r"giá\b|cước\b|(?:chuyến đi|đi)\s+(?:mất|bao lâu|bao xa)|"
    r"phạm vi\b|(?:tổng đài\s+)?(?:hỗ trợ|phục vụ)\b|"
    r"(?:điểm đón|điểm đến|giờ đón|thời gian đón)\b|"
    r"(?:có\s+)?(?:được\s+)?hút thuốc\b|thời tiết\b|"
    r"(?:nói lại|nhắc lại|đọc lại|không nghe rõ|nói chậm|nói bình thường)\b)"
)
BOUNDARY = re.compile(
    r"(?:[,;]\s*|[?]\s+|\s+(?:và|còn|nhưng|rồi|à thôi)\s+)(?=" + START + r")|"
    # A negation ("không cần", "đừng") stays with the change it negates (PR-09B), and a command verb or its
    # subject ("Đổi giờ đón…", "Cho tôi đi ngay…", "Tôi chọn xe…") stays with its object (PR-09G, B7).
    r"(?<!không)(?<!cần)(?<!đừng)(?<!muốn)(?<!đổi)(?<!sửa)(?<!thay)(?<!tôi)(?<!mình)(?<!em)\s+(?=(?:chọn xe|đổi sang xe|đón tôi tại|đón tôi ở|đi ngay|ghi chú|"
    r"giờ đón)\b)|(?<!đi)\s+(?=đến\s+)|(?<=người)\s+(?=xe nào\b)", re.I
)
QUESTION = re.compile(
    r"\?|\b(?:bao nhiêu|bao lâu|bao xa|mấy người|mấy khách|mấy giờ|ở đâu|"
    r"xe nào|loại xe nào|sức chứa|chở được|được không|có .+ không|"
    r"giá|cước|khoảng cách|thời tiết|thông tin chuyến|phạm vi|hỗ trợ|phục vụ)\b", re.I
)
REQUEST = re.compile(
    r"\b(?:đón\s+(?:(?:tôi|mình|em)\s+)?(?:ở|tại)|"
    r"(?:tôi|mình|em)\s+(?:đang\s+)?ở|cho\s+(?:tôi|mình|em)\s+đi|"
    r"(?:chọn|lấy|đặt|đổi(?:\s+sang)?|muốn(?:\s+đi)?|cho\s+(?:tôi|mình|em))\s+(?:loại\s+)?(?:xe\s+|ô tô\s+)?(?:4|7|bốn|bảy)\s+chỗ|"
    r"đổi\s+(?:điểm đón|điểm đến)\s+(?:sang|thành)|"
    r"(?:điểm đón|điểm đến)\s*(?:là|:)|ghi nhận|ghi chú|lưu ý|dặn tài xế|từ\s+.+\s+(?:đến|sang))\b", re.I
)
CONTROL = re.compile(
    r"\b(?:nói chậm(?:\s+(?:hơn|lại))?(?:\s+một chút)?|speak (?:more )?slow(?:ly|er)|slow down|"
    r"say (?:that|it) again|repeat (?:that|please)|nói bình thường|nói lại|nhắc lại|đọc lại|"
    r"không nghe rõ|nghe không rõ|ý em là gì|ý bạn là gì)\b"
    r"(?:\s+(?:giúp|cho)\s+(?:tôi|em|mình))?(?:\s+(?:ạ|nhé))?", re.I
)
APPROVAL = re.compile(r"(?:(?:dạ|ừ|vâng)[,\s]+)?(?:vâng|ừ|đồng ý|ok|oke|đúng(?: rồi)?|được|không|không đúng|không phải)(?:\s+(?:ạ|em|nhé))*[.!]*", re.I)
RESUME_MESSAGE = "[Tiếp tục câu hỏi đang chờ]"
NEGATIVE_VEHICLE = re.compile(r'(?:dạ\s+)?(?:không|đừng)(?:\s+(?:cần|muốn|chọn|lấy|đặt|đi|đổi(?:\s+sang)?))*\s+(?:xe\s+|ô tô\s+)?(?:4|7|bốn|bảy)\s+chỗ(?:\s+(?:ạ|nhé))*[.!]*', re.I)


def is_greeting(text):
    return bool(re.fullmatch(
        r'(?:dạ\s+)?(?:a\s*l[oô]|(?:xin\s+)?chào(?:\s+(?:em|bạn|anh|chị))?|em ơi|hello|hi)'
        r'(?:\s+(?:ạ|ơi|nhé|nha))*[.!?]*', text.strip(), re.I))


def clauses(text, join_routes=False):
    if re.search(r'\b(?:nếu|giả sử|thì)\b', text, re.I) and not booking_request(text):
        return [text.strip()]
    parts = [part.strip(' ,;') for part in BOUNDARY.split(text.strip()) if part.strip(' ,;')]
    joined = []
    for part in parts:
        # Rule parser only (live NLU clause counts are unchanged): "từ X đến Y" is one route: keep the destination with the open "từ X" clause it completes.
        if (join_routes and joined and re.match(r'(?:đến|tới|sang)\s+', part, re.I)
                and re.search(r'\btừ\s+(?!.*\b(?:đến|tới|sang)\b).+', joined[-1], re.I)):
            joined[-1] = f'{joined[-1]} {part}'
        else:
            joined.append(part)
    parts = joined
    result = []
    for part in parts:
        if booking_request(part):
            result.extend(re.split(r'\s+(?=giá bao nhiêu\b)', part, flags=re.I))
        else:
            result.append(part)
    return result


def booking_request(text):
    return bool(REQUEST.search(text) and not re.match(r"^(?:nếu|giả sử)\b", text.strip(), re.I))


def polite_request(text):
    return booking_request(text) and bool(re.search(r"được không\s*[?!.]*$", text, re.I))


def request_text(text):
    return re.sub(r"\s+được không\s*[?!.]*$", "", text, flags=re.I) if polite_request(text) else text


def question_clauses(text):
    result = []
    for part in clauses(text):
        if QUESTION.search(part) and not polite_request(part):
            if part.casefold() not in [q.casefold() for q in result]:
                result.append(part)
    return result


def conversation_control(text):
    matches = list(CONTROL.finditer(text))
    if not matches or re.search(r"thông tin chuyến", text, re.I):
        return None
    value = matches[-1].group().lower()
    command = "slow" if "chậm" in value or "slow" in value else "normal" if "bình thường" in value else "explain" if "là gì" in value else "repeat"
    target = next((role for role, label in [('pickup','điểm đón'),('destination','điểm đến'),('pickup_time','giờ đón'),('vehicle_type','loại xe')] if label in text.lower()), None)
    if not target:
        target = next((scope for scope, pattern in [('fare',r'giá|cước'),('capacity',r'sức chứa|số chỗ|chở'),('route',r'quãng đường|thời gian đi'),('policy',r'quy định|chính sách')] if re.search(pattern, text, re.I)), None)
    remaining = CONTROL.sub('', text).strip(' ,;.!?')
    if re.fullmatch(r'(?:(?:dạ|em|bạn|anh|chị|tôi|ơi|ạ|nhé|đi|với|hơn|lại|một chút|cháu|bác|con|cô|chú|ông|bà|please|can|could|you|would)\s*)*', remaining, re.I):
        remaining = ''
    # A named repeat target is a control, but a bundled explicit update survives.
    if target and not booking_request(remaining) and not re.search(r'\?|bao nhiêu|mấy|ở đâu|bao lâu|bao xa|không\b', remaining, re.I):
        remaining = ''
    return {'command':command, 'target':target, 'remaining':remaining}
