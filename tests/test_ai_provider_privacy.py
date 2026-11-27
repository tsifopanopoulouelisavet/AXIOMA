
"""Offline tests of AI provider privacy and error handling."""

import io
import json
from urllib.error import HTTPError

import pytest

from src.ai_service import assess_with_model, AssessmentError
from src.live_provider import create_model_call, ProviderError


def valid_response():
    assessment = {
        "journey": "suspicious_message",
        "risk_level": "high",
        "urgency": "today",
        "primary_action": "do_not_interact_and_delete",
        "secondary_actions": [],
        "relevant_topics": [],
        "explanation": "Do not interact with the suspicious message.",
        "escalation_required": False,
        "escalation_target": None,
    }
    return io.BytesIO(json.dumps({
        "choices": [{
            "message": {
                "content": json.dumps(assessment)
            }
        }]
    }).encode("utf-8"))


def make_provider(opener):
    return create_model_call(
        api_key="FAKE_TEST_KEY",
        model="synthetic-test-model",
        base_url="https://provider.invalid/v1",
        opener=opener,
    )


def test_outgoing_http_payload_is_filtered():
    captured = []

    def fake_http(request, timeout):
        captured.append(json.loads(request.data))
        return valid_response()

    provider = make_provider(fake_http)

    case = {
        "journey": "suspicious_message",
        "language": "en",
        "opening_message": (
            "My password is DemoSecret42! "
            "Contact person@example.org."
        ),
        "signals": {
            "operator_account": {
                "recent_logins": [
                    {"device": "Private Synthetic Device"}
                ]
            },
            "subscription": {
                "network_status": "Private Synthetic Status"
            },
            "link_check": {
                "verdict": "malicious"
            },
        },
        "consent": {
            "requires_consent": [],
            "pre_granted": [],
        },
        "ground_truth": {
            "secret": "ORGANISER_ONLY"
        },
    }

    result = assess_with_model(case, model_call=provider)

    assert len(captured) == 1

    outgoing = captured[0]
    raw_payload = json.dumps(outgoing)

    assert "DemoSecret42!" not in raw_payload
    assert "person@example.org" not in raw_payload
    assert "Private Synthetic Device" not in raw_payload
    assert "Private Synthetic Status" not in raw_payload
    assert "ORGANISER_ONLY" not in raw_payload

    context = json.loads(
        outgoing["messages"][1]["content"].partition("\n")[2]
    )

    assert context["signals"]["link_check"]["verdict"] == "malicious"
    assert "recent_logins" not in context["signals"]["operator_account"]
    assert "network_status" not in context["signals"]["subscription"]
    assert result["primary_action"] == "do_not_interact_and_delete"


def test_provider_creation_does_not_make_request():
    calls = []

    def fake_http(request, timeout):
        calls.append(request)
        return valid_response()

    make_provider(fake_http)

    assert calls == []


def test_http_failure_does_not_expose_provider_body():
    def failing_http(request, timeout):
        raise HTTPError(
            request.full_url,
            500,
            "Synthetic server error",
            None,
            io.BytesIO(b"PRIVATE_TEST_RESPONSE_BODY"),
        )

    provider = make_provider(failing_http)

    with pytest.raises(ProviderError) as exc:
        provider({"journey": "suspicious_message"})

    assert "PRIVATE_TEST_RESPONSE_BODY" not in str(exc.value)


def test_malformed_ai_response_is_rejected():
    def malformed_http(request, timeout):
        return io.BytesIO(json.dumps({
            "choices": [{
                "message": {"content": "not valid JSON"}
            }]
        }).encode("utf-8"))

    provider = make_provider(malformed_http)

    case = {
        "journey": "suspicious_message",
        "language": "en",
        "opening_message": "Synthetic suspicious message.",
        "signals": {},
        "consent": {
            "requires_consent": [],
            "pre_granted": [],
        },
    }

    with pytest.raises(AssessmentError):
        assess_with_model(case, model_call=provider)
