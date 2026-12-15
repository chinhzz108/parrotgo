"""Node 5: qa_dispatcher_node. Answers queries using newly reduced state."""

from typing import Any, Dict
from src.core.state import ParrotGoGraphState
from src.services.qa_dispatcher import dispatch_questions, dispatch_model_questions


def qa_dispatcher_node(state: ParrotGoGraphState) -> Dict[str, Any]:
    """Dispatch QA questions based on current user utterance and reduced state."""
    if (state.get('turn_nlu_engine') or state.get('nlu_engine')) == 'model_v2':
        response = dispatch_model_questions(state.get('turn_question_tasks') or [], state['booking_slots'],
                                            state.get('timezone', 'Asia/Ho_Chi_Minh'))
    else:
        response = dispatch_questions(
            user_text=state["user_current_input"],
            slots=state["booking_slots"],
            session_city=state.get("session_city"),
            timezone=state.get("timezone", "Asia/Ho_Chi_Minh"),
            questions=state.get('turn_questions'),
        )
    answers = (response.get('metadata') or {}).get('answers') or [response]
    places = [a for a in answers if a.get('source') == 'place_lookup_tool']
    pending = state.get('pending_location_query')
    if places:
        last = places[-1]
        pending = None if last.get('success') and (last.get('metadata') or {}).get('unambiguous') else (last.get('metadata') or {}).get('place_name')
    return {"qa_response": response, 'pending_location_query': pending}
