from __future__ import annotations
import re, unicodedata
PREFIXES = {"tp": "thành phố", "t.p": "thành phố", "q": "quận", "p": "phường", "h": "huyện", "tx": "thị xã"}
SPOKEN = {"mot":"1","một":"1","hai":"2","ba":"3","bon":"4","bốn":"4","nam":"5","năm":"5","sau":"6","sáu":"6","bay":"7","bảy":"7","tam":"8","tám":"8","chin":"9","chín":"9"}
def normalize_address(value: str) -> str:
    """Normalize a matching copy; the caller must retain the original input."""
    if not isinstance(value, str) or not value.strip(): raise ValueError("address must be a non-empty string")
    text = unicodedata.normalize("NFC", value).strip()
    text = re.sub(r"\s+", " ", text); text = re.sub(r"\s*,\s*", ", ", text)
    def repl(m): return PREFIXES[m.group(1).lower().rstrip('.')] + " "
    # Restrict short forms to abbreviation-shaped tokens; otherwise the `p` in
    # "phường" and the `q` in "quận" would be expanded a second time.
    text = re.sub(r"(?<!\w)(tp\.?|q\.?|p\.?|h\.?|tx)\s*(?=\d)", repl, text, flags=re.I)
    text = re.sub(r"(?<!\w)tp\.?\s*(?=hcm\b|hồ\s+chí\s+minh\b)", "thành phố ", text, flags=re.I)
    text = re.sub(r"(?<!\w)hcm\b", "Hồ Chí Minh", text, flags=re.I)
    return text
def matching_key(value: str) -> str:
    text = unicodedata.normalize("NFD", normalize_address(value).casefold())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn").replace('đ', 'd')
    return " ".join(SPOKEN.get(t, t) for t in re.findall(r"[\w]+", text, re.UNICODE))
