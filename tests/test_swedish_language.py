
import pytest

from src import live_provider
from src.ai_service import (
    assess_with_model,
    prepare_permitted_context,
    propose,
)


def make_case(language):
    return {
        "journey": "suspicious_message",
        "language": language,
        "opening_message": "I received a suspicious email.",
        "signals": {},
        "consent": {
            "requires_consent": [],
            "pre_granted": [],
        },
    }


def test_provider_prompt_supports_swedish():
    assert "Swedish for sv" in live_provider._SYSTEM_PROMPT
    assert "Finnish for fi" in live_provider._SYSTEM_PROMPT
    assert "English for en" in live_provider._SYSTEM_PROMPT


@pytest.mark.parametrize(
    "language, expected_uncertainty",
    [
        ("en", "not independently verified"),
        ("fi", "riippumattomasti"),
        ("sv", "inte verifierats"),
    ],
)
def test_assessment_language(monkeypatch, language, expected_uncertainty):
    received_contexts = []

    def fake_model(context):
        received_contexts.append(context)
        return {
            "journey": "suspicious_message",
            "risk_level": "medium",
            "urgency": "today",
            "primary_action": "verify_via_official_channel",
            "secondary_actions": [],
            "relevant_topics": [],
            "explanation": "Model-generated explanation",
            "escalation_required": False,
            "escalation_target": None,
        }

    monkeypatch.setattr(
        live_provider,
        "create_model_call",
        lambda: fake_model,
    )

    case = make_case(language)
    result = propose(case)

    assert received_contexts[0]["language"] == language
    assert expected_uncertainty in result["uncertainty"]
    assert result["primary_action"] == "verify_via_official_channel"
    assert result["confidence"] == 0.0

    # The mock explanation remains unchanged.
    assert result["reasoning"] == "Model-generated explanation"


def test_swedish_context_preserved():
    context = prepare_permitted_context(make_case("sv"))

    assert context["language"] == "sv"
    assert "ground_truth" not in context
    assert "simulation" not in context


def fake_safety_model(context):
    """Valid synthetic model result for testing safety overrides."""
    return {
        "journey": context["journey"],
        "risk_level": "medium",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": [],
        "explanation": "Generic model explanation.",
        "escalation_required": False,
        "escalation_target": None,
    }


def test_swedish_esim_safety_override():
    case = make_case("sv")
    case["journey"] = "breach_notice"
    case["opening_message"] = (
        "An eSIM activation I did not request. "
        "I have lost signal."
    )

    result = assess_with_model(
        case,
        answers={"self_initiated": "no"},
        model_call=fake_safety_model,
    )

    assert result["risk_level"] == "critical"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == "contact_operator_support"
    assert result["escalation_required"] is True
    assert result["escalation_target"] == "operator_support_agent"
    assert "Kontakta omedelbart" in result["explanation"]


def test_swedish_shared_sim_code_override():
    case = make_case("sv")
    case["journey"] = "suspicious_call"
    case["opening_message"] = (
        "Someone claiming to be my mobile operator "
        "called and asked for a verification code."
    )

    result = assess_with_model(
        case,
        answers={"code_shared": "yes"},
        model_call=fake_safety_model,
    )

    assert result["risk_level"] == "critical"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == "contact_operator_support"
    assert result["escalation_required"] is True
    assert result["escalation_target"] == "operator_support_agent"
    assert "Kontakta omedelbart" in result["explanation"]


def test_swedish_esim_incident_recognition():
    case = make_case("sv")
    case["journey"] = "breach_notice"
    case["opening_message"] = (
        "Jag fick en eSIM-aktivering som jag inte beställde "
        "och nu har jag ingen täckning."
    )

    result = assess_with_model(
        case,
        answers={"self_initiated": "no"},
        model_call=fake_safety_model,
    )

    assert result["risk_level"] == "critical"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == "contact_operator_support"
    assert "Kontakta omedelbart" in result["explanation"]


def test_swedish_operator_code_incident_recognition():
    case = make_case("sv")
    case["journey"] = "suspicious_call"
    case["opening_message"] = (
        "Jag lämnade en verifieringskod till någon "
        "som påstod sig vara från min mobiloperatör."
    )

    result = assess_with_model(
        case,
        answers={"code_shared": "yes"},
        model_call=fake_safety_model,
    )

    assert result["risk_level"] == "critical"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == "contact_operator_support"
    assert "Kontakta omedelbart" in result["explanation"]


def test_swedish_bank_code_not_treated_as_sim_code():
    case = make_case("sv")
    case["journey"] = "suspicious_call"
    case["opening_message"] = (
        "Jag lämnade en bankkod till någon som "
        "påstod sig vara från min mobiloperatör."
    )

    result = assess_with_model(
        case,
        answers={"code_shared": "yes"},
        model_call=fake_safety_model,
    )

    # The SIM-specific override must not activate.
    assert result["risk_level"] == "medium"
    assert result["primary_action"] == "verify_via_official_channel"


@pytest.mark.parametrize(
    "message, expected",
    [
        ("Jag delade koden.", "yes"),
        ("Jag delade inte koden.", "no"),
        ("Jag gav aldrig koden.", "no"),
        ("Jag har inte gett koden.", "no"),
        ("Jag lämnade en verifieringskod.", "yes"),
        ("Jag läste inte upp koden.", "no"),
        (
            "Jag delade koden. Jag gav aldrig koden.",
            None,
        ),
        ("Någon frågade efter koden.", None),
    ],
)
def test_swedish_code_sharing_detection(
    monkeypatch, message, expected
):
    captured = []

    def fake_model(context):
        captured.append(context["answers"].get("code_shared"))
        return {
            **fake_safety_model(context),
            "relevant_topics": ["code_shared"],
        }

    monkeypatch.setattr(
        live_provider,
        "create_model_call",
        lambda: fake_model,
    )

    case = make_case("sv")
    case["journey"] = "suspicious_call"
    case["opening_message"] = message

    result = propose(case)

    assert captured == [expected]

    if expected is None:
        assert "code_shared" in result["relevant_topics"]
    else:
        assert "code_shared" not in result["relevant_topics"]


def test_existing_code_answer_is_preserved(monkeypatch):
    captured = []

    def fake_model(context):
        captured.append(context["answers"].get("code_shared"))
        return fake_safety_model(context)

    monkeypatch.setattr(
        live_provider,
        "create_model_call",
        lambda: fake_model,
    )

    case = make_case("sv")
    case["journey"] = "suspicious_call"
    case["opening_message"] = "Jag delade koden."

    propose(case, answers={"code_shared": "no"})

    assert captured == ["no"]
