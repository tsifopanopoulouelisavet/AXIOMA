"""Offline regressions for fallback evidence priority."""

import pytest

import app


@pytest.fixture(autouse=True)
def disable_ai(monkeypatch):
    # Never construct or call a live provider in these tests.
    monkeypatch.setattr(app, "AI_SERVICE_AVAILABLE", False)


def assess(message, answers, journey="suspicious_call", signals=None):
    case = {
        "journey": journey,
        "opening_message": message,
        "signals": signals or {},
        "consent": {"requires_consent": [], "pre_granted": []},
    }
    result, source = app.evaluate_with_eelis_ai(case, [], answers)
    assert source == "Safety Rules Fallback"
    assert set(result) == {
        "journey", "risk_level", "urgency", "primary_action",
        "secondary_actions", "escalation_required", "escalation_target",
        "relevant_topics", "consent_needed", "signals_used", "reasoning",
        "uncertainty", "confidence", "ready_for_final",
    }
    return result


@pytest.mark.parametrize("delivery_notice", [False, True])
def test_no_code_does_not_suppress_exposed_credentials(delivery_notice):
    message = "I entered my password on a suspicious website."
    if delivery_notice:
        message += " My card has been posted notification had no link."
    result = assess(
        message, {"code_shared": "no", "credentials_entered": "yes"},
        journey="clicked_link",
    )
    assert result["risk_level"] == "high"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == "change_password_and_enable_mfa"
    assert result["escalation_required"] is True
    assert result["escalation_target"] == "security_specialist"


def test_no_code_does_not_suppress_malicious_link():
    result = assess(
        "A suspicious message asked me to open a link.",
        {"code_shared": "no"}, journey="suspicious_message",
        signals={"link_check": {"verdict": "malicious"}},
    )
    assert result["journey"] == "suspicious_message"
    assert result["risk_level"] == "high"
    assert result["primary_action"] == "do_not_interact_and_delete"
    assert result["escalation_required"] is False
    assert result["escalation_target"] is None


def test_no_code_without_other_exposure_stays_low_risk():
    result = assess("A caller requested a verification code.", {"code_shared": "no"})
    assert result["risk_level"] == "low"
    assert result["primary_action"] == "do_not_interact_and_delete"
    assert result["escalation_required"] is False
    assert result["escalation_target"] is None


def test_benign_delivery_notice_stays_benign():
    result = assess(
        "My renewed card has been posted. There is no link.",
        {"code_shared": "no"}, journey="suspicious_message",
    )
    assert result["risk_level"] == "none"
    assert result["primary_action"] == "no_action_needed"
    assert result["escalation_required"] is False


@pytest.mark.parametrize(
    "message,answers,journey,action,target",
    [
        (
            "A suspicious operator caller requested a SIM upgrade code.",
            {"code_shared": "yes"}, "suspicious_call",
            "contact_operator_support", "operator_support_agent",
        ),
        (
            "My phone lost service after an unexpected eSIM activation.",
            {"code_shared": "no", "self_initiated": "no"}, "breach_notice",
            "contact_operator_support", "operator_support_agent",
        ),
        (
            "I entered a banking verification code on a suspicious website.",
            {"code_shared": "yes"}, "clicked_link",
            "contact_bank_and_block_cards", "human_advisor",
        ),
        (
            "I keep getting unexpected MFA prompts repeatedly.",
            {"code_shared": "no"}, "breach_notice",
            "change_password_and_enable_mfa", None,
        ),
    ],
)
def test_existing_serious_indicators_keep_priority(message, answers, journey, action, target):
    result = assess(message, answers, journey)
    assert result["risk_level"] == "critical"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == action
    assert result["escalation_required"] is (target is not None)
    assert result["escalation_target"] == target
