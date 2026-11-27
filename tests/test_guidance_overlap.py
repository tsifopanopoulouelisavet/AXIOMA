"""Regression checks for overlapping containment guidance."""

import copy
import json

import pytest

from src import guidance as g


MOBILE_STEP_IDS = [
    "protect_phone_sensitive_use",
    "recover_suspected_android_app",
]

GENERAL_STEP_ID = "contain_suspected_infection"


def test_mobile_steps_replace_general_containment_and_its_citation():
    """Show specific mobile steps without generic containment."""
    data = g.load_guidance()

    general_step = next(
        step
        for step in data["unknown"]["steps"]
        if step["id"] == GENERAL_STEP_ID
    )

    result = g.get_guidance_result(
        "clicked_link",
        answers={"app_installed": "yes"},
        primary_action="isolate_device_and_scan",
    )

    assert [
        step["id"] for step in result["action_steps"]
    ] == MOBILE_STEP_IDS

    selected_urls = list(
        dict.fromkeys(
            step["source_url"]
            for step in result["action_steps"]
        )
    )

    assert result["citations"] == selected_urls
    assert general_step["source_url"] not in result["citations"]


@pytest.mark.parametrize(
    "answers",
    [
        {},
        {"app_installed": "no"},
        {"app_installed": "not_sure"},
    ],
)
def test_general_containment_remains_without_mobile_steps(answers):
    """Keep the fallback when mobile conditions do not match."""
    result = g.get_guidance_result(
        "clicked_link",
        answers=answers,
        primary_action="isolate_device_and_scan",
    )

    assert [
        step["id"] for step in result["action_steps"]
    ] == [GENERAL_STEP_ID]


@pytest.mark.parametrize("missing_id", MOBILE_STEP_IDS)
def test_partial_mobile_configuration_preserves_fallback(
    tmp_path,
    monkeypatch,
    missing_id,
):
    """One mobile step alone must not suppress the fallback."""
    data = copy.deepcopy(g.load_guidance())

    data["clicked_link"]["steps"] = [
        step
        for step in data["clicked_link"]["steps"]
        if step["id"] != missing_id
    ]

    path = tmp_path / "partial_mobile.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(g, "GUIDANCE_PATH", path)

    result = g.get_guidance_result(
        "clicked_link",
        answers={"app_installed": "yes"},
        primary_action="isolate_device_and_scan",
    )

    ids = {step["id"] for step in result["action_steps"]}

    assert GENERAL_STEP_ID in ids
    assert missing_id not in ids
    assert set(MOBILE_STEP_IDS) - {missing_id} <= ids


def test_mobile_simplification_preserves_selected_bank_guidance():
    """Keep banking recovery when generic containment is removed."""
    result = g.get_guidance_result(
        "clicked_link",
        answers={"app_installed": "yes"},
        primary_action="isolate_device_and_scan",
        secondary_actions=["contact_bank_and_block_cards"],
    )

    ids = [step["id"] for step in result["action_steps"]]

    assert ids == [
        "protect_phone_sensitive_use",
        "contact_bank",
        "block_exposed_bank_access",
        "recover_suspected_android_app",
    ]

    assert GENERAL_STEP_ID not in ids