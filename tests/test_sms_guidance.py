"""Selection checks for bank-SMS thread guidance.

These tests check guidance routing and citations.
They do not determine whether an SMS is genuine.
"""

import pytest

from src import guidance as g


SMS_STEP = "check_bank_sms_thread"

SMS_SOURCE = (
    "https://www.traficom.fi/en/everyday-information-security/"
    "protect-your-information-tips-ensuring-security-your-mobile-phone"
)


def test_bank_sms_verification_includes_thread_guidance():
    """Put the SMS explanation before general verification guidance."""
    result = g.get_guidance_result(
        "suspicious_message",
        {},
        primary_action="verify_via_official_channel",
    )

    steps = result["action_steps"]

    assert steps[0]["id"] == SMS_STEP
    assert steps[0]["source_url"] == SMS_SOURCE
    assert steps[0]["evidence_type"] == "external_guidance"
    assert SMS_SOURCE in result["citations"]

    assert "verify_independently" in {
        step["id"] for step in steps
    }


@pytest.mark.parametrize(
    "journey",
    [
        "clicked_link",
        "suspicious_call",
        "breach_notice",
        "smb_incident",
    ],
)
def test_sms_specific_guidance_does_not_leak_to_other_journeys(journey):
    """Keep this SMS template scoped to its configured journey."""
    result = g.get_guidance_result(
        journey,
        {},
        primary_action="verify_via_official_channel",
    )

    assert SMS_STEP not in {
        step["id"] for step in result["action_steps"]
    }

    assert SMS_SOURCE not in result["citations"]