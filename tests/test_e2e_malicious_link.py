
import copy

import app


def make_case(verdict="malicious"):
    """DSA-D-0242 representative input; no ground truth."""
    return {
        "case_id": "DSA-D-0242",
        "journey": "suspicious_message",
        "language": "sv",
        "opening_message": (
            "Jag fick ett mejl om skatteåterbäring som jag "
            "får genom att logga in med bankkoder. Är det äkta?"
        ),
        "signals": {
            "artifact": {
                "type": "email",
                "body": (
                    "Verotoimisto: Sinulle on myönnetty "
                    "veronpalautus. Tunnistaudu pankkitunnuksilla."
                ),
            },
            "link_check": {"verdict": verdict},
            "subscription": {"network_status": {"service": "normal"}},
        },
        "consent": {
            "requires_consent": ["subscription.network_status"],
            "pre_granted": [],
        },
    }


def wrong_ai_proposal():
    """Reproduce the incorrect live AI assessment."""
    return {
        "journey": "suspicious_message",
        "risk_level": "high",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "relevant_topics": ["credentials_entered"],
        "consent_needed": [],
        "signals_used": [],
        "reasoning": "Viestissä pyydetään pankkitunnuksia.",
        "uncertainty": "Assessment not independently verified.",
        "confidence": 0.0,
        "ready_for_final": False,
        "escalation_required": False,
        "escalation_target": None,
    }


def test_official_case_ai_path_corrected(monkeypatch):
    received = []

    def fake_propose(view, answers):
        received.append(copy.deepcopy(view))
        return wrong_ai_proposal()

    monkeypatch.setattr(app, "AI_SERVICE_AVAILABLE", True)
    monkeypatch.setattr(app, "propose", fake_propose)

    result, source = app.evaluate_with_eelis_ai(
        make_case(), [], {}
    )

    assert source.startswith("Eelis AI Model")
    assert received[0]["language"] == "sv"
    assert received[0]["signals"]["link_check"]["verdict"] == "malicious"
    assert "Safety Rules Override" in source

    # Consent-gated data must remain unavailable.
    assert (
        received[0]["signals"]["subscription"]["network_status"]
        == "available_with_consent"
    )

    assert result["risk_level"] == "high"
    assert result["urgency"] == "today"
    assert result["primary_action"] == "do_not_interact_and_delete"
    assert result["ready_for_final"] is True
    assert result["relevant_topics"] == []
    assert "Länkkontrollen" in result["reasoning"]


def test_unknown_link_does_not_trigger_guard(monkeypatch):
    monkeypatch.setattr(app, "AI_SERVICE_AVAILABLE", True)
    monkeypatch.setattr(
        app, "propose", lambda view, answers: wrong_ai_proposal()
    )

    result, source = app.evaluate_with_eelis_ai(
        make_case("unknown"), [], {}
    )

    assert source.startswith("Eelis AI Model")
    assert result["primary_action"] == "verify_via_official_channel"
    assert result["ready_for_final"] is False
    assert "Safety Rules Override" not in source


def test_immediate_credential_response_preserved(monkeypatch):
    urgent = wrong_ai_proposal()
    urgent.update({
        "urgency": "immediate",
        "primary_action": "change_password_and_enable_mfa",
        "ready_for_final": True,
        "relevant_topics": [],
    })

    monkeypatch.setattr(app, "AI_SERVICE_AVAILABLE", True)
    monkeypatch.setattr(
        app, "propose", lambda view, answers: urgent
    )

    result, source = app.evaluate_with_eelis_ai(
        make_case(), [], {"credentials_entered": "yes"}
    )

    assert source.startswith("Eelis AI Model")
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == "change_password_and_enable_mfa"


def test_ai_exception_uses_safe_fallback(monkeypatch):
    def failing_propose(view, answers):
        raise RuntimeError("Synthetic provider failure")

    monkeypatch.setattr(app, "AI_SERVICE_AVAILABLE", True)
    monkeypatch.setattr(app, "propose", failing_propose)

    result, source = app.evaluate_with_eelis_ai(
        make_case(), [], {}
    )

    assert source == "Safety Rules Fallback"
    assert result["risk_level"] == "high"
    assert result["urgency"] == "today"
    assert result["primary_action"] == "do_not_interact_and_delete"


def test_critical_risk_is_not_downgraded(monkeypatch):
    critical = wrong_ai_proposal()
    critical.update({
        "risk_level": "critical",
        "urgency": "today",
        "primary_action": "contact_bank_and_block_cards",
    })

    monkeypatch.setattr(app, "AI_SERVICE_AVAILABLE", True)
    monkeypatch.setattr(
        app, "propose", lambda view, answers: critical
    )

    result, source = app.evaluate_with_eelis_ai(
        make_case(), [], {}
    )

    assert source.startswith("Eelis AI Model")
    assert result["risk_level"] == "critical"
    assert result["primary_action"] == "contact_bank_and_block_cards"
