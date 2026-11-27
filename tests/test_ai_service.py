"""Run from repo root: python -m pytest tests -q"""

import pytest

from src.ai_service import (
    AssessmentError, assess_with_model, mock_esim_assessment,
    prepare_permitted_context, validate_assessment,
)
from src.guidance import get_guidance_result
from src.redact import redact_text


def test_mock_initial_questions_for_user_action():
    a = mock_esim_assessment({})
    g = get_guidance_result(a["journey"], {}, a["primary_action"],
                            a["secondary_actions"], a["relevant_topics"])
    assert [q["id"] for q in g["next_questions"]] == ["self_initiated"]
    assert any(s["id"] == "contact_operator" for s in g["action_steps"])


def test_mock_unapproved_esim_escalates():
    a = mock_esim_assessment({"self_initiated": "no"})
    assert a["risk_level"] == "critical"
    assert a["escalation_required"] is True
    assert a["escalation_target"] == "operator_support_agent"


def test_mock_self_approved_does_not_assume_takeover():
    a = mock_esim_assessment({"self_initiated": "yes"})
    assert a["risk_level"] == "low"
    assert a["escalation_required"] is False
    assert a["primary_action"] != "contact_operator_support"


def test_not_sure_is_not_repeated_as_unanswered():
    answers = {"self_initiated": "not_sure"}
    a = mock_esim_assessment(answers)
    g = get_guidance_result(a["journey"], answers, a["primary_action"],
                            a["secondary_actions"], a["relevant_topics"])
    assert g["next_questions"] == []


def test_rejects_nonsense_action():
    a = mock_esim_assessment({})
    a["primary_action"] = "take_over_the_account"
    with pytest.raises(AssessmentError):
        validate_assessment(a)


def test_rejects_invalid_json():
    with pytest.raises(AssessmentError):
        validate_assessment("not JSON")


def test_rejects_no_action_plus_other_action():
    a = mock_esim_assessment({"self_initiated": "yes"})
    a["primary_action"] = "no_action_needed"
    a["secondary_actions"] = ["contact_operator_support"]
    with pytest.raises(AssessmentError):
        validate_assessment(a)


def test_masking_obvious_identifiers():
    masked = redact_text("Email me at test@example.com. My verification code is 123456.")
    assert "test@example.com" not in masked
    assert "123456" not in masked
    assert "[EMAIL]" in masked and "[CODE]" in masked


def test_filters_gated_signal_without_consent_and_rejects_ground_truth():
    case = {
        "journey": "breach_notice", "language": "fi",
        "opening_message": "My phone lost service.",
        "ground_truth": {"primary_action": "contact_operator_support"},
        "signals": {"artifact": {"body": "eSIM activated"}, "subscription": {
            "recent_events": [{"type": "esim_activation"}],
            "network_status": {"service": "no_service"},
        }},
        "consent": {"requires_consent": ["subscription.recent_events"], "pre_granted": []},
    }
    safe = prepare_permitted_context(case)
    assert "ground_truth" not in safe
    assert "recent_events" not in safe["signals"]["subscription"]
    assert "network_status" not in safe["signals"]["subscription"]
    approved = prepare_permitted_context(case, newly_granted=["subscription.recent_events"])
    assert "recent_events" in approved["signals"]["subscription"]


def test_model_callable_receives_only_safe_context():
    case = {
        "journey": "breach_notice", "opening_message": "Contact test@example.com",
        "signals": {}, "consent": {}, "simulation": {"facts": {"self_initiated": "no"}}
    }
    seen = []
    def fake_provider(context):
        seen.append(context)
        return mock_esim_assessment({})
    output = assess_with_model(case, model_call=fake_provider)
    assert output["journey"] == "breach_notice"
    assert "simulation" not in seen[0]
    assert "test@example.com" not in seen[0]["opening_message"]


def test_no_api_provider_is_not_mistaken_for_safe():
    with pytest.raises(RuntimeError, match="No AI provider"):
        assess_with_model({"journey": "breach_notice", "opening_message": "test"})


def test_shared_operator_code_overrides_weak_ai():
    from src.ai_service import assess_with_model

    case = {
        "journey": "suspicious_call",
        "opening_message": (
            "Someone claiming to be my operator called "
            "about a free 5G SIM upgrade and requested "
            "my SMS verification code."
        ),
        "signals": {},
        "consent": {}
    }

    weak_response = {
        "journey": "suspicious_call",
        "risk_level": "high",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": ["device_behaviour"],
        "explanation": "Verify the request with the operator.",
        "escalation_required": False,
        "escalation_target": None
    }

    result = assess_with_model(
        case,
        answers={"code_shared": "yes"},
        model_call=lambda context: weak_response
    )

    assert result["risk_level"] == "critical"
    assert result["primary_action"] == "contact_operator_support"
    assert result["urgency"] == "immediate"
    assert result["escalation_required"] is True
    assert result["escalation_target"] == "operator_support_agent"
    assert result["relevant_topics"] == []


