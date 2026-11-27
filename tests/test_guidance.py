"""Behaviour tests for the DNA guidance component.

No AI API or internet connection is required.
These tests do not measure scam-detection accuracy.
"""

import copy
import json

import pytest

from src import guidance as g


BANK_ACTION = "contact_bank_and_block_cards"

BANK_STEP_IDS = [
    "contact_bank",
    "block_exposed_bank_access",
]

BANK_SOURCE_URLS = [
    (
        "https://www.traficom.fi/en/everyday-information-security/"
        "what-do-if-you-become-victim-scam"
    ),
    (
        "https://www.traficom.fi/en/everyday-information-security/"
        "scam-calls-how-recognise-scam-and-what-do"
    ),
]


def action_ids(journey, answers=None, **kwargs):
    """Return selected step identifiers."""
    steps = g.get_action_steps(
        journey,
        {} if answers is None else answers,
        **kwargs,
    )
    return [step["id"] for step in steps]


def write_configuration(tmp_path, data, name="configuration.json"):
    """Write a temporary configuration for validation tests."""
    path = tmp_path / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_configuration_matches_official_journeys():
    """Use the agreed dataset identifiers."""
    expected = {
        "suspicious_message",
        "clicked_link",
        "suspicious_call",
        "breach_notice",
        "smb_incident",
    }

    assert set(g.JOURNEYS) == expected
    assert set(g.load_guidance()) == expected | {"unknown"}


@pytest.mark.parametrize("journey", g.JOURNEYS)
def test_no_automatic_incident_advice(journey):
    """A journey label alone must not trigger incident instructions."""
    assert g.get_action_steps(journey, {}) == []
    assert g.get_questions(journey) == []


@pytest.mark.parametrize("journey", g.JOURNEYS)
def test_selected_bank_action_available_across_journeys(journey):
    """Changing the journey must not lose a selected action."""
    assert action_ids(
        journey,
        primary_action=BANK_ACTION,
    ) == BANK_STEP_IDS


@pytest.mark.parametrize("action", g.PRIMARY_ACTIONS)
def test_every_supported_action_has_guidance(action):
    """Each supported action must have usable guidance."""
    steps = g.get_action_steps(
        "unknown",
        {},
        primary_action=action,
    )

    assert steps
    assert all(step["action"] == action for step in steps)
    assert all(step["text"].strip() for step in steps)


def test_one_relevant_question_in_proposed_order():
    """Ask only the first relevant unanswered question."""
    questions = g.get_questions(
        "suspicious_call",
        relevant_topics=["money_transferred", "code_shared"],
    )

    assert [q["id"] for q in questions] == ["money_transferred"]


@pytest.mark.parametrize("answer", ["yes", "no", "not_sure"])
def test_answered_questions_are_not_repeated(answer):
    """An uncertain answer is still a recorded answer."""
    questions = g.get_questions(
        "suspicious_call",
        answers={"money_transferred": answer},
        relevant_topics=["money_transferred", "code_shared"],
    )

    assert [q["id"] for q in questions] == ["code_shared"]


def test_no_question_when_relevant_topics_are_answered():
    """Do not invent another question after proposed topics are answered."""
    assert g.get_questions(
        "suspicious_call",
        answers={"money_transferred": "no"},
        relevant_topics=["money_transferred"],
    ) == []


def test_missing_answer_is_not_no():
    """Missing facts must not satisfy a negative condition."""
    assert not g.matches_condition("money_transferred=no", {})

    assert g.matches_condition(
        "money_transferred=no",
        {"money_transferred": "no"},
    )


def test_reported_activity_alone_does_not_prove_an_incident():
    """Payments and installations can also be legitimate activity."""
    assert g.get_action_steps(
        "smb_incident",
        {
            "money_transferred": "yes",
            "app_installed": "yes",
            "remote_access_given": "yes",
        },
    ) == []


def test_no_action_advice_excludes_incident_steps():
    """Selecting no action must not also show recovery steps."""
    assert action_ids(
        "suspicious_message",
        primary_action="no_action_needed",
    ) == ["no_immediate_action"]


def test_contradictory_action_proposals_rejected():
    """Reassurance cannot accompany an incident-response action."""
    with pytest.raises(g.GuidanceError):
        g.get_action_steps(
            "suspicious_message",
            {},
            primary_action="no_action_needed",
            secondary_actions=[BANK_ACTION],
        )


def test_urgent_steps_first_and_duplicates_removed():
    """Both banking steps precede reporting and appear only once."""
    names = action_ids(
        "smb_incident",
        primary_action="report_to_authority",
        secondary_actions=[BANK_ACTION, BANK_ACTION],
    )

    assert names == BANK_STEP_IDS + ["report_suspected_crime"]


