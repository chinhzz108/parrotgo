"""ParrotGo unified state schema and factories.

Single source of truth for graph state, slots, actions, intents and responses.
Refer to architecture.md and langgraph.md.
"""

from typing import Any, Dict, List, Literal, Optional
from typing_extensions import TypedDict

Intent = Literal[
    "provide_info",
    "change_info",
    "confirm",
    "deny",
    "cancel",
    "ask_question",
    "chit_chat",
    "request_operator",
    "repeat_request",
    "unclear",
]

SlotStatus = Literal["empty", "extracted", "confirmed", "needs_clarification"]
Precision = Literal["exact", "anchor", "road", "ward", "poi", "unknown"]
BookingStatus = Literal[
    "collecting",
    "ready_to_book",
    "confirming",
    "booking_pending",
    "booked",
    "cancel_pending",
    "canceled",
    "operator_required",
]
ToolStatus = Literal["SUCCESS", "NOT_FOUND", "AMBIGUOUS", "API_ERROR"]


class Coordinates(TypedDict):
    lat: float
    lng: float


class AddressComponents(TypedDict, total=False):
    detail: Optional[str]
    street: Optional[str]
    ward: Optional[str]
    district: Optional[str]  # Legacy pre-merger district. Post-July 1, 2025: None (2-level: ward & province/city).
    province_city: Optional[str]


class AddressSlot(TypedDict):
    resolution_provenance: List[Dict[str, Any]]
    address_name: Optional[str]
    requested_name: Optional[str]
    input_level: str
    coords_purpose: str
    service_area_allowed: bool
    needs_pickup_detail: bool
    # LOC-01: customer-supplied entrance/tower/gate; never upgrades location precision by itself.
    entrance_detail: Optional[str]
    entrance_verified: bool
    customer_composed: bool
    raw: Optional[str]  # Original speech/detail from user
    formatted: Optional[str]  # Standardized address/name from geocoding
    coords: Optional[Coordinates]
    components: AddressComponents
    note: Optional[str]
    place_id: Optional[str]  # Stable place key, not joined by display name
    gate_id: Optional[str]
    location_precision: Precision
    is_mega_poi: bool
    default_point_used: bool
    gate_resolved: bool
    requires_confirmation: bool  # Suggestion pending user confirmation
    clarification_kind: Optional[str]  # city, ab, narrow, landmark, mega_poi_gate
    candidates: List[Dict[str, Any]]  # Kept across turns; speech max 2 options
    status: SlotStatus


class ValueSlot(TypedDict):
    value: Any
    status: SlotStatus


class PickupTimeSlot(TypedDict):
    value: Optional[str]  # "now" or ISO with offset
    raw: Optional[str]  # Original user appointment string
    anchored_at: Optional[str]  # turn_received_at when time was interpreted
    status: SlotStatus


class StopoverSlot(TypedDict):
    address: AddressSlot
    order: int  # Sequential starting at 1


class BookingSlots(TypedDict):
    pickup: AddressSlot
    destination: AddressSlot
    pickup_time: PickupTimeSlot
    vehicle_type: ValueSlot
    stopovers: List[StopoverSlot]
    passengers: ValueSlot
    general_note: Optional[str]
    distance_km: Optional[float]
    duration_minutes: Optional[float]


class ExtractedSlotUpdate(TypedDict):
    slot_name: str
    value: Any
    source_text: str
    metadata: Dict[str, Any]


class BotAction(TypedDict):
    action_type: Literal[
        "ask_slot",
        "confirm_slots",
        "confirm_booking",
        "clarify_address",
        "answer_question",
        "inform_success",
        "general_reply",
        "confirm_cancel",
        "inform_canceled",
        "human_handoff",
    ]
    target_slots: List[str]  # pickup, destination, stopovers:0, etc.
    metadata: Dict[str, Any]  # confirm_booking holds booking_revision


class QAResponse(TypedDict):
    category: Literal["static_faq", "dynamic_tool", "session_state"]
    success: bool
    answer_text: str
    source: str
    metadata: Dict[str, Any]


class PendingSuggestion(TypedDict):
    kind: Literal["vehicle", "place"]
    options: List[str]
    target_slot: Optional[str]
    place_name: Optional[str]
    formatted_address: Optional[str]
    created_turn: int
    target_value: Any