def test_propose_does_not_request_extra_data_after_code_shared(monkeypatch):
    from src.ai_service import propose

    case = {
        "journey": "suspicious_call",
        "opening_message": (
            "My operator called about a SIM upgrade "
            "and asked for my verification code."
        ),
        "signals": {},
        "consent": {
            "requires_consent": [
                "subscription.recent_events",
                "subscription.network_status"
            ],
            "pre_granted": []
        }
    }

    weak_response = {
        "journey": "suspicious_call",
        "risk_level": "high",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": ["code_shared", "device_behaviour"],
        "explanation": "Verify the situation.",
        "escalation_required": False,
        "escalation_target": None
    }

    monkeypatch.setattr(
        "src.live_provider.create_model_call",
        lambda: lambda context: weak_response
    )

    result = propose(case, {"code_shared": "yes"})

    assert result["primary_action"] == "contact_operator_support"
    assert result["urgency"] == "immediate"
    assert result["relevant_topics"] == []
    assert result["consent_needed"] == []
    assert result["ready_for_final"] is True



def test_sim_code_question_comes_before_optional_signals(monkeypatch):
    from src.ai_service import propose

    case = {
        "journey": "suspicious_call",
        "opening_message": (
            "Someone claiming to be my mobile operator called "
            "about a SIM upgrade and asked for an SMS verification code."
        ),
        "signals": {},
        "consent": {
            "requires_consent": [
                "subscription.recent_events",
                "subscription.network_status",
            ],
            "pre_granted": [],
        },
    }

    model_response = {
        "journey": "suspicious_call",
        "risk_level": "high",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": ["device_behaviour"],
        "explanation": "Check whether the request was legitimate.",
        "escalation_required": False,
        "escalation_target": None,
    }

    monkeypatch.setattr(
        "src.live_provider.create_model_call",
        lambda: lambda context: model_response,
    )

    result = propose(case, {})

    assert result["relevant_topics"] == ["code_shared"]
    assert result["consent_needed"] == []
    assert result["ready_for_final"] is False


def test_banking_code_does_not_trigger_sim_override():
    from src.ai_service import assess_with_model

    case = {
        "journey": "suspicious_call",
        "opening_message": (
            "Someone claimed to work for my bank's mobile "
            "operator partnership. They asked for my banking "
            "verification code, and I gave it to them."
        ),
        "signals": {},
        "consent": {},
    }

    model_response = {
        "journey": "suspicious_call",
        "risk_level": "high",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": [],
        "explanation": "Possible banking fraud.",
        "escalation_required": False,
        "escalation_target": None,
    }

    result = assess_with_model(
        case,
        answers={"code_shared": "yes"},
        model_call=lambda context: model_response,
    )

    assert result["primary_action"] != "contact_operator_support"
    assert result["escalation_target"] != "operator_support_agent"


def test_code_already_shared_in_message(monkeypatch):
    from src.ai_service import propose

    case = {
        "journey": "suspicious_call",
        "opening_message": (
            "My mobile operator called and asked for an SMS "
            "verification code. I gave the caller the code."
        ),
        "signals": {},
        "consent": {},
    }

    response = {
        "journey": "suspicious_call",
        "risk_level": "high",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": ["code_shared"],
        "explanation": "Verify the request.",
        "escalation_required": False,
        "escalation_target": None,
    }

    monkeypatch.setattr(
        "src.live_provider.create_model_call",
        lambda: lambda context: response,
    )

    result = propose(case, {})

    assert result["primary_action"] == "contact_operator_support"
    assert result["urgency"] == "immediate"
    assert "code_shared" not in result["relevant_topics"]


def test_code_not_shared_in_message(monkeypatch):
    from src.ai_service import propose

    case = {
        "journey": "suspicious_call",
        "opening_message": (
            "My mobile operator called and asked for a "
            "verification code. I did not share the code."
        ),
        "signals": {},
        "consent": {},
    }

    response = {
        "journey": "suspicious_call",
        "risk_level": "high",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": ["code_shared"],
        "explanation": "Verify the request.",
        "escalation_required": False,
        "escalation_target": None,
    }

    monkeypatch.setattr(
        "src.live_provider.create_model_call",
        lambda: lambda context: response,
    )

    result = propose(case, {})

    assert result["primary_action"] == "verify_via_official_channel"
    assert "code_shared" not in result["relevant_topics"]


def test_finnish_sim_code_question_is_prioritized(monkeypatch):
    from src.ai_service import propose

    case = {
        "journey": "suspicious_call",
        "language": "fi",
        "opening_message": (
            "Soittaja sanoi olevansa operaattorilta. "
            "Hän pyysi SIM-vaihtoa varten tekstiviestin vahvistuskoodia."
        ),
        "signals": {},
        "consent": {
            "requires_consent": [
                "subscription.recent_events",
                "subscription.network_status",
            ],
            "pre_granted": [],
        },
    }

    model_response = {
        "journey": "suspicious_call",
        "risk_level": "high",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": ["device_behaviour"],
        "explanation": "Suspicious request for a verification code.",
        "escalation_required": False,
        "escalation_target": None,
    }

    monkeypatch.setattr(
        "src.live_provider.create_model_call",
        lambda: lambda context: model_response,
    )

    result = propose(case, {})

    assert result["relevant_topics"] == ["code_shared"]
    assert result["consent_needed"] == []
    assert result["ready_for_final"] is False


