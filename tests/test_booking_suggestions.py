"""Advice, interrupted confirmations and explicit replies across real core turns."""

from copy import deepcopy
from unittest.mock import Mock, patch

import pytest

from src.config import settings
from src.core.graph import build_parrotgo_graph
from src.core.state import create_initial_state, empty_address_slot
from src.services import qa_dispatcher
from src.services.booking_suggestions import make_suggestion, render_suggestion
from src.services.llm_extractor import mock_extract, run_llm_extractor
from src.services.fast_extract import simple_reply


@pytest.fixture
def chat(monkeypatch):
    monkeypatch.setattr(settings, "LLM_MODE", "mock")
    monkeypatch.setattr(settings, "MAP_MODE", "mock")
    monkeypatch.setattr(settings, "RAG_ENABLED", False)
    graph = build_parrotgo_graph(db_manager=Mock(), persist=False)
    state = create_initial_state("advice-test", "0900000000", "Test", "2026-10-12T10:00:00+07:00", crm_profile={})

    class Chat:
        def __init__(self):
            self.state = state

        def say(self, text):
            self.state = graph.invoke({**self.state, "user_current_input": text}, {"configurable": {"thread_id": "advice-test"}})
            return self.state["final_response_text"]

    return Chat()


def address(name="120 Lê Duẩn, Hà Nội", confirmed=False):
    slot = empty_address_slot()
    slot.update(raw=name, formatted=name, address_name=name, coords={"lat": 21.0245, "lng": 105.8415},
                components={"detail": "120", "street": "Lê Duẩn", "ward": "Phường Cửa Nam", "province_city": "Hà Nội"},
                location_precision="exact", service_area_allowed=True,
                status="confirmed" if confirmed else "extracted", requires_confirmation=not confirmed)
    return slot


def awaiting_pickup(chat):
    chat.state["booking_slots"]["pickup"] = address()
    chat.state['booking_slots']['pickup_time'].update(value='now', status='extracted')
    chat.state["last_bot_action"] = {"action_type": "confirm_slots", "target_slots": ["pickup"], "metadata": {"type": "proposed_address"}}


def awaiting_vehicle(chat):
    chat.state['booking_slots']['pickup'] = address(confirmed=True)
    chat.state['booking_slots']['destination'] = address('Bệnh viện E, Hà Nội', True)
    chat.state['last_bot_action'] = {'action_type':'ask_slot', 'target_slots':['vehicle_type'], 'metadata':{}}


@pytest.mark.parametrize('phrase', ['Ừ đúng rồi', 'Ừ, đúng rồi ạ', 'Vâng đúng rồi', 'Dạ đúng rồi'])
@pytest.mark.parametrize('mode', ['mock', 'groq'])
@pytest.mark.parametrize('fast_path', [True, False])
def test_spoken_approval_keeps_destination_without_new_lookup(chat, monkeypatch, phrase, mode, fast_path):
    monkeypatch.setattr(settings, 'LLM_MODE', mode)
    monkeypatch.setattr(settings, 'LLM_FAST_PATH_ENABLED', fast_path)
    slot = address('Bệnh viện E, Hà Nội')
    chat.state['booking_slots']['destination'] = deepcopy(slot)
    chat.state['last_bot_action'] = {'action_type': 'confirm_slots', 'target_slots': ['destination'],
                                     'metadata': {'type': 'proposed_address'}}
    with patch('src.services.provider_clients.provider_client', side_effect=AssertionError('unexpected provider request')), \
         patch('src.core.nodes.map_service.resolve_address_update', side_effect=AssertionError('unexpected map lookup')) as lookup:
        chat.say(phrase)
    lookup.assert_not_called()
    result = chat.state['booking_slots']['destination']
    assert result['status'] == 'confirmed'
    assert result['requires_confirmation'] is False
    for key in ('raw', 'formatted', 'coords', 'components'):
        assert result[key] == slot[key]
    assert chat.state['turn_extracted_slots'] == []