class ParrotGoGraphState(TypedDict):
    nlu_engine: str
    turn_nlu_engine: str
    input_event: str
    preunderstood: Optional[Dict[str, Any]]
    resume_offer_context: Optional[Dict[str, Any]]
    session_choice: Optional[str]
    turn_pending_edits: List[str]
    turn_question_tasks: List[Dict[str, Any]]
    turn_references: List[Dict[str, Any]]
    nlu_diagnostics: Dict[str, Any]
    addressbridge_mode: str
    addressbridge_version: Optional[str]
    address_progress: Dict[str, Any]
    pending_address_edits: List[str]
    dialogue_failures: Dict[str, int]
    end_after_support_silence: bool
    pending_location_query: Optional[str]
    address_dispute: bool
    input_source: str
    unsupported_vehicle: Optional[str]
    address_role_needed: Optional[str]
    pending_address_phrase: Optional[str]
    outing_state: Optional[Dict[str, Any]]
    outing_event: Optional[Dict[str, Any]]
    session_id: str
    customer_phone: str
    customer_name: str
    # AUTH-01: a guest call has no contact number until the customer says one; booking requires it.
    contact_required: bool
    contact_attempts: int
    # LOC-01: reply language ('vi' | 'en'), changed by explicit request or clearly English speech.
    response_language: str
    language_switched: bool
    no_house_number: bool        # LOC-01: customer says they do not know the house number/exact address
    session_city: Optional[str]  # Legacy persistence column; always None for northern service.
    timezone: str  # MVP: Asia/Ho_Chi_Minh
    turn_received_at: str  # ISO with offset, recorded once per turn by adapter
    crm_profile: Optional[Dict[str, Any]]
    messages: List[Dict[str, str]]
    user_current_input: str
    intents: List[Intent]
    primary_intent: Optional[Intent]
    turn_extracted_slots: List[ExtractedSlotUpdate]
    turn_addressed_slots: List[str]  # Which slots this turn actually answered
    turn_address_confirmation: Optional[Dict[str, Any]]  # Bound address question, separate from updated slots
    clarification_response: Optional[Literal["detail", "unknown", "reject_candidates", "continue"]]
    awaiting_support_choice: bool
    support_resume_action: Optional[BotAction]
    map_service_result: Optional[Dict[str, Any]]
    qa_response: Optional[QAResponse]
    turn_questions: List[str]
    conversation_control: Optional[Dict[str, Any]]
    presented_question: Optional[Dict[str, Any]]
    deferred_suggestion: Optional[PendingSuggestion]
    response_plan: List[Dict[str, Any]]
    speech_rate: float
    resume_after_answer: bool
    pending_suggestion: Optional[PendingSuggestion]
    suggestion_resume_action: Optional[BotAction]
    suggestion_reply_polarity: Optional[str]
    # PR-09D: booking updates heard while a cancellation question is pending; replayed on resume, else discarded.
    cancel_held_updates: List[ExtractedSlotUpdate]
    cancel_resume_question: bool
    cancel_ambiguity_count: int
    cancel_hold_overflow: bool
    turn_suggestion_resolution: Optional[str]
    nlu_error: Optional[Dict[str, str]]
    nlu_retry_count: int
    nlu_resume_action: Optional[BotAction]
    map_retry_count: int
    persistence_error: Optional[str]
    tool_status: Optional[ToolStatus]
    booking_slots: BookingSlots
    current_focus: Optional[str]
    last_bot_action: Optional[BotAction]
    turn_previous_action: Optional[BotAction]
    fallback_count: int  # Consecutive unclear turns without valid entity
    slot_retry_counts: Dict[str, int]  # Only integer counts; no coordination flags
    pending_modify_target: bool
    handoff_reason: Optional[str]
    booking_revision: int
    ready_to_book: bool  # Computed by Reducer, read-only in Policy
    booking_status: BookingStatus
    booking_id: Optional[str]  # Assigned by DAL after commit
    booking_reference: Optional[str]  # Customer-safe stable reference
    final_response_text: str
    is_terminal: bool
    turn_index: int


BotState = ParrotGoGraphState


