"""Guidance selection for the DNA hackathon prototype.

This module validates configuration and selects guidance.

External guidance, case assessments and prototype limitations
have different evidence types. An official URL does not prove
that a particular incident is safe.

This module does not assess threats, call AI, store user input,
contact support or execute security actions.
"""

import json
import re
from pathlib import Path
from urllib.parse import urlparse


GUIDANCE_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "guidance.json"
)

JOURNEYS = (
    "suspicious_message",
    "clicked_link",
    "suspicious_call",
    "breach_notice",
    "smb_incident",
)

# Internal fallback, not an official dataset journey.
CONFIG_SECTIONS = JOURNEYS + ("unknown",)

QUESTION_TOPICS = (
    "credentials_entered",
    "card_details_entered",
    "code_shared",
    "money_transferred",
    "app_installed",
    "remote_access_given",
    "link_details",
    "call_details",
    "self_initiated",
    "device_behaviour",
    "signal_lost",
    "account_affected",
    "password_reused",
    "business_access",
    "payment_status",
    "user_safety",
    "time_of_event",
    "message_content",
)

PRIMARY_ACTIONS = (
    "no_action_needed",
    "do_not_interact_and_delete",
    "verify_via_official_channel",
    "contact_operator_support",
    "change_password_and_enable_mfa",
    "isolate_device_and_scan",
    "contact_bank_and_block_cards",
    "report_to_authority",
    "escalate_to_human",
    "decline_out_of_scope",
)

RISK_LEVELS = ("none", "low", "medium", "high", "critical")
CONDITION_VALUES = ("yes", "no", "not_sure")

EVIDENCE_TYPES = (
    "external_guidance",
    "case_assessment",
    "prototype_policy",
)

OFFICIAL_HOSTS = {
    "poliisi.fi",
    "www.poliisi.fi",
    "traficom.fi",
    "www.traficom.fi",
    "kyberturvallisuuskeskus.fi",
    "www.kyberturvallisuuskeskus.fi",
}


class GuidanceError(ValueError):
    """Configuration or input validation failed."""


def _section(journey):
    """Use the fallback for an unrecognised journey."""
    if isinstance(journey, str) and journey in JOURNEYS:
        return journey
    return "unknown"


def _require_text(item, field):
    """Require a non-empty text field."""
    value = item.get(field)

    if not isinstance(value, str) or not value.strip():
        raise GuidanceError(f"Missing or invalid field: {field}")


def _validate_answers(answers):
    """Missing information must never silently become 'no'."""
    if not isinstance(answers, dict):
        raise GuidanceError("Answers must be a dictionary.")

    for topic, value in answers.items():
        if topic not in QUESTION_TOPICS:
            raise GuidanceError(f"Unknown answer topic: {topic}")

        if not isinstance(value, str) or not value.strip():
            raise GuidanceError(
                f"Answer for {topic} must be non-empty text."
            )

    return answers


def _parse_condition(condition):
    """Accept only 'always' or topic=yes/no/not_sure."""
    if condition == "always":
        return None

    if not isinstance(condition, str):
        raise GuidanceError("Condition must be text.")

    topic, separator, expected = condition.partition("=")

    if (
        separator != "="
        or topic not in QUESTION_TOPICS
        or expected not in CONDITION_VALUES
    ):
        raise GuidanceError(f"Invalid condition: {condition}")

    # Configuration is never executed as Python code.
    return topic, expected


def _validate_source_url(value):
    """Check the URL format and host, not its factual relevance."""
    if not isinstance(value, str):
        raise GuidanceError("Source URL must be text.")

    try:
        url = urlparse(value)
        valid = (
            url.scheme == "https"
            and url.hostname in OFFICIAL_HOSTS
            and url.username is None
            and url.password is None
            and url.port in (None, 443)
        )
    except ValueError as error:
        raise GuidanceError("Invalid source URL.") from error

    if not valid:
        raise GuidanceError(
            "An allowed official HTTPS source is required."
        )


def _validate_evidence(step):
    """Keep external sources separate from internal conclusions."""
    evidence_type = step.get("evidence_type")

    if evidence_type not in EVIDENCE_TYPES:
        raise GuidanceError(
            f"Invalid evidence type for step: {step['id']}"
        )

    # Explain the source's scope or the internal basis.
    _require_text(step, "basis_note")

    expected_type = {
        "no_action_needed": "case_assessment",
        "decline_out_of_scope": "prototype_policy",
    }.get(step["action"], "external_guidance")

    if evidence_type != expected_type:
        raise GuidanceError(
            f"Action {step['action']} requires "
            f"evidence_type={expected_type}."
        )

    if evidence_type == "external_guidance":
        _require_text(step, "source_title")
        _require_text(step, "source_url")
        _validate_source_url(step["source_url"])

    else:
        # Internal conclusions must not carry misleading citations.
        for field in ("source_url", "source_title"):
            if field not in step or step[field] is not None:
                raise GuidanceError(
                    f"{field} must be null for {evidence_type}."
                )


