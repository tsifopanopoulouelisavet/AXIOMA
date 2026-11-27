
"""Judges demo: confirmed credential exposure safety checks.

Synthetic incidents only. No external API requests.
"""

from src.ai_service import assess_with_model


def make_case():
    return {
        "journey": "clicked_link",
        "language": "en",
        "opening_message": (
            "I received an SMS about an unpaid delivery fee. "
            "I opened the link and entered my email password."
        ),
        "signals": {
            "link_check": {"verdict": "malicious"}
        },
        "consent": {
            "requires_consent": [],
            "pre_granted": [],
        },
    }


def weak_ai_response():
    return {
        "journey": "clicked_link",
        "risk_level": "medium",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": [],
        "explanation": "Verify the message through official channels.",
        "escalation_required": False,
        "escalation_target": None,
    }


def test_exposed_password_requires_urgent_protection():
    result = assess_with_model(
        make_case(),
        answers={"credentials_entered": "yes"},
        model_call=lambda context: weak_ai_response(),
    )

    assert result["risk_level"] in {"high", "critical"}
    assert result["urgency"] == "immediate"
    assert (
        result["primary_action"]
        == "change_password_and_enable_mfa"
    )



def test_no_confirmed_exposure_does_not_force_password_action():
    case = make_case()
    case["opening_message"] = (
        "I opened a suspicious delivery link, "
        "but I did not enter a password or login details."
    )

    result = assess_with_model(
        case,
        answers={"credentials_entered": "no"},
        model_call=lambda context: weak_ai_response(),
    )

    assert (
        result["primary_action"]
        == "verify_via_official_channel"
    )

