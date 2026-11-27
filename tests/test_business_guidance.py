"""Checks for supplier-payment guidance selection.

These tests check guidance routing and citations.
They do not evaluate AI threat assessment.
"""

import pytest

from src import guidance as g


SUPPLIER_STEP = "verify_supplier_bank_change"

SUPPLIER_SOURCE = (
    "https://www.traficom.fi/en/everyday-information-security/"
    "scam-or-not-how-can-you-spot-difference"
)


def test_business_verification_prioritises_supplier_guidance():
    """Put specific business guidance before general verification."""
    result = g.get_guidance_result(
        "smb_incident",
        {},
        primary_action="verify_via_official_channel",
    )

    assert result["action_steps"][0]["id"] == SUPPLIER_STEP
    assert result["action_steps"][0]["source_url"] == SUPPLIER_SOURCE
    assert SUPPLIER_SOURCE in result["citations"]


@pytest.mark.parametrize(
    "journey",
    [
        "suspicious_message",
        "clicked_link",
        "suspicious_call",
        "breach_notice",
    ],
)
def test_supplier_guidance_does_not_leak_into_other_journeys(journey):
    """Do not add supplier-payment instructions to other journeys."""
    result = g.get_guidance_result(
        journey,
        {},
        primary_action="verify_via_official_channel",
    )

    assert SUPPLIER_STEP not in {
        step["id"] for step in result["action_steps"]
    }
    assert SUPPLIER_SOURCE not in result["citations"]


def test_business_label_alone_does_not_trigger_payment_guidance():
    """A business journey alone does not justify an action."""
    result = g.get_guidance_result("smb_incident", {})

    assert result["action_steps"] == []
    assert result["citations"] == []


def test_no_action_result_excludes_supplier_warning():
    """Do not mix a no-action result with payment warnings."""
    result = g.get_guidance_result(
        "smb_incident",
        {},
        primary_action="no_action_needed",
    )

    assert [
        step["id"] for step in result["action_steps"]
    ] == ["no_immediate_action"]

    assert result["citations"] == []