def load_guidance(path=None):
    """Read and validate configuration and evidence metadata."""
    try:
        with Path(path or GUIDANCE_PATH).open(
            encoding="utf-8-sig"
        ) as file:
            data = json.load(file)
    except (OSError, ValueError) as error:
        raise GuidanceError(
            "Cannot read valid guidance JSON."
        ) from error

    if (
        not isinstance(data, dict)
        or set(data) != set(CONFIG_SECTIONS)
    ):
        raise GuidanceError(
            "Expected five journeys and an internal unknown section."
        )

    definitions = {}
    contact_definitions = {}

    for name, entry in data.items():
        if not isinstance(entry, dict):
            raise GuidanceError(f"Invalid section: {name}")

        for field in ("questions", "steps", "contacts"):
            if not isinstance(entry.get(field), list):
                raise GuidanceError(
                    f"{name}.{field} must be a list."
                )

        seen_topics = set()

        for question in entry["questions"]:
            if not isinstance(question, dict):
                raise GuidanceError(
                    "Each question must be an object."
                )

            _require_text(question, "id")
            _require_text(question, "text")
            topic = question["id"]

            if topic not in QUESTION_TOPICS:
                raise GuidanceError(
                    f"Invalid question topic: {topic}"
                )

            if topic in seen_topics:
                raise GuidanceError(
                    f"Repeated question in {name}: {topic}"
                )

            seen_topics.add(topic)

        for step in entry["steps"]:
            if not isinstance(step, dict):
                raise GuidanceError(
                    "Each action step must be an object."
                )

            for field in ("id", "action", "when", "text"):
                _require_text(step, field)

            if step["action"] not in PRIMARY_ACTIONS:
                raise GuidanceError(
                    f"Unknown action: {step['action']}"
                )

            _parse_condition(step["when"])
            _validate_evidence(step)

            if type(step.get("urgent")) is not bool:
                raise GuidanceError(
                    "Step urgent must be a boolean."
                )

            if type(step.get("priority")) is not int:
                raise GuidanceError(
                    "Step priority must be an integer."
                )

            definition = tuple(
                step[field]
                for field in (
                    "action",
                    "text",
                    "evidence_type",
                    "basis_note",
                    "source_title",
                    "source_url",
                    "urgent",
                    "priority",
                )
            )

            previous = definitions.get(step["id"])

            if previous is not None and previous != definition:
                raise GuidanceError(
                    f"Conflicting step definitions: {step['id']}"
                )

            definitions[step["id"]] = definition

        for contact in entry["contacts"]:
            if not isinstance(contact, dict):
                raise GuidanceError(
                    "Each contact must be an object."
                )

            for field in ("id", "label", "url"):
                _require_text(contact, field)

            _validate_source_url(contact["url"])

            definition = (contact["label"], contact["url"])
            previous = contact_definitions.get(contact["id"])

            if previous is not None and previous != definition:
                raise GuidanceError(
                    f"Conflicting contacts: {contact['id']}"
                )

            contact_definitions[contact["id"]] = definition

    return data


def matches_condition(condition, answers):
    """Match a condition against explicitly supplied answers."""
    _validate_answers(answers)
    parsed = _parse_condition(condition)

    if parsed is None:
        return True

    topic, expected = parsed
    return answers.get(topic) == expected


def get_questions(journey, answers=None, relevant_topics=None):
    """Select at most one relevant, unanswered question."""
    answers = _validate_answers(
        {} if answers is None else answers
    )

    if relevant_topics is None:
        return []

    if not isinstance(relevant_topics, list) or any(
        not isinstance(topic, str)
        or topic not in QUESTION_TOPICS
        for topic in relevant_topics
    ):
        raise GuidanceError(
            "Relevant topics must be a list of valid topic names."
        )

    data = load_guidance()
    available = {}

    for name in dict.fromkeys(("unknown", _section(journey))):
        for question in data[name]["questions"]:
            available[question["id"]] = question

    for topic in relevant_topics:
        if topic not in answers and topic in available:
            return [available[topic]]

    return []