def test_unknown_journey_uses_shared_guidance():
    """An unrecognised label must not become an official journey."""
    result = g.get_guidance_result(
        "unexpected_label",
        {},
        primary_action="verify_via_official_channel",
        relevant_topics=["self_initiated"],
    )

    assert result["journey"] is None

    assert [
        step["id"] for step in result["action_steps"]
    ] == ["verify_independently"]

    assert [
        question["id"] for question in result["next_questions"]
    ] == ["self_initiated"]

    assert result["contacts"]


def test_conditions_refine_only_selected_actions(tmp_path, monkeypatch):
    """A matching fact must not independently select an action.

    This temporary fixture tests conditional filtering.
    It does not define the actual banking assessment policy.
    """
    data = copy.deepcopy(g.load_guidance())

    for step in data["unknown"]["steps"]:
        if step["action"] == BANK_ACTION:
            step["when"] = "money_transferred=yes"

    path = write_configuration(tmp_path, data)
    monkeypatch.setattr(g, "GUIDANCE_PATH", path)

    assert action_ids(
        "suspicious_call",
        {"money_transferred": "yes"},
    ) == []

    assert action_ids(
        "suspicious_call",
        {"money_transferred": "yes"},
        primary_action=BANK_ACTION,
    ) == BANK_STEP_IDS

    assert action_ids(
        "suspicious_call",
        {"money_transferred": "no"},
        primary_action=BANK_ACTION,
    ) == []

    assert action_ids(
        "suspicious_call",
        {},
        primary_action=BANK_ACTION,
    ) == []


@pytest.mark.parametrize(
    "answers",
    [
        None,
        {"money_transferred": True},
        {"money_transferred": ""},
        {"money_transferred": "   "},
        {"unknown_topic": "yes"},
    ],
)
def test_invalid_answers_rejected(answers):
    """Reject invalid answers and unknown topic names."""
    with pytest.raises(g.GuidanceError):
        g.get_action_steps("suspicious_call", answers)


@pytest.mark.parametrize(
    "topics",
    [
        "money_transferred",
        ["unknown_topic"],
        [True],
    ],
)
def test_invalid_question_topics_rejected(topics):
    """Question proposals must use the agreed vocabulary."""
    with pytest.raises(g.GuidanceError):
        g.get_questions(
            "suspicious_call",
            relevant_topics=topics,
        )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"primary_action": "invented_action"},
        {"primary_action": True},
        {"secondary_actions": "contact_operator_support"},
        {"secondary_actions": ["invented_action"]},
    ],
)
def test_invalid_actions_rejected(kwargs):
    """Reject unsupported or malformed action proposals."""
    with pytest.raises(g.GuidanceError):
        g.get_action_steps("suspicious_call", {}, **kwargs)


@pytest.mark.parametrize(
    "condition",
    [
        '__import__("os")',
        "money_transferred=maybe",
        "money_transferred=yes=no",
        "unknown_topic=yes",
        None,
    ],
)
def test_invalid_conditions_rejected(condition):
    """Conditions are restricted data, not executable expressions."""
    with pytest.raises(g.GuidanceError):
        g.matches_condition(condition, {})


def test_missing_and_broken_configuration(tmp_path):
    """Missing or unreadable JSON must produce a guidance error."""
    with pytest.raises(g.GuidanceError):
        g.load_guidance(tmp_path / "missing.json")

    path = tmp_path / "broken.json"
    path.write_text("{broken", encoding="utf-8")

    with pytest.raises(g.GuidanceError):
        g.load_guidance(path)


@pytest.mark.parametrize(
    "mutation",
    [
        "source",
        "conflicting_step",
        "question",
        "urgent",
        "priority",
        "section",
    ],
)
def test_malformed_configuration_rejected(tmp_path, mutation):
    """Reject malformed configuration before displaying advice."""
    data = copy.deepcopy(g.load_guidance())
    entry = data["unknown"]

    if mutation == "source":
        step = next(
            item
            for item in entry["steps"]
            if item["evidence_type"] == "external_guidance"
        )
        step["source_url"] = (
            "https://poliisi.fi.evil.example/phishing"
        )

    elif mutation == "conflicting_step":
        duplicate = copy.deepcopy(entry["steps"][0])
        duplicate["text"] = "Conflicting advice"
        entry["steps"].append(duplicate)

    elif mutation == "question":
        entry["questions"][0]["id"] = "invented_topic"

    elif mutation == "urgent":
        entry["steps"][0]["urgent"] = "false"

    elif mutation == "priority":
        entry["steps"][0]["priority"] = True

    else:
        del data["clicked_link"]

    path = write_configuration(tmp_path, data)

    with pytest.raises(g.GuidanceError):
        g.load_guidance(path)


