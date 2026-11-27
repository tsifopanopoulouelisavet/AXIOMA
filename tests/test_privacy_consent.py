
from src.redact import filter_signals


def test_skip_cannot_expose_sensitive_subscription_signals():
    signals = {
        "subscription": {
            "recent_events": "SIM transfer detected",
            "network_status": "No mobile service",
        }
    }

    # Simulates the UI accidentally removing consent requirements
    # when the user selects Skip.
    consent = {
        "requires_consent": [],
        "pre_granted": [],
    }

    result = filter_signals(signals, consent)

    subscription = result.get("subscription", {})

    assert "recent_events" not in subscription
    assert "network_status" not in subscription


def test_explicit_consent_reveals_only_approved_signal():
    signals = {
        "subscription": {
            "recent_events": "SIM transfer detected",
            "network_status": "No mobile service",
        }
    }

    consent = {
        "requires_consent": [
            "subscription.recent_events",
            "subscription.network_status",
        ],
        "pre_granted": ["subscription.recent_events"],
    }

    result = filter_signals(signals, consent)

    assert result["subscription"]["recent_events"] == (
        "SIM transfer detected"
    )
    assert "network_status" not in result["subscription"]
