
"""Privacy and AI boundary regression tests.

All incident data is synthetic.
No external provider requests are made.
"""

import pytest

from src.ai_service import (
    AssessmentError,
    assess_with_model,
    prepare_permitted_context,
)


def make_case():
    return {
        "journey": "suspicious_message",
        "language": "en",
        "opening_message": "I received a suspicious message.",
        "signals": {},
        "consent": {
            "requires_consent": [],
            "pre_granted": [],
        },
    }


def valid_model_response(journey="suspicious_message"):
    return {
        "journey": journey,
        "risk_level": "medium",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": [],
        "explanation": "This message should be verified.",
        "escalation_required": False,
        "escalation_target": None,
    }


def test_login_history_requires_consent_by_default():
    case = make_case()

    case["signals"] = {
        "operator_account": {
            "recent_logins": [
                {"device": "Synthetic Test Device"}
            ]
        }
    }

    context = prepare_permitted_context(case)

    assert "recent_logins" not in context["signals"].get(
        "operator_account", {}
    )


def test_synthetic_password_is_removed_before_ai_call():
    case = make_case()
    case["opening_message"] = (
        "My password is DemoSecret42! Please help."
    )

    captured = []

    def fake_provider(context):
        captured.append(context)
        return valid_model_response()

    assess_with_model(case, model_call=fake_provider)

    assert len(captured) == 1
    assert "DemoSecret42!" not in captured[0]["opening_message"]


def test_ai_cannot_change_incident_journey():
    case = make_case()

    def fake_provider(context):
        return valid_model_response(
            journey="suspicious_call"
        )

    with pytest.raises(AssessmentError):
        assess_with_model(case, model_call=fake_provider)


def test_subscription_signal_is_hidden_without_consent():
    case = make_case()

    case["signals"] = {
        "subscription": {
            "network_status": "Synthetic network information"
        }
    }

    context = prepare_permitted_context(case)

    assert "network_status" not in context["signals"].get(
        "subscription", {}
    )


def test_explicit_consent_allows_login_history():
    case = make_case()

    case["signals"] = {
        "operator_account": {
            "recent_logins": [
                {"device": "Synthetic Approved Device"}
            ]
        }
    }

    case["consent"]["requires_consent"] = [
        "operator_account.recent_logins"
    ]

    # Simulate a trusted caller passing an actual consent grant.
    context = prepare_permitted_context(
        case,
        newly_granted=["operator_account.recent_logins"],
    )

    assert context["signals"]["operator_account"]["recent_logins"] == [
        {"device": "Synthetic Approved Device"}
    ]
