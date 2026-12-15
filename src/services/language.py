"""LOC-01: Vietnamese/English text-level dialogue.

Deterministic and bounded:
- detect_language(): explicit requests, or an utterance that is clearly English (no Vietnamese diacritics and enough
  English function/booking words). Short replies ("yes", "ok") keep the current language.
- normalize_english(): maps a fixed set of English booking phrases onto the rule parser's Vietnamese phrasing and a
  small curated landmark alias table. Used only where the rule parser (mock/fast path) reads the text; it is not a
  translation engine and never rewrites place names it does not know.
- render_en(): English wording for the same bot action the policy chose. Place names are inserted verbatim.

Text level only: speech recognition/synthesis stays vi-VN until Azure language configuration is approved.
"""

import re
import unicodedata

VI_MARKS = re.compile(r"[ăâđêôơưàáạảãằắặẳẵầấậẩẫèéẹẻẽềếệểễìíịỉĩòóọỏõồốộổỗờớợởỡùúụủũừứựửữỳýỵỷỹ]", re.I)
EN_WORDS = {"i", "im", "i'm", "want", "would", "like", "go", "to", "pick", "me", "up", "at", "please", "the", "can",
            "could", "you", "need", "a", "car", "from", "how", "much", "is", "talk", "human", "speak", "near",
            "hotel", "airport", "street", "station", "entrance", "main", "my", "we", "take", "terminal", "seat", "now",
            "an", "of", "in", "and", "fare", "price", "cost", "know", "don't", "dont", "exact", "address", "lake",
            "where", "what", "this", "that", "it", "be", "are", "there", "here", "drop", "off", "book", "ride", "taxi"}
SHORT_REPLIES = {"yes", "yeah", "yep", "ok", "okay", "no", "nope", "correct", "right", "sure", "thanks", "thank you"}

TO_EN = re.compile(r"\b(?:(?:can|could)\s+(?:we|i|you)\s+(?:speak|talk)\s+(?:in\s+)?english|(?:speak|in)\s+english|"
                   r"english\s+please)\b|tiếng\s+anh", re.I)
TO_VI = re.compile(r"\b(?:(?:can|could)\s+(?:we|i|you)\s+(?:speak|talk)\s+(?:in\s+)?vietnamese|(?:speak|in)\s+vietnamese|"
                   r"vietnamese\s+please)\b|tiếng\s+việt", re.I)
SWITCH_ONLY = re.compile(r"^(?:(?:can|could)\s+(?:we|i|you)\s+(?:speak|talk)\s+(?:in\s+)?(?:english|vietnamese)|"
                         r"(?:please\s+)?(?:speak|in)\s+(?:english|vietnamese)(?:\s+please)?|(?:english|vietnamese)\s+please|"
                         r"(?:cho\s+(?:tôi|mình|em|bác)\s+)?(?:nói|dùng)\s+tiếng\s+(?:anh|việt)(?:\s+(?:được\s+không|nhé|ạ|đi))*|"
                         r"(?:bạn|em)\s+(?:có\s+)?nói\s+(?:được\s+)?tiếng\s+(?:anh|việt)(?:\s+(?:không|được\s+không))?)[\s.!?]*$", re.I)


def _tokens(text):
    return re.findall(r"[a-z']+", unicodedata.normalize("NFC", text.lower()))


def detect_language(text, current="vi"):
    """Return the language to answer in after this utterance, plus whether it was an explicit switch request."""
    text = str(text or "").strip()
    if TO_EN.search(text):
        return "en", True
    if TO_VI.search(text):
        return "vi", True
    if VI_MARKS.search(text):
        return "vi", False
    tokens = _tokens(text)
    if not tokens or " ".join(tokens) in SHORT_REPLIES:
        return current, False
    hits = sum(t in EN_WORDS for t in tokens)
    if hits >= 2 and hits / len(tokens) >= 0.3:
        return "en", False
    return current, False


def is_switch_only(text):
    return bool(SWITCH_ONLY.fullmatch(str(text or "").strip()))


# ---------------------------------------------------------------- deterministic English understanding (rule parser)

