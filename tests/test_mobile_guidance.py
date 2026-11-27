"""Selection checks for suspected malicious mobile applications.

These tests do not identify malware or evaluate AI assessment.
They check which guidance is returned for supplied facts and actions.
"""

import pytest

from src import guidance as g


MOBILE_STEP_IDS = {
    "protect_phone_sensitive_use",
    "recover_suspected_android_app",
}

ANDROID_SOURCE = (
    "https://kyberturvallisuuskeskus.fi/en/news/"
    "national-cyber-security-centre-finlands-weekly-review-182024"
)


def test_selected_mobile_response_includes_specific_guidance():
    """Include phone-specific guidance when installation is recorded."""
    result = g.get_guidance_result(
        "clicked_link",
        answers={"app_installed": "yes"},
        primary_action="isolate_device_and_scan",
    )

    ids = [step["id"] for step in result["action_steps"]]

    assert MOBILE_STEP_IDS <= set(ids)
    assert ids[0] == "protect_phone_sensitive_use"
    assert ANDROID_SOURCE in result["citations"]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize(
    "answers",
    [
        {},
        {"app_installed": "no"},
        {"app_installed": "not_sure"},
    ],
)
def test_installation_is_not_assumed(answers):
    """Missing, denied or uncertain installation is not treated as yes."""
    result = g.get_guidance_result(
        "clicked_link",
        answers=answers,
        primary_action="isolate_device_and_scan",
    )

    ids = {step["id"] for step in result["action_steps"]}

    assert not MOBILE_STEP_IDS.intersection(ids)
    assert ANDROID_SOURCE not in result["citations"]


def test_installation_alone_does_not_select_recovery():
    """An installed application is not proof of a security incident."""
    result = g.get_guidance_result(
        "clicked_link",
        answers={"app_installed": "yes"},
    )

    assert result["action_steps"] == []
    assert result["citations"] == []


def test_no_action_result_has_no_mobile_recovery_instructions():
    """Do not mix a no-action assessment with recovery instructions."""
    result = g.get_guidance_result(
        "clicked_link",
        answers={"app_installed": "yes"},
        primary_action="no_action_needed",
    )

    assert [
        step["id"] for step in result["action_steps"]
    ] == ["no_immediate_action"]

    assert result["citations"] == []


def test_phone_specific_steps_are_not_added_to_business_journey():
    """Keep these phone templates scoped to the configured journey."""
    result = g.get_guidance_result(
        "smb_incident",
        answers={"app_installed": "yes"},
        primary_action="isolate_device_and_scan",
    )

    ids = {step["id"] for step in result["action_steps"]}

    assert not MOBILE_STEP_IDS.intersection(ids)
    assert ANDROID_SOURCE not in result["citations"]