def legacy_advice(chat):
    """Old checkpoints may still have offered both confirmation and suggestion."""
    text = chat.say('Có 5 người thì đi xe nào?')
    chat.state['pending_suggestion'] = chat.state['deferred_suggestion']
    chat.state['response_plan'] = []
    chat.state['presented_question'] = None
    return text


@pytest.mark.parametrize("count,vehicle", [(1, "oto_4_cho"), (4, "oto_4_cho"), (5, "oto_7_cho"), (7, "oto_7_cho"), (8, None)])
def test_passenger_advice_is_not_a_booking_update(chat, count, vehicle):
    before = deepcopy(chat.state["booking_slots"])
    reply = chat.say(f"Có {count} người thì đi được xe nào?")
    assert chat.state["booking_slots"] == before
    assert chat.state["booking_revision"] == 0
    if vehicle:
        assert chat.state['deferred_suggestion']['options'] == [vehicle]
        assert chat.state['pending_suggestion'] is None
        assert reply.count('?') == 1
    else:
        assert "không đủ sức chứa" in reply
        assert chat.state["pending_suggestion"] is None


def test_capacity_configuration_is_shared(chat, monkeypatch):
    monkeypatch.setattr(settings, "MAX_PASSENGERS_OTO_4_CHO", 3)
    chat.say("Có 4 người thì đi xe nào?")
    assert chat.state["deferred_suggestion"]["options"] == ["oto_7_cho"]


def test_specific_vehicle_conflict_does_not_invite_or_mention_other(chat):
    reply = chat.say("Xe 4 chỗ đi 5 người được không?")
    assert "không đủ sức chứa" in reply
    assert "bảy chỗ" not in reply and "7 chỗ" not in reply
    assert chat.state["pending_suggestion"] is None


def test_same_vehicle_no_invitation_other_vehicle_invites_change(chat):
    chat.state["booking_slots"]["vehicle_type"] = {"value": "oto_4_cho", "status": "extracted"}
    reply = chat.say("Xe 4 chỗ chở được mấy người?")
    assert "4 hành khách" in reply
    assert "có muốn" not in reply
    reply = chat.say("Xe 7 chỗ chở được mấy người?")
    assert chat.state['deferred_suggestion']['options'] == ['oto_7_cho']
    assert 'đổi sang' not in reply
    assert chat.state["booking_slots"]["vehicle_type"]["value"] == "oto_4_cho"


def test_yes_to_single_invitation_only_selects_vehicle(chat):
    awaiting_vehicle(chat)
    chat.say("Có 5 người thì đi xe nào?")
    chat.say("Vâng")
    assert chat.state["booking_slots"]["vehicle_type"]["value"] == "oto_7_cho"
    assert chat.state["booking_slots"]["passengers"]["value"] is None
    assert chat.state['booking_status'] == 'confirming'
    assert chat.state['booking_status'] != 'booking_pending'
    assert chat.state["pending_suggestion"] is None


@pytest.mark.parametrize("selection", ["Loại xe 7 chỗ", "Tôi muốn loại xe 7 chỗ"])
def test_plain_vehicle_selection_is_not_treated_as_a_question(chat, selection):
    chat.say(selection)
    assert chat.state["booking_slots"]["vehicle_type"]["value"] == "oto_7_cho"
    assert "ask_question" not in chat.state["intents"]


@pytest.mark.parametrize("reply", ["Vâng", "Không"])
def test_interrupted_address_confirmation_asks_which_part(chat, reply):
    awaiting_pickup(chat)
    text = legacy_advice(chat)
    assert text.index('5 người') < text.index('đúng không')
    before = deepcopy(chat.state["booking_slots"])
    chat.say(reply)
    assert chat.state["booking_slots"] == before
    assert chat.state["fallback_count"] == 0
    assert "xác nhận đang chờ hay" in chat.state["final_response_text"]
    chat.say("gợi ý")
    assert chat.state["booking_slots"]["pickup"]["requires_confirmation"]
    assert chat.state["booking_slots"]["vehicle_type"]["value"] == ("oto_7_cho" if reply == "Vâng" else None)