def get_action_steps(
    journey,
    answers,
    primary_action=None,
    secondary_actions=None,
):
    """Select guidance for proposed actions.

    This function does not decide whether an action is justified.
    Conditions refine selected actions; they do not independently
    declare an incident.
    """
    _validate_answers(answers)
    proposed_actions = set()

    if primary_action is not None:
        if (
            not isinstance(primary_action, str)
            or primary_action not in PRIMARY_ACTIONS
        ):
            raise GuidanceError("Invalid primary action.")

        proposed_actions.add(primary_action)

    if secondary_actions is not None:
        if not isinstance(secondary_actions, list) or any(
            not isinstance(action, str)
            or action not in PRIMARY_ACTIONS
            for action in secondary_actions
        ):
            raise GuidanceError("Invalid secondary actions.")

        proposed_actions.update(secondary_actions)

    if (
        "no_action_needed" in proposed_actions
        and len(proposed_actions) > 1
    ):
        raise GuidanceError(
            "No-action advice cannot be combined with other actions."
        )

    data = load_guidance()
    candidates = []

    for name in dict.fromkeys((_section(journey), "unknown")):
        for step in data[name]["steps"]:
            if (
                step["action"] in proposed_actions
                and matches_condition(step["when"], answers)
            ):
                candidates.append(step)

    # Replace generic containment only when both specific mobile
    # steps have actually been selected. A single mobile step
    # is not enough to remove the general fallback.
    selected_ids = {step["id"] for step in candidates}

    mobile_steps = {
        "protect_phone_sensitive_use",
        "recover_suspected_android_app",
    }

    if mobile_steps <= selected_ids:
        candidates = [
            step
            for step in candidates
            if step["id"] != "contain_suspected_infection"
        ]

    candidates.sort(
        key=lambda step: (not step["urgent"], step["priority"])
    )

    result = []
    seen_ids = set()

    for step in candidates:
        if step["id"] not in seen_ids:
            result.append(step)
            seen_ids.add(step["id"])

    return result


def get_contacts(journey):
    """Return support links without claiming a human handoff."""
    data = load_guidance()
    result = []
    seen_ids = set()

    for name in dict.fromkeys((_section(journey), "unknown")):
        for contact in data[name]["contacts"]:
            if contact["id"] not in seen_ids:
                result.append(contact)
                seen_ids.add(contact["id"])

    return result


def get_citations(steps):
    """Return unique URLs for selected external guidance only."""
    if not isinstance(steps, list):
        raise GuidanceError("Steps must be a list.")

    citations = []
    seen_urls = set()

    for step in steps:
        if not isinstance(step, dict):
            raise GuidanceError("Each step must be an object.")

        _require_text(step, "id")
        _require_text(step, "action")
        _validate_evidence(step)

        if step["evidence_type"] == "external_guidance":
            url = step["source_url"]

            if url not in seen_urls:
                citations.append(url)
                seen_urls.add(url)

    return citations


def get_rule_flags(text):
    """Return simple text signals, not a threat verdict."""
    if not isinstance(text, str):
        raise GuidanceError("Incident text must be a string.")

    patterns = {
        "contains_link": r"https?://|\bwww\.",
        "urgent_language": (
            r"\b(urgent|immediately|heti|kiireellinen)\b"
        ),
        "payment_request": (
            r"\b(pay|payment|invoice|transfer|lasku|maksu)\b"
        ),
        "mentions_credentials": (
            r"\b(password|verification code|salasana)\b"
        ),
        "mentions_sim_change": (
            r"\b(esim|sim upgrade|sim transfer|number porting)\b"
        ),
        "mentions_remote_access": (
            r"\b(remote access|remote support|etäyhteys)\b"
        ),
    }

    return [
        label
        for label, pattern in patterns.items()
        if re.search(pattern, text, re.IGNORECASE)
    ]


def get_guidance_result(
    journey,
    answers,
    primary_action=None,
    secondary_actions=None,
    relevant_topics=None,
):
    """Return internal guidance with explicitly separated citations.

    The application must separately provide the incident-specific
    assessment and reasoning, language handling, consent records
    and escalation decisions.

    A configured basis_note describes the template's basis.
    It is not evidence that a specific incident is safe.
    """
    section = _section(journey)

    steps = get_action_steps(
        journey,
        answers,
        primary_action,
        secondary_actions,
    )

    return {
        "journey": section if section in JOURNEYS else None,
        "action_steps": steps,
        "citations": get_citations(steps),
        "contacts": get_contacts(journey),
        "next_questions": get_questions(
            journey,
            answers,
            relevant_topics,
        ),
    }