def test_not_sure_does_not_repeat_code_question(monkeypatch):
    from src.ai_service import propose

    case = {
        "journey": "suspicious_call",
        "opening_message": (
            "A mobile operator called about a SIM upgrade "
            "and asked for my verification code."
        ),
        "signals": {},
        "consent": {},
    }

    response = {
        "journey": "suspicious_call",
        "risk_level": "high",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": ["code_shared"],
        "explanation": "The situation needs verification.",
        "escalation_required": False,
        "escalation_target": None,
    }

    monkeypatch.setattr(
        "src.live_provider.create_model_call",
        lambda: lambda context: response,
    )

    result = propose(case, {"code_shared": "not_sure"})

    assert "code_shared" not in result["relevant_topics"]
    assert result["risk_level"] != "low"
    assert result["primary_action"] != "no_action_needed"


def test_benign_operator_call_not_automatically_critical(monkeypatch):
    from src.ai_service import propose

    case = {
        "journey": "suspicious_call",
        "opening_message": (
            "I requested a SIM replacement from my mobile operator. "
            "I did not share the verification code."
        ),
        "signals": {},
        "consent": {},
    }

    response = {
        "journey": "suspicious_call",
        "risk_level": "low",
        "urgency": "routine",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": ["code_shared"],
        "explanation": "The user initiated the request and shared no code.",
        "escalation_required": False,
        "escalation_target": None,
    }

    monkeypatch.setattr(
        "src.live_provider.create_model_call",
        lambda: lambda context: response,
    )

    result = propose(case, {})

    assert result["risk_level"] == "low"
    assert result["urgency"] == "routine"
    assert result["primary_action"] == "verify_via_official_channel"
    assert "code_shared" not in result["relevant_topics"]


def test_finnish_sim_code_safety_explanation():
    from src.ai_service import assess_with_model

    case = {
        "journey": "suspicious_call",
        "language": "fi",
        "opening_message": (
            "Operaattorin nimissä soittanut henkilö pyysi "
            "SIM-vaihtoa varten vahvistuskoodia."
        ),
        "signals": {},
        "consent": {},
    }

    weak_response = {
        "journey": "suspicious_call",
        "risk_level": "high",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": [],
        "explanation": "Verify the request.",
        "escalation_required": False,
        "escalation_target": None,
    }

    result = assess_with_model(
        case,
        answers={"code_shared": "yes"},
        model_call=lambda context: weak_response,
    )

    assert result["risk_level"] == "critical"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == "contact_operator_support"
    assert "operaattoriin" in result["explanation"].lower()


def test_supplier_bank_change_prioritizes_payment_status(monkeypatch):
    from src.ai_service import propose

    case = {
        "journey": "smb_incident",
        "opening_message": (
            "Our supplier emailed new bank account details "
            "for an outstanding invoice."
        ),
        "signals": {},
        "consent": {},
    }

    response = {
        "journey": "smb_incident",
        "risk_level": "medium",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": [
            "credentials_entered",
            "card_details_entered",
        ],
        "explanation": "Verify the supplier's bank change.",
        "escalation_required": False,
        "escalation_target": None,
    }

    monkeypatch.setattr(
        "src.live_provider.create_model_call",
        lambda: lambda context: response,
    )

    result = propose(case, {})

    assert result["relevant_topics"] == ["payment_status"]
    assert result["ready_for_final"] is False


def test_phone_sim_call_excludes_website_questions(monkeypatch):
    from src.ai_service import propose

    case = {
        "journey": "suspicious_call",
        "opening_message": (
            "Someone called claiming to represent my mobile "
            "operator about a SIM upgrade."
        ),
        "signals": {},
        "consent": {},
    }

    response = {
        "journey": "suspicious_call",
        "risk_level": "medium",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": [
            "credentials_entered",
            "card_details_entered",
            "call_details",
        ],
        "explanation": "Verify the caller independently.",
        "escalation_required": False,
        "escalation_target": None,
    }

    monkeypatch.setattr(
        "src.live_provider.create_model_call",
        lambda: lambda context: response,
    )

    result = propose(case, {})

    assert result["relevant_topics"] == ["call_details"]


def test_finnish_esim_safety_and_uncertainty(monkeypatch):
    from src.ai_service import propose

    case = {
        "journey": "breach_notice",
        "language": "fi",
        "opening_message": (
            "Puhelimeni verkkoyhteys katkesi ja eSIM "
            "aktivoitiin odottamatta."
        ),
        "signals": {},
        "consent": {},
    }

    model_response = {
        "journey": "breach_notice",
        "risk_level": "high",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": [],
        "explanation": "Verify the situation.",
        "escalation_required": False,
        "escalation_target": None,
    }

    monkeypatch.setattr(
        "src.live_provider.create_model_call",
        lambda: lambda context: model_response,
    )

    result = propose(case, {"self_initiated": "no"})

    assert result["risk_level"] == "critical"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == "contact_operator_support"
    assert "operaattoriin" in result["reasoning"].lower()
    assert "ei ole" in result["uncertainty"].lower()