def test_explicit_primary_confirmation_after_ambiguity(chat):
    awaiting_pickup(chat)
    legacy_advice(chat)
    chat.say("Vâng")
    chat.say("Xác nhận điểm đón")
    assert chat.state["booking_slots"]["pickup"]["status"] == "confirmed"
    assert chat.state["booking_slots"]["vehicle_type"]["value"] is None


def test_declining_named_vehicle_does_not_reject_address(chat):
    awaiting_pickup(chat)
    legacy_advice(chat)
    before = deepcopy(chat.state["booking_slots"]["pickup"])
    chat.say("Không chọn xe 7 chỗ")
    assert chat.state["booking_slots"]["pickup"] == before
    assert chat.state["pending_suggestion"] is None


@pytest.mark.parametrize("reply,selected", [("Đồng ý gợi ý", "oto_7_cho"), ("Không đồng ý gợi ý", None)])
def test_explicit_suggestion_reply_does_not_touch_address(chat, reply, selected):
    awaiting_pickup(chat)
    legacy_advice(chat)
    before = deepcopy(chat.state["booking_slots"]["pickup"])
    chat.say(reply)
    assert chat.state["booking_slots"]["pickup"] == before
    assert chat.state["booking_slots"]["vehicle_type"]["value"] == selected


def test_clarification_context_survives_nlu_failure(chat):
    from src.services.llm_extractor import ExtractorServiceError
    awaiting_pickup(chat)
    legacy_advice(chat)
    chat.say("Vâng")
    with patch("src.core.nodes.extractor.run_llm_extractor", side_effect=ExtractorServiceError("groq", "timeout")):
        chat.say("Nói rõ thêm")
    assert chat.state["suggestion_reply_polarity"] == "confirm"
    chat.say("Gợi ý")
    assert chat.state["booking_slots"]["vehicle_type"]["value"] == "oto_7_cho"
    assert chat.state["booking_slots"]["pickup"]["requires_confirmation"]


def test_unrelated_booking_answer_retires_unspoken_suggestion(chat):
    chat.say("Có 5 người thì đi xe nào?")
    chat.say("Đón tôi tại Hồ Gươm")
    assert chat.state["pending_suggestion"] is None
    chat.say("Vâng")
    assert chat.state["booking_slots"]["vehicle_type"]["value"] is None


def test_two_vehicles_require_a_choice(chat):
    chat.say("Có những loại xe nào?")
    chat.say("Đồng ý")
    assert chat.state["booking_slots"]["vehicle_type"]["value"] is None
    chat.say("Chọn xe 4 chỗ")
    assert chat.state["booking_slots"]["vehicle_type"]["value"] == "oto_4_cho"


@pytest.mark.parametrize("entry", [run_llm_extractor, mock_extract, simple_reply])
def test_all_extractors_guard_ambiguous_approval(chat, entry):
    awaiting_pickup(chat)
    legacy_advice(chat)
    context = {**chat.state, "user_text": "vâng"}
    result = entry(context)
    assert result["suggestion_resolution"] == "clarify"
    assert "confirm" not in result["intents"]


@pytest.mark.parametrize("pickup,destination,focus,expected", [
    (False, True, "destination", "pickup"), (True, False, "pickup", "destination"),
    (False, False, "destination", "destination"), (False, False, None, None),
    (True, True, "pickup", "absent"),
])
def test_place_role_matrix(chat, pickup, destination, focus, expected):
    for role, confirmed in [("pickup", pickup), ("destination", destination)]:
        if confirmed:
            chat.state["booking_slots"][role] = address(role, True)
    chat.state["qa_response"] = {"success": True, "source": "place_lookup_tool", "metadata": {
        "suggestion_allowed": True, "place_name": "Hồ Gươm", "formatted_address": "Hồ Gươm, Hà Nội"}}
    action = {"action_type": "ask_slot", "target_slots": [focus] if focus else []}
    chat.state["turn_previous_action"] = action
    suggestion = make_suggestion(chat.state, action)
    if expected == "absent":
        assert suggestion is None
    else:
        assert suggestion["target_slot"] == expected


