
from src.guidance import get_guidance_result


def test_suspicious_call_guidance():
    result = get_guidance_result(
        journey="suspicious_call",
        answers={},
        relevant_topics=["code_shared"],
    )

    assert isinstance(result, dict)
    assert "action_steps" in result
    assert "next_questions" in result


def test_small_business_guidance():
    result = get_guidance_result(
        journey="smb_incident",
        answers={},
    )

    assert isinstance(result, dict)
    assert "action_steps" in result
    assert "citations" in result
    assert "contacts" in result

import pytest


@pytest.mark.parametrize("journey", [
    "suspicious_message",
    "clicked_link",
    "suspicious_call",
    "breach_notice",
    "smb_incident",
])
def test_all_five_guidance_journeys(journey):
    result = get_guidance_result(
        journey=journey,
        answers={},
    )

    assert isinstance(result, dict)
    assert result.get("journey") == journey
    assert isinstance(result.get("action_steps"), list)
    assert isinstance(result.get("citations"), list)
    assert isinstance(result.get("contacts"), list)
    assert isinstance(result.get("next_questions"), list)
