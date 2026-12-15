"""Provider throttling must not trap the conversation or lose its question."""

from copy import deepcopy
from unittest.mock import Mock, patch

import httpx
import pytest
from openai import RateLimitError

from src.config import settings
from src.services.nlu import providers as llm_extractor
from src.services.llm_extractor import ExtractorServiceError, run_llm_extractor
from src.services.provider_clients import close_clients


@pytest.fixture(autouse=True)
def reset_provider_cooldown():
    llm_extractor._provider_cooldowns.clear()
    close_clients()
    yield
    llm_extractor._provider_cooldowns.clear()
    close_clients()


def test_rate_limit_waits_without_repeated_requests_and_recovers(monkeypatch):
    monkeypatch.setattr(settings, "LLM_MODE", "groq")
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-key")
    clock = [100.0]
    monkeypatch.setattr(llm_extractor, "cooldown_time", lambda: clock[0])
    response = httpx.Response(429, headers={"retry-after": "10"}, request=httpx.Request("POST", "https://example.invalid"))
    client = Mock()
    client.chat.completions.create.side_effect = RateLimitError("limit", response=response, body={"code": "rate_limit_exceeded"})
    context = {"user_text": "Không phải cho tôi đi Vincom Plaza."}
    with patch("openai.OpenAI", return_value=client):
        for _ in range(2):
            with pytest.raises(ExtractorServiceError) as error:
                run_llm_extractor(context)
            assert error.value.code == "rate_limited"
            assert error.value.retry_after == 10
        assert client.chat.completions.create.call_count == 1
        assert run_llm_extractor({"user_text": "4 chỗ"})["extracted_slots"][0]["value"] == "oto_4_cho"
        assert client.chat.completions.create.call_count == 1
        clock[0] = 112.0
        client.chat.completions.create.side_effect = None
        client.chat.completions.create.return_value.choices = [Mock(message=Mock(content='{"intents":["ask_question"],"extracted_slots":[],"addressed_slots":[]}'))]
        assert run_llm_extractor(context)["intents"] == ["ask_question"]
        assert client.chat.completions.create.call_count == 2


def test_confirmation_survives_two_nlu_failures(tmp_path, monkeypatch):
    from src.cli.runner import SessionRunner

    monkeypatch.setattr(settings, "LLM_MODE", "groq")
    runner = SessionRunner("0900000000", "Recovery test", db_path=str(tmp_path / "booking.db"))
    runner.handle_turn("xin chào")
    config = {"configurable": {"thread_id": runner.session_id}}
    state = runner.graph.get_state(config).values
    slots = deepcopy(state["booking_slots"])
    slots["destination"].update(
        raw="Bệnh viện E", address_name="Bệnh viện E", formatted="Bệnh viện E, Hà Nội",
        components={"ward": "Phường Nghĩa Đô", "province_city": "Hà Nội"},
        coords={"lat": 21.04, "lng": 105.8}, service_area_allowed=True,
        location_precision="poi", requires_confirmation=True, status="extracted",
    )
    prior_action = {"action_type": "confirm_slots", "target_slots": ["destination"], "metadata": {"type": "proposed_address"}}
    runner.graph.update_state(config, {"booking_slots": slots, "last_bot_action": prior_action,
                                     'response_plan':[], 'presented_question':{
                                         'text':'Điểm đến này đúng không ạ?', 'action':prior_action,
                                         'booking_revision':state['booking_revision'], 'response_id':'heard-confirmation'}})
    with patch("src.core.nodes.extractor.run_llm_extractor", side_effect=ExtractorServiceError("groq", "rate_limited", 10)):
        for _ in range(2):
            reply = runner.handle_turn("đúng vậy")
            state = runner.graph.get_state(config).values
            assert "trục trặc" in reply and "vẫn được giữ" in reply
            assert state["nlu_resume_action"] == prior_action
            assert state["booking_slots"]["destination"]["requires_confirmation"]
            assert state["handoff_reason"] is None
    with patch("src.services.provider_clients.provider_client", side_effect=AssertionError("should confirm locally")):
        reply = runner.handle_turn("đúng rồi")
    state = runner.graph.get_state(config).values
    assert state["nlu_error"] is None
    assert state["nlu_retry_count"] == 0
    assert state["nlu_resume_action"] is None
    assert not state["booking_slots"]["destination"]["requires_confirmation"]
    assert state["booking_slots"]["destination"]["status"] == "confirmed"
    assert state["last_bot_action"]["target_slots"] == ["pickup"]
    assert "chưa xử lý" not in reply
