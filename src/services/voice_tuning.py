"""Keep short approvals responsive while allowing pauses in spoken addresses."""

from src.config import settings


def endpoint_delay(action):
    action = action or {}
    kind = action.get("action_type")
    subtype = (action.get("metadata") or {}).get("type")
    if kind in {"confirm_booking", "confirm_cancel"}:
        return settings.VOICE_SHORT_ENDPOINT_SECONDS
    if kind == "ask_slot" and (action.get("target_slots") or []) in [["vehicle_type"], ["passengers"]]:
        return settings.VOICE_SHORT_ENDPOINT_SECONDS
    # A customer may say "không, ở phường ..." during address confirmation.
    # Leave enough pause allowance for the correction in that same turn.
    if kind in {"confirm_slots", "clarify_address"} or subtype == "support_choice":
        return settings.VOICE_ADDRESS_ENDPOINT_SECONDS
    return settings.VOICE_ADDRESS_ENDPOINT_SECONDS
