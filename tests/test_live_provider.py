"""All tests run entirely offline. No API key, charges, or network calls."""
import json
import pytest

from src.ai_service import assess_with_model, mock_esim_assessment
from src.guidance import get_guidance_result
from src.live_provider import ProviderError, create_model_call


class FakeHTTP:
    def __init__(self, body):
        self.body = body
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, size=-1):
        return self.body


def example_case():
    return {
        "journey": "breach_notice", "language": "en", "audience": "consumer",
        "opening_message": "My email test@example.com was given with a SIM question.",
        "signals": {"artifact": {"body": "A new eSIM was activated"}, "subscription": {
            "recent_events": [{"type": "esim_activation"}]}},
        "consent": {"requires_consent": ["subscription.recent_events"], "pre_granted": []},
        "ground_truth": {"risk_level": "high"},
    }


def test_provider_receives_safe_context_and_integrates_with_guidance():
    seen = {}
    def fake_open(req, timeout):
        seen["endpoint"] = req.full_url
        seen["auth"] = req.headers["Authorization"]
        seen["payload"] = json.loads(req.data)
        content = json.dumps(mock_esim_assessment({"self_initiated": "no"}))
        return FakeHTTP(json.dumps({"choices": [{"message": {"content": content}}]}).encode())
    provider = create_model_call(api_key="fake-token", model="fake-model",
                                 base_url="https://api.openai.com/v1", opener=fake_open)
    assessment = assess_with_model(example_case(), answers={"self_initiated": "no"}, model_call=provider)
    message = seen["payload"]["messages"][1]["content"]
    assert "test@example.com" not in message
    assert '"ground_truth"' not in message
    assert '"recent_events"' not in message  # consent not granted
    assert seen["endpoint"] == "https://api.openai.com/v1/chat/completions"
    assert assessment["primary_action"] == "contact_operator_support"
    guidance = get_guidance_result(assessment["journey"], {"self_initiated": "no"},
                                   assessment["primary_action"], assessment["secondary_actions"],
                                   assessment["relevant_topics"])
    assert any(step["id"] == "contact_operator" for step in guidance["action_steps"])


def test_provider_refuses_missing_credentials():
    with pytest.raises(ProviderError, match="Missing"):
        create_model_call(api_key="", model="", base_url="https://api.openai.com/v1")


def test_provider_refuses_http_url():
    with pytest.raises(ProviderError, match="HTTPS"):
        create_model_call(api_key="fake", model="fake", base_url="http://localhost:1234/v1")


def test_provider_rejects_malformed_response():
    provider = create_model_call(api_key="fake", model="fake", base_url="https://api.openai.com/v1",
                                 opener=lambda req, timeout: FakeHTTP(b'{"wrong":"format"}'))
    with pytest.raises(ProviderError, match="malformed"):
        provider({"journey": "breach_notice"})


def test_provider_rejects_bad_assessment():
    provider = create_model_call(api_key="fake", model="fake", base_url="https://api.openai.com/v1",
            opener=lambda req, timeout: FakeHTTP(json.dumps({"choices": [{"message": {"content": "not-json"}}]}).encode()))
    from src.ai_service import AssessmentError
    with pytest.raises(AssessmentError):
        assess_with_model(example_case(), model_call=provider)