def test_place_lookup_then_explicit_replacement_keeps_address_validation(chat):
    awaiting_pickup(chat)
    reply = chat.say("Hồ Gươm ở đâu?")
    assert 'đúng không' in reply
    assert 'đổi điểm đón' not in reply
    assert chat.state["booking_slots"]["pickup"]["raw"] == "120 Lê Duẩn, Hà Nội"
    chat.say('Nói lại giúp tôi')
    assert chat.state["booking_slots"]["pickup"]["raw"] == "120 Lê Duẩn, Hà Nội"
    chat.say("Đổi điểm đón sang Hồ Gươm")
    assert "Hồ Gươm" in chat.state["booking_slots"]["pickup"]["formatted"]
    assert chat.state["booking_slots"]["pickup"]["requires_confirmation"]
    assert chat.state["pending_suggestion"] is None


def test_place_lookup_failures_never_suggest(chat, monkeypatch):
    from src.db.in_memory_cache import geo_cache
    from src.services.vietmap_client import vietmap_client
    monkeypatch.setattr(geo_cache, "lookup_poi_alias", lambda *a, **k: [])
    monkeypatch.setattr(vietmap_client, "resolve_address", lambda *a, **k: {"tool_status": "AMBIGUOUS", "candidates": [
        {"name": "Hồ Gươm", "formatted": "Hồ Gươm, Hà Nội"}]})
    chat.say("Hồ Gươm ở đâu?")
    assert chat.state["pending_suggestion"] is None
    monkeypatch.setattr(vietmap_client, "resolve_address", Mock(side_effect=RuntimeError("offline")))
    reply = chat.say("Hồ Gươm ở đâu?")
    assert "chưa tra cứu" in reply
    assert chat.state["pending_suggestion"] is None


def test_unrelated_question_retires_old_suggestion(chat):
    chat.say("Có 5 người thì đi xe nào?")
    chat.say("Có được hút thuốc không?")
    assert chat.state["pending_suggestion"] is None
    chat.say("Vâng")
    assert chat.state["booking_slots"]["vehicle_type"]["value"] is None


def test_vehicle_fare_and_capacity_are_scoped(chat, monkeypatch):
    faq = Mock()
    faq.search_faq_policy.return_value = {"success": True, "answer_text": "Dạ xe 4 chỗ giá 18.000 đồng ạ.", "source": "approved", "metadata": {}}
    monkeypatch.setattr(qa_dispatcher, "chroma_faq_client", faq)
    chat.state["booking_slots"]["vehicle_type"] = {"value": "oto_7_cho", "status": "extracted"}
    reply = chat.say("Xe 4 chỗ chở mấy người và giá bao nhiêu?")
    assert "4 hành khách" in reply and "18.000" in reply
    assert "bảy chỗ" not in reply
    assert faq.search_faq_policy.call_args.kwargs["vehicle_type"] == "oto_4_cho"
    assert faq.search_faq_policy.call_args.kwargs["strict_vehicle"]


@pytest.mark.parametrize("text", [
    "Chọn xe 7 chỗ, xe 4 chỗ chở được mấy người?",
    "Chọn xe 7 chỗ và xe 4 chỗ chở được mấy người?",
])
def test_explicit_change_and_question_use_separate_vehicle_scopes(chat, text):
    reply = chat.say(text)
    assert chat.state["booking_slots"]["vehicle_type"]["value"] == "oto_7_cho"
    assert chat.state["qa_response"]["metadata"]["answered_vehicles"] == ["oto_4_cho"]
    assert "4 hành khách" in reply


