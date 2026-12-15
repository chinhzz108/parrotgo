"""Booking state presentation for the Web API."""

from typing import Any, Dict

from src.cli.runner import SessionRunner


def extract_booking_state(runner: SessionRunner) -> Dict[str, Any]:
    """Extract and format rich state from LangGraph for frontend visualization."""
    if not runner.session_id:
        return {}

    config = {"configurable": {"thread_id": runner.session_id}}
    state_snap = runner.graph.get_state(config)
    if not state_snap or not state_snap.values:
        return {}

    vals = state_snap.values
    slots = vals.get("booking_slots", {})

    pickup = slots.get("pickup", {})
    dest = slots.get("destination", {})
    pickup_time = slots.get("pickup_time", {})
    vehicle_type = slots.get("vehicle_type", {})
    passengers = slots.get("passengers", {})

    return {
        "booking_status": vals.get("booking_status", "collecting"),
        "ready_to_book": vals.get("ready_to_book", False),
        "booking_revision": vals.get("booking_revision", 0),
        "is_terminal": vals.get("is_terminal", False),
        "booking_reference": vals.get("booking_reference"),
        "nlu_error": vals.get("nlu_error"),
        "primary_intent": vals.get("primary_intent"),
        "current_focus": vals.get("current_focus"),
        "turn_index": vals.get("turn_index", 0),
        "last_bot_action": vals.get("last_bot_action"),
        "slots": {
            "pickup": {
                "raw": pickup.get("raw"),
                "formatted": pickup.get("formatted"),
                "coords": pickup.get("coords"),
                "status": pickup.get("status", "empty"),
                "note": pickup.get("note"),
                "gate_id": pickup.get("gate_id"),
            },
            "destination": {
                "raw": dest.get("raw"),
                "formatted": dest.get("formatted"),
                "coords": dest.get("coords"),
                "status": dest.get("status", "empty"),
                "note": dest.get("note"),
            },
            "pickup_time": {
                "raw": pickup_time.get("raw"),
                "value": pickup_time.get("value"),
                "status": pickup_time.get("status", "empty"),
            },
            "vehicle_type": {
                "value": vehicle_type.get("value"),
                "status": vehicle_type.get("status", "empty"),
            },
            "passengers": {
                "value": passengers.get("value"),
                "status": passengers.get("status", "empty"),
            },
            "distance_km": slots.get("distance_km"),
            "duration_minutes": slots.get("duration_minutes"),
            "general_note": slots.get("general_note"),
        },
    }
