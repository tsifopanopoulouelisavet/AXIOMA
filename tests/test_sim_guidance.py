"""SIM guidance selection checks.

These tests do not assess whether AI recognises SIM fraud.
They check guidance after an action or question topic is proposed.
"""

import pytest

from src import guidance as g


OPERATOR_ACTION = "contact_operator_support"

OPERATOR_STEP_IDS = [
    "stop_operator_code_sharing",
    "contact_operator",
]

SIM_SOURCE = (
    "https://www.kyberturvallisuuskeskus.fi/fi/uutiset/"
    "elektroninen-sim-tarjoaa-uuden-hyokkaysvektorin-rikollisille"
)

CALL_SOURCE = (
    "https://www.traficom.fi/en/everyday-information-security/"
    "scam-calls-how-recognise-scam-and-what-do"
)


@pytest.mark.parametrize("journey", g.JOURNEYS)
def test_operator_guidance_available_while_service_still_works(journey):
    """Signal loss is not required to retrieve selected recovery steps."""
    result = g.get_guidance_result(
        journey,
        answers={
            "code_shared": "yes",
            "signal_lost": "no",
        },
        primary_action=OPERATOR_ACTION,
    )

    assert [
        step["id"] for step in result["action_steps"]
    ] == OPERATOR_STEP_IDS

    assert result["citations"] == [CALL_SOURCE, SIM_SOURCE]

    assert all(
        step["urgent"] is True
        for step in result["action_steps"]
    )

    assert "handoff_completed" not in result


@pytest.mark.parametrize("answer", ["yes", "no", "not_sure"])
def test_recorded_code_answer_is_not_requested_again(answer):
    """Do not repeat the decisive question after a recorded answer."""
    assert g.get_questions(
        "suspicious_call",
        answers={"code_shared": answer},
        relevant_topics=["code_shared"],
    ) == []


def test_esim_question_overrides_general_contact_question():
    """Ask about eSIM activation rather than initiating contact."""
    esim_questions = g.get_questions(
        "breach_notice",
        relevant_topics=["self_initiated"],
    )

    call_questions = g.get_questions(
        "suspicious_call",
        relevant_topics=["self_initiated"],
    )

    assert len(esim_questions) == 1
    assert esim_questions[0]["id"] == "self_initiated"
    assert "eSIM activation or transfer" in esim_questions[0]["text"]
    assert esim_questions[0]["text"] != call_questions[0]["text"]


def test_code_fact_alone_does_not_select_recovery():
    """The selector must not independently classify the incident."""
    result = g.get_guidance_result(
        "suspicious_call",
        answers={
            "code_shared": "yes",
            "signal_lost": "no",
        },
    )

    assert result["action_steps"] == []
    assert result["citations"] == []


def test_selected_operator_steps_precede_secondary_bank_steps():
    """Address the number-transfer action before secondary bank advice."""
    result = g.get_guidance_result(
        "suspicious_call",
        answers={"code_shared": "yes"},
        primary_action=OPERATOR_ACTION,
        secondary_actions=["contact_bank_and_block_cards"],
    )

    ids = [step["id"] for step in result["action_steps"]]

    assert ids == OPERATOR_STEP_IDS + [
        "contact_bank",
        "block_exposed_bank_access",
    ]