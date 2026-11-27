"""Assessment boundary for the DNA hackathon.

The mock below demonstrates integration and is NOT an AI assessment.
The live AI provider adapter must be implemented after provider agreement.
"""

from __future__ import annotations

from email.mime import message
import json
from collections.abc import Mapping
import re
from src.guidance import JOURNEYS, PRIMARY_ACTIONS, QUESTION_TOPICS, RISK_LEVELS
from src.redact import filter_signals, redact_text

URGENCIES = frozenset({"none", "routine", "today", "immediate"})
ESCALATION_TARGETS = frozenset({
    "operator_support_agent", "security_specialist", "business_security_support",
    "human_advisor",
})
_FIELDS = frozenset({
    "journey", "risk_level", "urgency", "primary_action", "secondary_actions",
    "relevant_topics", "explanation", "escalation_required", "escalation_target",
})


class AssessmentError(ValueError):
    """Invalid or incomplete assessment received from the model."""


def validate_assessment(raw) -> dict:
    """Strictly validate one proposed assessment before using guidance."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise AssessmentError("AI did not return valid JSON") from exc
    if not isinstance(raw, Mapping):
        raise AssessmentError("AI result must be a JSON object")
    if set(raw) != _FIELDS:
        raise AssessmentError(f"Assessment fields mismatch: missing={sorted(_FIELDS - set(raw))}, extra={sorted(set(raw) - _FIELDS)}")
    if raw["journey"] not in JOURNEYS:
        raise AssessmentError("Unsupported journey")
    if raw["risk_level"] not in RISK_LEVELS:
        raise AssessmentError("Unsupported risk_level")
    if raw["urgency"] not in URGENCIES:
        raise AssessmentError("Unsupported urgency")
    if raw["primary_action"] not in PRIMARY_ACTIONS:
        raise AssessmentError("Unsupported primary_action")
    secondary = raw["secondary_actions"]
    if not isinstance(secondary, list) or any(a not in PRIMARY_ACTIONS for a in secondary):
        raise AssessmentError("Invalid secondary_actions")
    if raw["primary_action"] in secondary or len(set(secondary)) != len(secondary):
        raise AssessmentError("Duplicate actions")
    if raw["primary_action"] == "no_action_needed" and secondary:
        raise AssessmentError("No-action cannot be combined with other actions")
    if "no_action_needed" in secondary:
        raise AssessmentError("No-action cannot be a secondary action")
    topics = raw["relevant_topics"]
    if not isinstance(topics, list) or any(
        not isinstance(t, str) or t not in QUESTION_TOPICS for t in topics
    ):
        raise AssessmentError("Invalid relevant_topics")
    if len(set(topics)) != len(topics):
        raise AssessmentError("Duplicate question topics")
    if not isinstance(raw["explanation"], str) or not raw["explanation"].strip():
        raise AssessmentError("Missing explanation")
    if type(raw["escalation_required"]) is not bool:
        raise AssessmentError("escalation_required must be boolean")
    target = raw["escalation_target"]
    if raw["escalation_required"]:
        if target not in ESCALATION_TARGETS:
            raise AssessmentError("Missing or invalid escalation_target")
    elif target is not None:
        raise AssessmentError("Escalation target must be null when no escalation is required")
    if raw["primary_action"] == "no_action_needed" and raw["risk_level"] not in {"none", "low"}:
        raise AssessmentError("High-risk incident cannot be marked no-action")
    return dict(raw)


def prepare_permitted_context(case: dict, answers: dict | None = None,
                              newly_granted=()) -> dict:
    """Allowlist case fields, redact text and withhold consent-gated signals.

    Deliberately never sends dev-only ground_truth or simulation facts.
    """
    if not isinstance(case, Mapping):
        raise TypeError("case must be a dictionary")
    answers = {} if answers is None else answers
    if not isinstance(answers, Mapping):
        raise TypeError("answers must be a dictionary")
    if any(key not in QUESTION_TOPICS or not isinstance(value, str)
           or not value.strip() for key, value in answers.items()):
        raise ValueError("answers must contain known topics with nonempty text")
    if case.get("journey") not in JOURNEYS:
        raise ValueError("Invalid or missing journey")
    if not isinstance(case.get("opening_message"), str) or not case["opening_message"].strip():
        raise ValueError("Missing opening_message")
    signals = case.get("signals") or {}
    consent = case.get("consent") or {}
    return {
        "journey": case["journey"],
        "audience": case.get("audience", "consumer"),
        "language": case.get("language", "en"),
        "opening_message": redact_text(case["opening_message"]),
        "answers": {key: redact_text(value) for key, value in answers.items()},
        "signals": filter_signals(signals, consent, newly_granted),
    }


def assess_with_model(case: dict, *, answers=None, newly_granted=(), model_call=None) -> dict:
    """Model adapter: a provider-specific callable must be explicitly supplied.

    model_call receives ONLY approved and redacted context and must return a
    complete assessment dict (or JSON object as text). Model request failures
    propagate to the caller to be handled as unavailable, not as 'safe'.
    """
    if model_call is None:
        raise RuntimeError("No AI provider configured: this is not a live assessment")
    context = prepare_permitted_context(case, answers, newly_granted)

    # First validate the AI model's response.
    assessment = validate_assessment(model_call(context))

    if assessment["journey"] != context["journey"]:
        raise AssessmentError(
            "AI journey does not match the input journey"
        )

    
    # Safety rule: confirmed password entry on a suspicious website.
    if (
        context["journey"] == "clicked_link"
        and context["answers"].get("credentials_entered") == "yes"
    ):
        # Never downgrade an already critical assessment.
        if assessment["risk_level"] != "critical":
            assessment["risk_level"] = "high"

        assessment["urgency"] = "immediate"

        password_action = "change_password_and_enable_mfa"

        # Preserve other urgent protective actions when necessary.
        urgent_actions = {
            "contact_bank_and_block_cards",
            "isolate_device_and_scan",
        }

        if assessment["primary_action"] in urgent_actions:
            assessment["secondary_actions"] = [
                action
                for action in assessment["secondary_actions"]
                if action not in {
                    password_action,
                    "no_action_needed",
                }
            ]
            assessment["secondary_actions"].insert(
                0, password_action
            )
        else:
            assessment["primary_action"] = password_action
            assessment["secondary_actions"] = [
                action
                for action in assessment["secondary_actions"]
                if action not in {
                    password_action,
                    "no_action_needed",
                }
            ]

        # Do not delay urgent protection for more questions.
        assessment["relevant_topics"] = []

        assessment["explanation"] = (
            "The user confirmed entering a password on a "
            "suspicious website. The password may be compromised. "
            "Change it immediately through the legitimate service, "
            "enable multifactor authentication, review account "
            "activity, and change any reused passwords."
        )

    # Safety rule: possible unauthorized eSIM transfer.
    message = context["opening_message"].lower()

    if (
        context["journey"] == "breach_notice"
        and context["answers"].get("self_initiated") == "no"
        and "esim" in message
        and any(phrase in message for phrase in (
            "lost signal", "no signal",
            "lost service", "no service",
            "verkkoyhteys katkesi",
            "verkkoyhteys katosi",
            "ei verkkoa",
            "ingen täckning",
            "tappat täckningen",
            "ingen signal",
            "tappat signalen",
            "nätet fungerar inte"
        ))
    ):
        assessment["risk_level"] = "critical"
        assessment["primary_action"] = "contact_operator_support"
        assessment["secondary_actions"] = []
        assessment["urgency"] = "immediate"
        assessment["escalation_required"] = True
        assessment["escalation_target"] = "operator_support_agent"
        assessment["relevant_topics"] = []
        assessment["explanation"] = (
            "The user did not request the eSIM activation "
            "and has lost mobile service. An unauthorized "
            "SIM transfer is possible. Contact the mobile "
            "operator immediately through official channels."
        )

        if context["language"] == "fi":
            assessment["explanation"] = (
                "Käyttäjä ei pyytänyt eSIM-aktivointia, "
                "ja puhelimen verkkoyhteys on katkennut. "
                "Luvaton SIM-siirto on mahdollinen, mutta sitä "
                "ei ole vahvistettu. Ota välittömästi yhteyttä "
                "operaattoriin virallisen asiakaspalvelukanavan kautta."
            )

        elif context["language"] == "sv":
            assessment["explanation"] = (
                "Användaren har inte begärt eSIM-aktiveringen och "
                "mobilanslutningen fungerar inte. En obehörig "
                "SIM-överföring är möjlig, men inte bekräftad. "
                "Kontakta omedelbart operatören via dess "
                "officiella kundtjänst."
            )

    # Safety rule: verification code shared with a suspicious operator caller.
    if (
        context["journey"] == "suspicious_call"
        and context["answers"].get("code_shared") == "yes"
        and any(term in message for term in (
            "operator", "sim upgrade", "esim", "5g sim",
            "operaattor", "sim-vaihto", "sim-kort",
            "operatör", "simkort"
        ))
        and not any(
            phrase in message
            for phrase in (
                "banking code",
                "bank code",
                "bank verification code",
                "banking verification code",
                "bank's verification code",
                "bank authentication code",
                "banking authentication code",
                "bank transfer code",
                "payment verification code",
                "payment authorization code",
                "payment authorisation code",
                "card payment code",
                "pankki",
                "pankin",
                "verkkopank",
                "bankkod",
                "bankid",
                "bank-id",
            )
        )

    ):
        assessment["risk_level"] = "critical"
        assessment["primary_action"] = "contact_operator_support"
        assessment["secondary_actions"] = []
        assessment["urgency"] = "immediate"
        assessment["escalation_required"] = True
        assessment["escalation_target"] = "operator_support_agent"
        assessment["relevant_topics"] = []
        assessment["explanation"] = (
            "The user confirmed sharing a verification code "
            "with a suspicious caller claiming to represent "
            "their mobile operator. An unauthorized SIM transfer "
            "or account compromise may be possible. "
            "Contact the operator immediately through official channels."
        )

        if context["language"] == "fi":
            assessment["explanation"] = (
                "Käyttäjä on vahvistanut antaneensa vahvistuskoodin "
                "epäilyttävälle soittajalle, joka esiintyi "
                "puhelinoperaattorin edustajana. "
                "Luvaton SIM-siirto tai tilin väärinkäyttö on mahdollista. "
                "Ota välittömästi yhteyttä operaattoriin "
                "virallisen asiakaspalvelukanavan kautta."
            )

        elif context["language"] == "sv":
            assessment["explanation"] = (
                "Användaren har bekräftat att en verifieringskod "
                "lämnades till en misstänkt uppringare som utgav "
                "sig för att representera mobiloperatören. "
                "En obehörig SIM-överföring eller ett intrång "
                "på kontot är möjligt. Kontakta omedelbart "
                "operatören via dess officiella kundtjänst."
            )

    # Validate the final assessment again.
    return validate_assessment(assessment)


def mock_esim_assessment(answers=None) -> dict:
    """FIXED SIM demonstration ONLY. Never use as a general security detector."""
    answers = {} if answers is None else answers
    self_initiated = answers.get("self_initiated")
    base = {
        "journey": "breach_notice",
        "secondary_actions": [],
        "relevant_topics": [],
        "escalation_required": False,
        "escalation_target": None,
    }
    if self_initiated == "yes":
        base.update(
            risk_level="low", urgency="routine",
            primary_action="verify_via_official_channel",
            explanation="The user reports authorising the eSIM change. This does not establish an account takeover; verify the loss of service through the official operator channel if unexpected.",
        )
    elif self_initiated == "no":
        base.update(
            risk_level="critical", urgency="immediate",
            primary_action="contact_operator_support",
            explanation="The user denies ordering the eSIM transfer and reports lost service. An unauthorised transfer is possible, not yet confirmed; seek urgent operator assistance.",
            escalation_required=True, escalation_target="operator_support_agent",
        )
    else:
        base.update(
            risk_level="high", urgency="immediate",
            primary_action="contact_operator_support",
            relevant_topics=["self_initiated"] if self_initiated is None else [],
            explanation="Loss of service together with an unexpected eSIM activation may signal an unauthorised transfer. Ask whether the user requested it and advise conditional urgent operator contact.",
            escalation_required=True, escalation_target="operator_support_agent",
        )

    return validate_assessment(base)

def propose(case_view: dict, answers: dict | None = None) -> dict:
    """Public interface expected by Daniel's app.py.

    This adapter does not generate guidance or claim calibrated confidence.
    It must only receive a consent-filtered case view from the UI.
    """
    from dotenv import load_dotenv
    from src.live_provider import create_model_call

    load_dotenv()
    answers = {} if answers is None else answers

    # Recognize explicit code-sharing facts in the opening message.
    # Do not overwrite an answer the user has already given.
    known_answers = dict(answers)

    if (
        case_view.get("journey") == "suspicious_call"
        and "code_shared" not in known_answers
    ):
        opening = case_view.get("opening_message", "")

        shared = re.search(
            r"\bI\s+(?:gave|shared|sent)\b([^.!?\n]{0,100})\bcode\b",
            opening,
            re.IGNORECASE,
        )
        denied = re.search(
            r"\bI\s+(?:did not|didn't|never)\s+"
            r"(?:give|share|send)\b[^.!?\n]{0,100}\bcode\b",
            opening,
            re.IGNORECASE,
        )

        explicit_shared = (
            shared is not None
            and not re.search(
                r"\b(?:no|not|never|maybe|might)\b",
                shared.group(1),
                re.IGNORECASE,
            )
        )

        if explicit_shared and not denied:
            known_answers["code_shared"] = "yes"
        elif denied and not explicit_shared:
            known_answers["code_shared"] = "no"


    # Recognize explicit Swedish statements about sharing a code.
    # Never overwrite an answer already supplied by the user.
    if (
        case_view.get("journey") == "suspicious_call"
        and case_view.get("language") == "sv"
        and "code_shared" not in known_answers
    ):
        swedish_opening = case_view.get("opening_message", "")

        sv_verb = (
            r"(?:gav|gett|delade|delat|lämnade|lämnat|"
            r"skickade|skickat|läste(?:\s+upp)?|läst(?:\s+upp)?)"
        )
        sv_code = (
            r"(?:kod(?:en)?|verifieringskod(?:en)?|"
            r"bekräftelsekod(?:en)?|engångskod(?:en)?|"
            r"bankkod(?:en)?|sms-?kod(?:en)?)"
        )
        prefix = r"\bjag\s+(?:har\s+)?"

        negative_before = (
            rf"{prefix}(?:inte|aldrig)\s+{sv_verb}\b"
            rf"[^.!?\n]{{0,60}}\b{sv_code}\b"
        )
        negative_after = (
            rf"{prefix}{sv_verb}\b\s+(?:inte|aldrig)\b"
            rf"[^.!?\n]{{0,60}}\b{sv_code}\b"
        )
        positive = (
            rf"{prefix}(?!(?:inte|aldrig)\b){sv_verb}\b"
            rf"(?!\s+(?:inte|aldrig)\b)"
            rf"[^.!?\n]{{0,60}}\b{sv_code}\b"
        )

        is_positive = bool(re.search(
            positive, swedish_opening, re.IGNORECASE
        ))
        is_negative = bool(
            re.search(negative_before, swedish_opening, re.IGNORECASE)
            or re.search(negative_after, swedish_opening, re.IGNORECASE)
        )

        # Conflicting or unclear statements require clarification.
        if is_positive != is_negative:
            known_answers["code_shared"] = (
                "yes" if is_positive else "no"
            )


    assessment = assess_with_model(
        case_view,
        answers=known_answers,
        model_call=create_model_call(),
    )

    # Only request optional signals when specifically relevant and not already
    # granted. An immediate-response case should not be blocked by consent UI.
    consent = case_view.get("consent") or {}
    requires = set(consent.get("requires_consent") or [])
    granted = set(consent.get("pre_granted") or [])
    incident = (case_view.get("opening_message") or "").lower()
    consent_needed = []
    if (
        assessment["urgency"] != "immediate"
        and assessment["journey"] in ("breach_notice", "suspicious_call")
        and any(word in incident for word in ("sim", "esim", "subscription"))
    ):
        for field in ("subscription.recent_events", "subscription.network_status"):
            if field in requires and field not in granted:
                consent_needed.append(field)

    # An answered topic must not be asked again, including "not_sure".
    remaining_topics = [
        topic for topic in assessment["relevant_topics"]
        if topic not in known_answers
    ]

    # Ask the decisive code-sharing question first in SIM-related calls.
    sim_code_request = (
        assessment["journey"] == "suspicious_call"
        and any(term in incident for term in (
            "sim", "esim", "mobile operator", "mobile provider", "5g"
        ))
        and any(term in incident for term in (
            "code", "verification", "otp",
            "vahvistuskood", "tekstiviestikood", "tunnusluk"
        ))
        and any(term in incident for term in (
            "asked", "requested", "wanted",
            "pyysi", "pyydettiin", "pyytää"
        ))
        and not any(term in incident for term in (
            "bank", "banking",
            "pankki", "pankin", "verkkopank"
        ))

    )

    if (
        sim_code_request
        and "code_shared" not in known_answers
        and assessment["urgency"] != "immediate"
    ):
        # Ask only the decisive question at this stage.
        remaining_topics = ["code_shared"]

        # Don't request subscription signals before this question.
        consent_needed = []


    # Supplier bank-detail changes: establish payment status first.
    supplier_bank_change = (
        assessment["journey"] == "smb_incident"
        and any(term in incident for term in (
            "supplier", "vendor", "toimittaj"
        ))
        and any(term in incident for term in (
            "bank", "account", "iban", "invoice",
            "pankkitil", "pankkitiet", "lasku"
        ))
    )

    payment_already_known = bool(re.search(
        r"\b(already paid|already sent|haven't paid|"
        r"have not paid|not yet paid|awaiting approval|"
        r"payment was sent|payment has been made)\b",
        incident,
    ))

    if supplier_bank_change:
        if payment_already_known:
            remaining_topics = [
                topic for topic in remaining_topics
                if topic != "payment_status"
            ]
        elif (
            "payment_status" not in known_answers
            and assessment["urgency"] != "immediate"
        ):
            remaining_topics = ["payment_status"]


    # Avoid website/password/card questions for telephone-only
    # SIM/operator incidents without a reported website interaction.
    telephone_only_sim = (
        assessment["journey"] == "suspicious_call"
        and any(term in incident for term in (
            "sim", "esim", "operator", "operaattor"
        ))
        and not any(term in incident for term in (
            "website", "webpage", "link", "url",
            "browser", "verkkosivu", "linkki"
        ))
    )

    if telephone_only_sim:
        remaining_topics = [
            topic for topic in remaining_topics
            if topic not in (
                "credentials_entered",
                "card_details_entered",
            )
        ]



    return {
        "journey": assessment["journey"],
        "risk_level": assessment["risk_level"],
        "urgency": assessment["urgency"],
        "primary_action": assessment["primary_action"],
        "secondary_actions": assessment["secondary_actions"],
        "escalation_required": assessment["escalation_required"],
        "escalation_target": assessment["escalation_target"],
        "relevant_topics": remaining_topics,
        "consent_needed": consent_needed,
        # The current model schema does not identify which signal paths it
        # actually relied upon. Do not invent that information.
        "signals_used": [],
        "reasoning": assessment["explanation"],

        "uncertainty": {
            "fi": (
                "Tätä automaattista arviota ei ole vahvistettu "
                "riippumattomasti. Arvion luotettavuutta ei ole kalibroitu."
            ),
            "sv": (
                "Den här automatiska bedömningen har inte verifierats "
                "oberoende. Tillförlitligheten är inte kalibrerad."
            ),
        }.get(
            case_view.get("language", "en"),
            "This automated assessment is not independently verified. "
            "Its confidence is not calibrated.",
        ),

        # The UI currently requires a numeric confidence. Zero is used as a
        # sentinel for 'not calibrated', not as a 0% risk probability.
        "confidence": 0.0,
        "ready_for_final": not remaining_topics,
    }
