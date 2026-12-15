"""AUTH-01: deterministic contact-number capture for guest calls.

A phone number is business contact data, not authentication. It is read only
from the answer to the bot's explicit contact question.
"""

import re
import unicodedata

DIGIT_WORDS = {
    "khong": "0", "linh": "0", "mot": "1", "mốt": "1", "hai": "2",
    "ba": "3", "bon": "4", "tu": "4", "nam": "5", "lam": "5",
    "sau": "6", "bay": "7", "tam": "8", "chin": "9",
}
FILLER = {"so", "dien", "thoai", "cua", "toi", "minh", "em", "la", "nhe", "a", "da", "vang", "day", "lien", "he"}


def _fold(text):
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def parse_contact_phone(text):
    """Return a normalized Vietnamese phone number, or None."""
    if not isinstance(text, str) or len(text) > 200:
        return None
    value = _fold(text).replace("+84", " 0")
    digits = []
    for token in re.findall(r"[0-9]+|[a-z]+", value):
        if token.isdigit():
            digits.append(token)
        elif token in DIGIT_WORDS:
            digits.append(DIGIT_WORDS[token])
        elif token not in FILLER:
            return None
    number = "".join(digits)
    if number.startswith("84") and len(number) == 11:
        number = "0" + number[2:]
    return number if re.fullmatch(r"0[0-9]{9}", number) else None


def spoken_phone(number):
    return f"{number[:4]} {number[4:7]} {number[7:]}" if number and len(number) == 10 else number or ""


def contact_missing(state):
    return bool(state.get("contact_required")) and not parse_contact_phone(state.get("customer_phone") or "")
