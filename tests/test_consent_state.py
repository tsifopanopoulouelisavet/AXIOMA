from src.consent_state import record_consent, build_consent_view
from src.ai_service import prepare_permitted_context


def make_case():
    return {
        "journey": "breach_notice",
        "opening_message": "Possible SIM takeover",
        "signals": {
            "subscription": {
                "recent_events": "SIM transfer detected",
                "network_status": "No service",
            }
        },
        "consent": {
            "requires_consent": [
                "subscription.recent_events",
                "subscription.network_status",
            ],
            "pre_granted": [],
        },
    }


def test_skip_keeps_signals_private():
    granted, skipped = record_consent(
        [], [], "subscription.recent_events", False
    )
    assert granted == []
    assert skipped == ["subscription.recent_events"]

    case = make_case()
    case["consent"] = build_consent_view(case["consent"], granted)
    context = prepare_permitted_context(case)

    assert not context["signals"].get("subscription")


def test_allow_only_approved_signal():
    granted, skipped = record_consent(
        [], [], "subscription.recent_events", True
    )
    assert skipped == []

    case = make_case()
    case["consent"] = build_consent_view(case["consent"], granted)
    context = prepare_permitted_context(case)

    assert context["signals"]["subscription"]["recent_events"] == "SIM transfer detected"
    assert "network_status" not in context["signals"]["subscription"]


def test_skip_after_allow_revokes_access():
    granted, skipped = record_consent(
        [], [], "subscription.recent_events", True
    )
    granted, skipped = record_consent(
        granted, skipped, "subscription.recent_events", False
    )

    assert granted == []
    assert skipped == ["subscription.recent_events"]