LANDMARKS = [  # curated aliases: English names of places the map knows by their Vietnamese name
    (r"hoan kiem lake|sword lake", "Hồ Gươm"),
    (r"hanoi (?:railway|train) station", "Ga Hà Nội"),
    (r"noi bai (?:international )?airport", "Sân bay Nội Bài"),
    (r"hanoi museum", "Bảo tàng Hà Nội"),
]
PHRASES = [
    (r"\b(?:i(?:'m| am)?\s+)?(?:want|would like|need)\s+to\s+(?:talk|speak)\s+(?:to|with)\s+(?:a\s+)?(?:human|person|staff(?: member)?|operator|agent)\b|"
     r"\b(?:talk|speak)\s+(?:to|with)\s+(?:a\s+)?(?:human|person|staff(?: member)?|operator)\b", "cho tôi gặp tổng đài viên"),
    (r"\bhow much(?: is| does)?(?: the| it| this)?(?: fare| trip| ride| cost)?(?: cost)?\??", "giá bao nhiêu?"),
    (r"\b(?:i don'?t|i do not)\s+know\s+(?:the\s+)?(?:exact\s+)?(?:address|house number|building number)\b", "tôi không nhớ số nhà"),
    (r"\b(?:main\s+)?entrance\b", "lối vào chính"),
    (r"\b(?:yes|yeah|yep|correct|right|that'?s right|sure|ok(?:ay)?)\b[.!]*$", "đúng rồi"),
    (r"^\s*(?:no|nope)\b[.!]*$", "không"),
    (r"\b(?:a\s+)?([47])[\s-]*seat(?:er)?\s+car\b", r"xe \1 chỗ"),
    (r"\bfrom\s+(.+?)\s+to\s+(.+)$", r"đón tại \1, đi \2"),
    (r"\b(?:please\s+)?(?:can you\s+|could you\s+)?pick\s+me\s+up\s+(?:at|from|in)\s+", "đón tôi ở "),
    (r"\b(?:i(?:'m| am)?\s+)?(?:want|would like|need)\s+to\s+go\s+to\s+|\btake\s+me\s+to\s+|\bgo\s+to\s+", "đi đến "),
    (r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\s+street\b", r"đường \1"),
    (r"\bhanoi\b", "Hà Nội"),
    (r"\bnow\b", "đi ngay"),
    (r"\bi\s+need\b|\bi\s+want\b|\bplease\b", ""),
]


def normalize_english(text):
    value = str(text or "").strip()
    for pattern, replacement in LANDMARKS:
        value = re.sub(r"\b(?:the\s+)?(?:" + pattern + r")\b", replacement, value, flags=re.I)
    for pattern, replacement in PHRASES:
        value = re.sub(pattern, replacement, value, flags=re.I)
    value = re.sub(r"\b(?:the|of)\b", " ", value, flags=re.I)
    return re.sub(r"\s+", " ", value).strip(" ,") or str(text)


# ---------------------------------------------------------------- English wording for policy actions

VEHICLES = {"oto_4_cho": "4-seat car", "oto_7_cho": "7-seat car", "xe_may": "motorbike"}
ROLE = {"pickup": ("pick you up at", "pickup"), "destination": ("take you to", "destination")}


def confirmed_address_transition(slot, target):
    """English acknowledgement used when one verified address precedes the next question."""
    place = _place(slot)
    role = "pickup" if target == "pickup" else "destination"
    return f"I've confirmed your {role} at {place}."


def _place(slot):
    slot = slot or {}
    text = slot.get("formatted") or slot.get("address_name") or slot.get("raw") or "that place"
    detail = slot.get("entrance_detail")
    return f"{text}, {detail}" if detail and detail not in text else text


def _street(raw):
    match = re.search(r"(?:đường|phố)\s+(.+)$|^(.+?)\s+street\b", str(raw or ""), re.I)
    return (match[1] or match[2]).strip(" .") if match else None


def _known_city(slots):
    for name in ("pickup", "destination"):
        city = ((slots.get(name) or {}).get("components") or {}).get("province_city")
        if city:
            return city
    return pilot_city()


def render_en(action, slots, *, qa=None):
    kind = action.get("action_type")
    meta = action.get("metadata") or {}
    sub = meta.get("type")
    targets = action.get("target_slots") or []
    target = targets[0] if targets else "pickup"
    slot = (slots or {}).get(target) or {}
    verb, noun = ROLE.get(target, ("stop at", "stop"))
    if kind == "answer_question":
        return ""
    if kind == "human_handoff":
        return ("This needs a staff member. I'm sending a transfer request now; "
                "please watch the screen for the connection status.")
    if kind == "inform_canceled":
        return "Your ride request has been cancelled."
    if kind == "confirm_cancel":
        if sub == "resume_or_cancel":
            return "Would you like to continue booking or cancel the request? I'll keep what you just told me if you continue."
        if sub == "cancel_support_choice":
            return "Would you like to continue, cancel, or talk to a staff member?"
        return "Do you want to cancel this ride request?"
    if kind == "general_reply":
        return {
            "ask_contact": "Could I have a phone number so the driver can contact you?",
            "support_choice": "Would you like me to connect you to a staff member, or continue and give more details?",
            "greeting": "Hello! Where should we pick you up?",
            "capacity_conflict": "That vehicle doesn't fit that many passengers. Would you like a larger car?",
            "nearby_landmark": "No problem. Could you tell me a place nearby that is easy to see, like a shop, a bank or a building?",
        }.get(sub, "I'm having trouble processing that right now. Your trip details are kept; please try again in a moment."
              if sub in {"nlu_retry", "nlu_unavailable", "nlu_rate_limited", "map_retry"} else "Sorry, could you say that again?")
    if kind == "ask_slot":
        if sub == "nearby_landmark":
            return "No problem. Could you tell me a place nearby that is easy to see, like a shop, a bank or a building?"
        if target == "pickup":
            return "Where should we pick you up?"
        if target == "destination":
            pickup = (slots or {}).get("pickup") or {}
            done = f"Got it, pickup at {_place(pickup)}. " if pickup.get("status") == "confirmed" else ""
            return done + "Where would you like to go?"
        if target == "vehicle_type":
            return "Would you like a 4-seat or a 7-seat car?"
        if target == "pickup_time":
            return "When should we pick you up? Now, or at a specific time?"
        if target == "passengers":
            return "How many passengers are there?"
        return "Where is the next stop?"
    if kind == "confirm_slots":
        return f"Just to confirm, we'll {verb} {_place(slot)}. Is that right?"
    if kind == "clarify_address":
        street = _street(slot.get("raw"))
        if sub in {"city", "narrow", "not_found", "need_place", "need_ward"} and street and _known_city(slots):
            return f"Of course. Do you have a building number or a landmark on {street}?"
        if sub == "city":
            return "Which city or province is that in?"
        if sub in {"narrow", "need_place", "need_ward"}:
            return "Could you give me a house number or a nearby landmark?"
        if sub == "not_found":
            return "I couldn't find that place. Could you tell me the place name and the area or district?"
        if sub in {"ab", "distinguish"}:
            names = [c.get("name") or c.get("formatted") for c in slot.get("candidates") or [] if isinstance(c, dict)]
            if len(names) == 2:
                return f"Do you mean {names[0]} or {names[1]}?"
            return "Which city or province is that in?"
        if sub in {"confirm_place", "confirm_area", "confirm_composed"}:
            return f"Is the {noun} {_place(slot)}?"
        if sub in {"pickup_detail", "mega_poi_gate"}:
            if slot.get("is_mega_poi"):
                return f"At {_place(slot)}, which building, gate or lobby are you at?"
            return "Could you give me a house number, gate or landmark so the driver can find you?"
        if sub == "unverified_detail":
            return ("I found a place on the map, but I couldn't verify the exact spot you mentioned. Could you give me a "
                    "nearby landmark, or would you like me to connect you to a staff member?")
        if sub == "out_of_area":
            return "Sorry, we don't serve that area yet."
        if sub == "nearby_landmark":
            return "No problem. Could you tell me a place nearby that is easy to see, like a shop, a bank or a building?"
        if sub == "generic_landmark":
            from src.services.vague_location import generic_landmark_question
            return generic_landmark_question({}, "en")
        if sub == "support_choice":
            return "Would you like me to connect you to a staff member, or continue and give more details?"
        return "Could you give me a house number or a nearby landmark?"
    if kind == "confirm_booking":
        vehicle = VEHICLES.get(((slots or {}).get("vehicle_type") or {}).get("value"), "car")
        time_value = ((slots or {}).get("pickup_time") or {}).get("value")
        when = "now" if time_value in (None, "now") else f"at {time_value}"
        contact = f" Contact number {meta['contact_phone']}." if meta.get("contact_phone") else ""
        return (f"Let me confirm: a {vehicle} from {_place((slots or {}).get('pickup'))} to "
                f"{_place((slots or {}).get('destination'))}, {when}.{contact} Is everything correct?")
    return "Sorry, could you say that again?"


def qa_en(qa):
    """English for the QA tool's answer. Facts are never invented: unknown or unavailable stays unavailable."""
    category = (qa or {}).get("category")
    text = (qa or {}).get("answer_text") or ""
    if not text:
        return ""
    if re.search(r"giá|cước", text, re.I):
        return "I don't have a fare quote for this trip yet. The final fare will be confirmed by our operator."
    if category == "greeting" or re.search(r"chào", text, re.I):
        return "Hello!"
    return "I don't have confirmed information about that yet."


def outcome_en(reference, scheduled):
    when = " for your scheduled time" if scheduled else ""
    return (f"Your ride request{when} has been saved. Your reference is {reference}. "
            "This is a booking request; an operator will confirm availability and a driver has not been assigned yet.")


SWITCH_ACK = {"en": "Of course.", "vi": "Dạ được ạ."}


def trip_context(action, slots, language):
    """After a language switch, restate what is already known for the pending question's address (verbatim names)."""
    target = ((action or {}).get("target_slots") or [None])[0]
    slot = (slots or {}).get(target) if target in {"pickup", "destination"} else None
    if not slot or slot.get("status") == "empty":
        return ""
    place = _place(slot)
    if language == "en":
        return f"You'd like to go to {place}." if target == "destination" else f"Your pickup is {place}."
    return f"Mình đang muốn đến {place}." if target == "destination" else f"Điểm đón của mình là {place}."


def pilot_city():
    """The single configured pilot province, if the deployment serves exactly one (a known city, not a guess)."""
    from src.config import settings
    provinces = [p.strip() for p in str(settings.SERVICE_AREA_PROVINCES or "").split(",") if p.strip()]
    return provinces[0] if settings.SERVICE_AREA_MODE == "pilot" and len(provinces) == 1 else None
REPEAT_HELP_EN = " If you need help, say \"talk to a staff member\" and I'll transfer you."
