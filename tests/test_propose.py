
from src.ai_service import propose, mock_esim_assessment


def test_propose_interface(monkeypatch):
    # Simulate the AI without making an API request.
    def fake_model(context):
        assert context["answers"]["self_initiated"] == "no"
        return mock_esim_assessment(context["answers"])

    monkeypatch.setattr(
        "src.live_provider.create_model_call",
        lambda: fake_model
    )

    case = {
        "journey": "breach_notice",
        "opening_message": (
            "My phone lost signal after an eSIM "
            "activation that I did not request."
        ),
        "signals": {},
        "consent": {},
    }

    result = propose(
        case,
        {"self_initiated": "no"}
    )

    assert result["risk_level"] == "critical"
    assert result["primary_action"] == "contact_operator_support"
    assert result["escalation_required"] is True
