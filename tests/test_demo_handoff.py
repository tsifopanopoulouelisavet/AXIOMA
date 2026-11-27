"""Synthetic, offline regressions for support routing and handoff wording."""

import pytest

import app
from tests.test_conversation_flow import button, proposal, ui


@pytest.mark.parametrize("action,target,expected,excluded", [
    ("contact_bank_and_block_cards", "human_advisor", "Contact your bank immediately", "Contact your mobile operator"),
    ("contact_operator_support", "operator_support_agent", "Contact your mobile operator", "Contact your bank"),
    ("isolate_device_and_scan", "security_specialist", "trusted security specialist", "Contact your mobile operator"),
    ("escalate_to_human", "business_security_support", "organisation's IT or security team", "Contact your mobile operator"),
    ("escalate_to_human", "human_advisor", "affected service", "Contact your mobile operator"),
])
def test_support_routing(action, target, expected, excluded):
    text = app.escalation_guidance(proposal(primary_action=action, escalation_target=target))
    assert expected in text
    assert excluded not in text


def test_combined_bank_and_sim_actions_keep_both_channels():
    text = app.escalation_guidance(proposal(
        primary_action="contact_operator_support", escalation_target="operator_support_agent",
        secondary_actions=["contact_bank_and_block_cards"],
    ))
    assert "Contact your bank immediately" in text
    assert "Contact your mobile operator" in text


@pytest.mark.parametrize("source", ["Safety Rules Fallback", "Eelis AI Model (src/ai_service.py)"])
def test_handoff_ui_distinguishes_ai_processing_from_support_contact(monkeypatch, source):
    calls = []
    # Stub the assessment even for the AI-labelled path: no live provider runs.
    at = ui(monkeypatch, lambda *args: (calls.append(args) or proposal(
        primary_action="contact_bank_and_block_cards", escalation_target="human_advisor",
    ), source))
    assert not at.exception
    text = " ".join(item.value for item in at.markdown)
    assert "No real support agent has been contacted" in text
    assert "external AI provider" in text
    assert "Contact your bank immediately" in text
    assert "contact your operator yourself" not in text
    assert "does not send any information" not in text
    button(at, "Show simulated handoff").click().run()
    assert not at.exception
    info = " ".join(item.value for item in at.info)
    assert "No real support agent has been contacted" in info
    assert "external AI provider" in info
    assert "No information was sent" not in info
    assert len(calls) == 1