def test_bom_json_and_different_working_directory(tmp_path, monkeypatch):
    """Loading must not depend on the terminal directory."""
    data = g.load_guidance()
    path = tmp_path / "bom.json"

    path.write_text(
        json.dumps(data),
        encoding="utf-8-sig",
    )

    assert g.load_guidance(path) == data

    monkeypatch.chdir(tmp_path)

    assert g.load_guidance() == data

    assert action_ids(
        "suspicious_call",
        primary_action=BANK_ACTION,
    ) == BANK_STEP_IDS


def test_text_flags_are_signals_not_assessment():
    """Keyword matching does not establish a threat or risk level."""
    flags = g.get_rule_flags(
        "Urgent invoice: pay at https://example.invalid "
        "using a password"
    )

    assert {
        "urgent_language",
        "payment_request",
        "contains_link",
        "mentions_credentials",
    } <= set(flags)

    assert g.get_rule_flags("Team lunch tomorrow") == []
    assert "risk_level" not in flags


def test_internal_result_is_not_submission_or_handoff():
    """Guidance does not claim classification or human connection."""
    result = g.get_guidance_result(
        "smb_incident",
        {},
        primary_action="escalate_to_human",
    )

    assert result["action_steps"]
    assert result["contacts"]
    assert "risk_level" not in result
    assert "escalation_required" not in result
    assert "handoff_completed" not in result


@pytest.mark.parametrize(
    "action, expected_type",
    [
        ("no_action_needed", "case_assessment"),
        ("decline_out_of_scope", "prototype_policy"),
    ],
)
def test_internal_statements_have_no_external_citations(
    action,
    expected_type,
):
    """Internal conclusions must not appear authority-backed."""
    result = g.get_guidance_result(
        "unknown",
        {},
        primary_action=action,
    )

    assert result["action_steps"]
    assert result["citations"] == []

    for step in result["action_steps"]:
        assert step["evidence_type"] == expected_type
        assert step["source_url"] is None
        assert step["source_title"] is None
        assert step["basis_note"].strip()


def test_citations_match_selected_external_guidance():
    """Both banking steps must carry their corresponding sources."""
    result = g.get_guidance_result(
        "suspicious_call",
        {},
        primary_action=BANK_ACTION,
    )

    steps = result["action_steps"]

    assert [step["id"] for step in steps] == BANK_STEP_IDS
    assert result["citations"] == BANK_SOURCE_URLS

    for step, expected_url in zip(steps, BANK_SOURCE_URLS):
        assert step["evidence_type"] == "external_guidance"
        assert step["source_title"].strip()
        assert step["basis_note"].strip()
        assert step["source_url"] == expected_url

    contact_urls = {
        contact["url"] for contact in result["contacts"]
    }

    assert not contact_urls.intersection(result["citations"])


def test_repeated_source_is_cited_once():
    """Several selected steps may share one source."""
    source = (
        "https://www.traficom.fi/en/everyday-information-security/"
        "scam-calls-how-recognise-scam-and-what-do"
    )

    result = g.get_guidance_result(
        "suspicious_call",
        {},
        primary_action="do_not_interact_and_delete",
        secondary_actions=["verify_via_official_channel"],
    )

    steps = result["action_steps"]

    assert {step["id"] for step in steps} == {
        "stop_interacting",
        "verify_independently",
    }
    assert all(step["source_url"] == source for step in steps)
    assert result["citations"] == [source]


def test_internal_statement_cannot_acquire_official_citation(tmp_path):
    """Reject an official URL attached to a case assessment."""
    data = copy.deepcopy(g.load_guidance())

    step = next(
        item
        for item in data["unknown"]["steps"]
        if item["action"] == "no_action_needed"
    )

    step["source_title"] = "Misleading authority attribution"
    step["source_url"] = "https://poliisi.fi/en/fraud"

    path = write_configuration(tmp_path, data)

    with pytest.raises(g.GuidanceError):
        g.load_guidance(path)


@pytest.mark.parametrize(
    "field",
    ["source_title", "source_url", "basis_note"],
)
def test_external_guidance_requires_evidence_metadata(tmp_path, field):
    """Reject external advice with incomplete source information."""
    data = copy.deepcopy(g.load_guidance())

    step = next(
        item
        for item in data["unknown"]["steps"]
        if item["id"] == "contact_bank"
    )

    del step[field]

    path = write_configuration(tmp_path, data)

    with pytest.raises(g.GuidanceError):
        g.load_guidance(path)


def test_no_action_cannot_be_relabelled_as_external_guidance(tmp_path):
    """An authority page cannot prove a particular incident safe."""
    data = copy.deepcopy(g.load_guidance())

    step = next(
        item
        for item in data["unknown"]["steps"]
        if item["action"] == "no_action_needed"
    )

    step["evidence_type"] = "external_guidance"
    step["source_title"] = "General security guidance"
    step["source_url"] = "https://poliisi.fi/en/fraud"

    path = write_configuration(tmp_path, data)

    with pytest.raises(g.GuidanceError):
        g.load_guidance(path)