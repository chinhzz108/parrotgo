"""Recognise a pickup that names only a kind of place ("gần chợ", "cổng bệnh viện", "cổng số 2").

Such a phrase cannot be looked up or verified, so the dialogue asks which one is meant. Nothing here
sets an address, a POI or a verification flag."""
import re
import unicodedata

_KINDS = (r"chợ|bệnh viện|trường(?:\s+học)?|ngân hàng|siêu thị|công viên|nhà thờ|chùa|ngã tư|ngã ba|"
          r"bến xe|cây xăng|trạm xăng|ủy ban|uỷ ban|bưu điện|nhà văn hóa|khu chung cư|chung cư|tòa nhà")
_VAGUE = re.compile(
    r"(?:(?:tôi|mình|em)\s+(?:đang\s+)?)?(?:ở\s+|tại\s+)?(?:gần|cạnh|trước|sau|đối diện|ngay)?\s*"
    rf"(?P<gate>cổng(?:\s+(?:chính|phụ|sau|số\s*\d+))?)?\s*(?P<kind>{_KINDS})?(?:\s+(?:này|đó|kia|ạ|nhé))*[\s.!,]*",
    re.I)


def generic_landmark(value):
    """Return {"place_kind", "gate"} when the phrase names only a kind of place or a bare gate, else None."""
    text = unicodedata.normalize("NFC", str(value or "")).strip()
    match = _VAGUE.fullmatch(text)
    if not match or not (match.group("kind") or match.group("gate")):
        return None
    return {"place_kind": (match.group("kind") or "").lower() or None, "gate": (match.group("gate") or "").lower() or None}


def generic_landmark_question(info, language="vi"):
    kind, gate = info.get("place_kind"), info.get("gate")
    if language == "en":
        # Place-kind words stay Vietnamese in the slot; ask in plain English without echoing them.
        return "Which one exactly? Could you tell me its name, or a street or building nearby?"
    if kind and gate:
        return f"Dạ mình đang ở {gate} {kind} nào ạ? Mình cho em tên {kind} hoặc tên đường gần đó nhé."
    if kind:
        return f"Dạ mình đang ở gần {kind} nào ạ? Mình cho em tên {kind} hoặc tên đường gần đó nhé."
    return f"Dạ {gate} của địa điểm nào ạ? Mình cho em tên tòa nhà, bệnh viện hoặc trường học đó nhé."