# Factory helpers
def empty_address_slot() -> AddressSlot:
    return {
        "address_name": None,
        "resolution_provenance": [],
        "requested_name": None,
        "input_level": "place",
        "coords_purpose": "service_area_reference",
        "service_area_allowed": False,
        "needs_pickup_detail": False,
        "entrance_detail": None,
        "entrance_verified": False,
        "customer_composed": False,
        "raw": None,
        "formatted": None,
        "coords": None,
        "components": {},
        "note": None,
        "place_id": None,
        "gate_id": None,
        "location_precision": "unknown",
        "is_mega_poi": False,
        "default_point_used": False,
        "gate_resolved": False,
        "requires_confirmation": False,
        "clarification_kind": None,
        "candidates": [],
        "status": "empty",
    }


def empty_value_slot() -> ValueSlot:
    return {
        "value": None,
        "status": "empty",
    }


def empty_pickup_time_slot() -> PickupTimeSlot:
    return {
        "value": None,
        "raw": None,
        "anchored_at": None,
        "status": "empty",
    }


def get_initial_booking_slots() -> BookingSlots:
    return {
        "pickup": empty_address_slot(),
        "destination": empty_address_slot(),
        "pickup_time": empty_pickup_time_slot(),
        "vehicle_type": empty_value_slot(),
        "stopovers": [],
        "passengers": empty_value_slot(),
        "general_note": None,
        "distance_km": None,
        "duration_minutes": None,
    }


def create_initial_state(
    session_id: str,
    customer_phone: str,
    customer_name: str,
    turn_received_at: str,
    session_city: Optional[str] = None,
    timezone: str = "Asia/Ho_Chi_Minh",
    crm_profile: Optional[Dict[str, Any]] = None,
) -> ParrotGoGraphState:
    from src.services.addressbridge_runtime import session_configuration
    bridge = session_configuration()
    from src.config import settings
    return {
        **bridge,
        'nlu_engine': settings.NLU_ENGINE,
        'turn_nlu_engine': settings.NLU_ENGINE,
        'input_event': 'user',
        'preunderstood': None,
        'resume_offer_context': None,
        'session_choice': None,
        'turn_pending_edits': [],
        'turn_question_tasks': [],
        'turn_references': [],
        'nlu_diagnostics': {},
        'address_progress': {},
        'pending_address_edits': [],
        "session_id": session_id,
        "customer_phone": customer_phone,
        "customer_name": customer_name,
        "contact_required": False,
        "contact_attempts": 0,
        "response_language": "vi",
        "language_switched": False,
        "no_house_number": False,
        "session_city": None,
        "timezone": timezone,
        "turn_received_at": turn_received_at,
        "crm_profile": crm_profile,
        "messages": [],
        "user_current_input": "",
        "input_source": "text",
        "dialogue_failures": {},
        "end_after_support_silence": False,
        "pending_location_query": None,
        "address_dispute": False,
        "unsupported_vehicle": None,
        "address_role_needed": None,
        "pending_address_phrase": None,
        "outing_state": None,
        "outing_event": None,
        "intents": [],
        "primary_intent": None,
        "turn_extracted_slots": [],
        "turn_addressed_slots": [],
        "turn_address_confirmation": None,
        "clarification_response": None,
        "awaiting_support_choice": False,
        "support_resume_action": None,
        "map_service_result": None,
        "qa_response": None,
        "turn_questions": [],
        "conversation_control": None,
        "presented_question": None,
        "deferred_suggestion": None,
        "response_plan": [],
        "speech_rate": 1.0,
        "resume_after_answer": False,
        "pending_suggestion": None,
        "suggestion_resume_action": None,
        "suggestion_reply_polarity": None,
        "cancel_held_updates": [],
        "cancel_resume_question": False,
        "cancel_ambiguity_count": 0,
        "cancel_hold_overflow": False,
        "turn_suggestion_resolution": None,
        "nlu_error": None,
        "nlu_resume_action": None,
        "nlu_retry_count": 0,
        "map_retry_count": 0,
        "persistence_error": None,
        "tool_status": None,
        "booking_slots": get_initial_booking_slots(),
        "current_focus": None,
        "last_bot_action": None,
        "turn_previous_action": None,
        "fallback_count": 0,
        "slot_retry_counts": {},
        "pending_modify_target": False,
        "handoff_reason": None,
        "booking_revision": 0,
        "ready_to_book": False,
        "booking_status": "collecting",
        "booking_id": None,
        "booking_reference": None,
        "final_response_text": "",
        "is_terminal": False,
        "turn_index": 0,
    }
