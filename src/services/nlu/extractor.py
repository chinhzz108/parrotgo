"""NLU orchestration and validated results."""

from typing import Any, Dict

from src.config import settings
from src.core.validators import validate_extractor_output
from src.services.nlu.mock import mock_extract
from src.services.nlu.providers import extract_live, validate_provider_configuration
from src.services.nlu.rules import _focused_address_reply, _result


def run_llm_extractor(context: Dict[str, Any]) -> Dict[str, Any]:
    if context.get('nlu_engine', settings.NLU_ENGINE) == 'model_v2':
        from src.services.nlu.model import understand
        return understand({**context, 'nlu_engine': 'model_v2'})
    from src.services.vehicle_policy import unsupported_request, enforce_result
    original = str(context.get('user_text') or '')
    import re
    # Explicit human assistance is actionable before address/coverage routing.
    # Negative and hypothetical questions remain contextual requests.
    wants_operator = re.search(r'\b(?:cho\s+(?:tôi|mình|em)\s+gặp|chuyển(?:\s+máy)?\s+(?:cho\s+(?:tôi|mình|em)\s+)?(?:sang|đến)?\s*|gặp\s+)(?:tổng đài viên|nhân viên|người thật)\b', original, re.I)
    if wants_operator and not re.search(r'\b(?:không|đừng|chưa|nếu|có thể)\b', original[:wants_operator.start()], re.I) and not re.search(r'được không', original, re.I):
        return _result(['request_operator'], [], [])
    from src.services.address_refinement import clean_address_detail
    if re.search(r'\bkhông\s+có\s+.+\s+(?:à|hả|ư|sao)[.!?]*$', original, re.I):
        return {**_result(['unclear'], [], []), 'address_dispute': True}
    if context.get('pending_location_query') and re.match(r'^(?:ý\s+(?:tôi|mình|em)\s+là|(?:tôi|mình|em)\s+muốn nói|không phải|thực ra)', original, re.I):
        value = clean_address_detail(original)
        return {**_result(['ask_question'], [], []), 'questions': [value + ' ở đâu?']}
    from src.services.utterance import is_greeting
    if is_greeting(original):
        # Route through QA so the acknowledgment precedes the pending question,
        # including when a greeting interrupted audio. Never treat it as a slot.
        return {**_result(['ask_question'], [], []), 'questions': [original], 'unsupported_vehicle': None}
    label, cleaned = unsupported_request(original, context.get('last_bot_action'))
    if label and not cleaned:
        return enforce_result(_result(['provide_info'], [], []), original, context.get('last_bot_action'))
    from src.services.service_area import coverage_answer
    from src.services.utterance import booking_request
    if coverage_answer(original) and not booking_request(original):
        return {**_result(['ask_question'], [], []), 'questions':[original], 'unsupported_vehicle':None}
    from src.services.address_inputs import short_address
    from src.services.outing import interpret_outing
    result = interpret_outing(context)
    if result is None:
        result = short_address(context) if not label else None
    if result is None:
        result = _run_extractor({**context, 'user_text': cleaned} if label else context)
    from src.services.address_dialogue import bind_address_confirmation
    result = bind_address_confirmation(context, enforce_result(result, original, context.get('last_bot_action')))
    if context.get('input_source') == 'voice':
        for update in result.get('extracted_slots', []):
            update.setdefault('metadata', {})['input_source'] = 'voice'
    return result


def _run_extractor(context: Dict[str, Any]) -> Dict[str, Any]:
    """Run the configured provider; live failures remain explicit and recoverable."""
    from src.services.booking_suggestions import interpret_suggestion_reply
    from src.services.utterance import APPROVAL, NEGATIVE_VEHICLE, RESUME_MESSAGE, conversation_control, question_clauses, booking_request, clauses
    text = str(context.get('user_text') or '')
    control = conversation_control(text)
    def validated(result):
        if control:
            result = {**result, 'conversation_control':control}
        return validate_extractor_output(result, context)
    if text == RESUME_MESSAGE:
        result = _result(['chit_chat'], [], [])
        result['conversation_control'] = {'command': 'resume', 'target': None}
        return validated(result)
    if control and not control['remaining']:
        result = _result(['repeat_request'], [], [])
        result['conversation_control'] = control
        return validated(result)
    if control:
        context = {**context, 'user_text': control['remaining']}
        text = control['remaining']
    if NEGATIVE_VEHICLE.fullmatch(text.strip()):
        result = validated(_result(['chit_chat'], [], []))
        result.update(suggestion_resolution='reject', suggestion_polarity=None)
        return result
    if 'presented_question' in context and ('response_plan' not in context or context.get('response_plan')) and context['presented_question'] is None and APPROVAL.fullmatch(text.strip()):
        return validated(_result(['chit_chat'], [], []))
    if not context.get('pending_suggestion') and context.get('deferred_suggestion'):
        import re
        if re.fullmatch(r'(?:đồng ý|không đồng ý|chọn|không chọn)\s+(?:gợi ý|đề xuất)[.!]*', text, re.I):
            return validated(_result(['chit_chat'], [], []))
    questions = question_clauses(text)
    suggested = interpret_suggestion_reply(context)
    if suggested is not None:
        result = validated(suggested)
        result.update(
            suggestion_resolution=suggested["suggestion_resolution"],
            suggestion_polarity=suggested["suggestion_polarity"],
        )
        return result
    if questions and all(part in questions for part in clauses(text)) and not booking_request(text):
        result = _result(['ask_question'], [], [])
        result['questions'] = questions
        return validated(result)
    from src.services.address_dialogue import focused_reply

    reply = focused_reply(context) if len(clauses(text)) == 1 else None
    if reply is not None:
        return validated(reply)
    if settings.LLM_FAST_PATH_ENABLED and len(clauses(text)) == 1:
        from src.services.fast_extract import simple_reply

        reply = simple_reply(context)
        if reply is not None:
            return validated(reply)
    if settings.LLM_MODE == "mock":
        result = mock_extract(context)
        if control:
            result['conversation_control'] = control
        return validated(result)
    validate_provider_configuration()
    focused = _focused_address_reply(context) if len(clauses(text)) == 1 and not control else None
    if focused is not None:
        return validated(focused)
    result = extract_live(context)
    if control:
        result['conversation_control'] = control
    return result