def test_explicit_address_answer_and_vehicle_question_preserve_both(chat):
    reply = chat.say("Đón tôi tại Ga Hà Nội, xe 4 chỗ chở được mấy người?")
    assert chat.state["booking_slots"]["vehicle_type"]["value"] is None
    assert chat.state["booking_slots"]["pickup"]["raw"] == "Ga Hà Nội"
    assert 'đúng không' in reply and 'có muốn chọn' not in reply
    assert chat.state['deferred_suggestion']['options'] == ['oto_4_cho']


def test_record_passengers_only_when_explicitly_requested(chat):
    chat.say("Ghi nhận 5 người, xe 7 chỗ chở được mấy người?")
    assert chat.state["booking_slots"]["passengers"]["value"] == 5
    assert chat.state["booking_slots"]["vehicle_type"]["value"] is None


def test_explicit_confirmation_and_vehicle_selection_in_one_reply(chat):
    awaiting_pickup(chat)
    chat.say("Có 5 người thì đi xe nào?")
    chat.say("Điểm đón đúng rồi và chọn xe 7 chỗ")
    assert chat.state["booking_slots"]["pickup"]["status"] == "confirmed"
    assert chat.state["booking_slots"]["vehicle_type"]["value"] == "oto_7_cho"


def ready_trip(chat):
    slots = chat.state["booking_slots"]
    slots["pickup"] = address(confirmed=True)
    slots["destination"] = address("Bệnh viện E, Hà Nội", True)
    slots["vehicle_type"] = {"value": "oto_4_cho", "status": "extracted"}
    slots["pickup_time"]["value"] = "now"
    slots["pickup_time"]["status"] = "extracted"
    chat.state.update(ready_to_book=True, booking_status="confirming",
                      last_bot_action={"action_type": "confirm_booking", "target_slots": ["pickup", "destination", "vehicle_type", "pickup_time"],
                                       "metadata": {"booking_revision": 0}})


def test_approval_of_vehicle_advice_never_confirms_ready_trip(chat):
    ready_trip(chat)
    reply = legacy_advice(chat)
    assert "đã đúng chưa" in reply
    chat.say("Vâng")
    assert chat.state["booking_status"] != "booking_pending"
    chat.say("Gợi ý")
    assert chat.state["booking_slots"]["vehicle_type"]["value"] == "oto_7_cho"
    assert chat.state["booking_status"] == "confirming"
    assert chat.state["last_bot_action"]["metadata"]["booking_revision"] == chat.state["booking_revision"]
    chat.say("Vâng")
    assert chat.state["booking_status"] == "booking_pending"


def test_question_keeps_booking_confirmation_visible(chat):
    ready_trip(chat)
    reply = chat.say("Có được hút thuốc không?")
    assert "đã đúng chưa" in reply
    assert chat.state["booking_revision"] == 0


def test_same_place_deduplicates_invitation(chat):
    awaiting_pickup(chat)
    chat.state["booking_slots"]["pickup"].update(raw="Hồ Gươm", formatted="Hồ Gươm, Hà Nội", place_id="ho_guom")
    reply = chat.say("Hồ Gươm ở đâu?")
    assert 'đúng không' in reply
    assert "có muốn" not in reply
    assert chat.state["pending_suggestion"] is None


def test_first_location_question_asks_customer_to_choose_role(chat):
    reply = chat.say("Hồ Gươm ở đâu?")
    assert chat.state["pending_suggestion"]["target_slot"] is None
    assert "làm điểm đón hay điểm đến" in reply
    chat.say("Vâng")
    assert chat.state["booking_slots"]["pickup"]["raw"] is None
    chat.say("Điểm đến")
    assert "Hồ Gươm" in chat.state["booking_slots"]["destination"]["raw"]


