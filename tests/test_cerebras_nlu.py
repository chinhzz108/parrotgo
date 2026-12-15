"""Verify Cerebras shares NLU optimizations with provider-specific parameters."""

import json
from unittest.mock import Mock, patch

import pytest

from src.config import Settings, settings
from src.services import llm_extractor
from src.services.llm_extractor import ExtractorServiceError, run_llm_extractor
from src.services.provider_clients import close_clients


def test_cerebras_uses_its_endpoint_and_disables_reasoning(monkeypatch):
    monkeypatch.setattr(settings, "LLM_MODE", "cerebras")
    monkeypatch.setattr(settings, "CEREBRAS_API_KEY", "test-cerebras")
    monkeypatch.setattr(settings, "CEREBRAS_MODEL", "qwen-3.8-27b")
    llm_extractor._provider_cooldowns.clear()
    close_clients()
    client = Mock()
    content = json.dumps({"intents": ["provide_info"], "extracted_slots": [
        {"slot_name": "vehicle_type", "value": "oto_7_cho", "source_text": "7 chỗ", "metadata": {"operation": "replace"}}
    ], "addressed_slots": ["vehicle_type"]})
    client.chat.completions.create.return_value.choices = [Mock(message=Mock(content=content))]
    try:
        with patch("openai.OpenAI", return_value=client) as factory:
            for _ in range(2):
                result = run_llm_extractor({"user_text": "Cho tôi xe 7 chỗ đón ngay bây giờ."})
                assert result["extracted_slots"][0]["value"] == "oto_7_cho"
            factory.assert_called_once_with(base_url="https://api.cerebras.ai/v1", api_key="test-cerebras", timeout=settings.LLM_TIMEOUT_SECONDS, max_retries=settings.LLM_MAX_RETRIES)
        payload = client.chat.completions.create.call_args.kwargs
        assert payload["model"] == "qwen-3.8-27b"
        assert payload["extra_body"] == {"reasoning_effort": "none"}
        assert payload["response_format"] == {"type": "json_object"}
        assert payload["temperature"] == 0
        assert payload["max_completion_tokens"] == 500
        assert len(payload["messages"]) == 2
    finally:
        close_clients()


def test_cerebras_simple_reply_needs_no_remote_request(monkeypatch):
    monkeypatch.setattr(settings, "LLM_MODE", "cerebras")
    with patch("src.services.provider_clients.provider_client", side_effect=AssertionError("unexpected API call")):
        assert run_llm_extractor({"user_text": "4 chỗ"})["extracted_slots"][0]["value"] == "oto_4_cho"


def test_cerebras_requires_its_own_key(monkeypatch):
    monkeypatch.setattr(settings, "LLM_MODE", "cerebras")
    monkeypatch.setattr(settings, "CEREBRAS_API_KEY", None)
    with pytest.raises(ExtractorServiceError) as error:
        run_llm_extractor({"user_text": "Cho tôi xe 7 chỗ đón ngay bây giờ."})
    assert error.value.provider == "cerebras"
    assert error.value.code == "missing_api_key"


def test_cerebras_model_can_be_configured_without_changing_other_providers():
    config = Settings(_env_file=None, LLM_MODE="cerebras", CEREBRAS_API_KEY="test", CEREBRAS_MODEL="qwen-3.8-27b")
    assert config.LLM_MODE == "cerebras"
    assert config.CEREBRAS_MODEL == "qwen-3.8-27b"