def test_location_question_keeps_existing_destination_question(chat):
    chat.state["last_bot_action"] = {"action_type": "ask_slot", "target_slots": ["destination"], "metadata": {}}
    reply = chat.say("Hồ Gươm ở đâu?")
    assert chat.state["pending_suggestion"]["target_slot"] == "destination"
    assert chat.state["last_bot_action"]["target_slots"] == ["destination"]
    assert "xe đến tại" in reply


def test_national_place_lookup_only_proposes_booking(chat, monkeypatch):
    from src.db.in_memory_cache import geo_cache
    from src.services.vietmap_client import vietmap_client
    monkeypatch.setattr(geo_cache, "lookup_poi_alias", lambda *a, **k: [])
    monkeypatch.setattr(vietmap_client, "resolve_address", lambda *a, **k: {
        "tool_status": "SUCCESS", "formatted": "Bến Thành, Thành phố Hồ Chí Minh", "candidates": [],
        "coords": {"lat": 10.772, "lng": 106.698}, "components": {"province_city": "Thành phố Hồ Chí Minh"}})
    before = deepcopy(chat.state['booking_slots'])
    reply = chat.say("Bến Thành ở đâu?")
    assert 'Bến Thành' in reply and "ngoài phạm vi" not in reply
    assert chat.state['booking_slots'] == before
    assert chat.state['booking_status'] != 'booked'
    assert chat.state['pending_suggestion']['kind'] == 'place'


def test_unavailable_fare_is_not_invented(chat):
    reply = chat.say("Xe 4 chỗ giá bao nhiêu?")
    assert "chưa có thông tin" in reply
    assert "18.000" not in reply
    assert chat.state['pending_suggestion'] is None
    assert chat.state['deferred_suggestion'] is None


@pytest.mark.parametrize("channel", ["cli", "web", "voice"])
def test_same_advice_flow_through_all_session_adapters(tmp_path, monkeypatch, channel):
    import asyncio
    from src.cli.runner import SessionRunner
    from src.core.validators import validate_spoken_text

    monkeypatch.setattr(settings, "LLM_MODE", "mock")
    monkeypatch.setattr(settings, "MAP_MODE", "mock")
    monkeypatch.setattr(settings, "RAG_ENABLED", False)
    monkeypatch.setattr(settings, "GEO_DATA_PATH", str(tmp_path / "places.json"))
    runner = SessionRunner("0900000000", "Adapter test", db_path=str(tmp_path / "booking.db"))
    runner.start_new_session()

    if channel == "web":
        from src.web.application import create_app
        from src.web.runtime import WebRuntime
        from src.web.routes.sessions import process_turn
        from src.web.schemas import TurnRequest
        from starlette.requests import Request
        runtime = WebRuntime()
        app = create_app(runtime)
        session = {"runner": runner, "history": [], "lock": asyncio.Lock(), "lease_id": "test"}
        monkeypatch.setitem(runtime.sessions, runner.session_id, session)
        monkeypatch.setattr(runtime, "active_web_session", lambda _: session)
        monkeypatch.setattr(runtime.admission, "renew", lambda *a: True)

    def say(text):
        if channel == "cli":
            return runner.handle_turn(text)
        if channel == "web":
            return asyncio.run(process_turn(runner.session_id, TurnRequest(message=text), Request({"type": "http", "app": app})))["bot_response"]
        turn = runner.begin_voice_turn()
        return runner.commit_voice_turn(runner.prepare_voice_turn(text, turn))

    response = say("Có 5 người thì đi xe nào?")
    validate_spoken_text(response)
    assert "bảy chỗ" in response
    before = runner.voice_snapshot()
    assert before['deferred_suggestion']['options'] == ['oto_7_cho']
    assert before['pending_suggestion'] is None
    assert not before['last_bot_action']['metadata']['has_pending_suggestion']
    say('Chọn xe 7 chỗ')
    after = runner.voice_snapshot()
    assert after["booking_slots"]["vehicle_type"]["value"] == "oto_7_cho"
    assert after["booking_slots"]["passengers"]["value"] is None
    assert after["booking_status"] == "collecting"
