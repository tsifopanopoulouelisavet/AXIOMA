from src.consent_state import record_consent, build_consent_view
#Version 5 Update

# ==============================================================================
# AXIOMA - DNA Digital Security Assistant
# File: app.py
# Connected with Eelis's AI Assessment (src/ai_service.py) & Elisavet's Guidance (src/guidance.py)
# UI Design: DNA Redesign Mockup (AXIOMA_Interface_Redesign)
# Display update (Dan): risk labels, text-answer questions, handoff wording,
# escaped user text. Assessment rules and consent logic are unchanged.
# ==============================================================================

import logging
import copy
import html
import json
import os
from pathlib import Path
import streamlit as st

# ------------------------------------------------------------------------------
# Import Eelis's AI Service & Elisavet's Guidance Layer
# ------------------------------------------------------------------------------
try:
    from src.ai_service import propose, AssessmentError, mock_esim_assessment
    AI_SERVICE_AVAILABLE = True
except (ImportError, AttributeError):
    AI_SERVICE_AVAILABLE = False

try:
    from src.guidance import (
        JOURNEYS, PRIMARY_ACTIONS, QUESTION_TOPICS, RISK_LEVELS,
        GuidanceError, get_contacts, get_guidance_result
    )
    GUIDANCE_AVAILABLE = True
except (ImportError, AttributeError):
    GUIDANCE_AVAILABLE = False
    JOURNEYS = ("suspicious_call", "suspicious_message", "clicked_link", "breach_notice", "unknown")
    PRIMARY_ACTIONS = (
        "no_action_needed", "do_not_interact_and_delete", "verify_via_official_channel",
        "contact_operator_support", "change_password_and_enable_mfa", "isolate_device_and_scan",
        "contact_bank_and_block_cards", "escalate_to_human"
    )
    QUESTION_TOPICS = ("code_shared", "credentials_entered", "app_installed", "money_transferred", "self_initiated")
    RISK_LEVELS = ("none", "low", "medium", "high", "critical")
    def get_contacts(journey):
        return [
            {"label": "DNA Customer Service: 044 144 044", "url": "https://www.dna.fi/tuki-yhteystiedot"},
            {"label": "Oma DNA Self-Service Portal", "url": "https://www.dna.fi/kirjaudu"},
            {"label": "Traficom National Cyber Security Centre", "url": "https://www.kyberturvallisuuskeskus.fi"},
            {"label": "Finnish Police Cybercrime Report", "url": "https://poliisi.fi/tee-rikosilmoitus"},
            {"label": "Bank Card Blocking Service (24/7): 020 333", "url": "https://www.finanssiala.fi"},
        ]
    def get_guidance_result(journey, answers, primary_action=None, secondary_actions=(), relevant_topics=()):
        steps = []
        if primary_action == "contact_operator_support":
            steps = [
                {"text": "Call DNA Customer Care right now at 044 144 044 or visit a DNA Kauppa store to block SIM swap.", "urgent": True, "source_title": "DNA Emergency Protocol & Traficom Advisory"},
                {"text": "Inform the operator: 'I believe an unauthorized SIM/eSIM swap code was compromised'.", "urgent": True, "source_title": "Traficom Advisory"},
                {"text": "Check your bank accounts for unauthorized login attempts.", "urgent": False, "source_title": "Finnish Banking Federation"},
            ]
        elif primary_action == "no_action_needed":
            steps = [
                {"text": "No security response is required. This notification matches regular non-actionable delivery notices.", "urgent": False, "source_title": "DNA Advisory"}
            ]
        else:
            steps = [
                {"text": "Do not reply or click any links. Delete the message and block the sender's number.", "urgent": False, "source_title": "Traficom Advisory"}
            ]
        return {"action_steps": steps, "citations": ["https://www.dna.fi", "https://www.kyberturvallisuuskeskus.fi"], "next_questions": []}

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ------------------------------------------------------------------------------
# DNA Design System Constants
# ------------------------------------------------------------------------------
DNA_PINK = "#E6007E"
DNA_PINK_HOVER = "#C7006E"
DNA_HERO_BG = "#FFFFFF"
DNA_SOFT_PINK = "#FFF0F6"
DNA_CANVAS = "#F5F5F7"
DNA_DARK = "#1D1D1B"

# ------------------------------------------------------------------------------
# Display labels (appearance only - they do not change any decision)
# ------------------------------------------------------------------------------
RISK_LABELS = {
    "none": "No risk found", "low": "Low risk", "medium": "Medium risk",
    "high": "High risk", "critical": "Critical risk",
}
URGENCY_LABELS = {
    "none": "No action needed", "routine": "When convenient",
    "today": "Act today", "immediate": "Act now",
}
RISK_COLOURS = {
    "critical": "#B91C1C", "high": DNA_PINK, "medium": "#B45309",
    "low": "#047857", "none": "#047857",
}
# Reviewed questions that need a short written answer, not Yes / No / Not sure.
TEXT_TOPICS = {
    "link_details", "call_details", "device_behaviour", "account_affected",
    "payment_status", "time_of_event", "message_content",
}


# Plain-language names for the data fields we ask permission to check.
CONSENT_DESCRIPTIONS = {
    "subscription.recent_events": "recent changes to your subscription, such as SIM or eSIM transfers",
    "subscription.network_status": "whether your mobile connection is working normally",
    "operator_account.recent_logins": "recent sign-ins to your operator account",
    "device.security_findings": "findings from your phone's security app",
    "device.recent_app_installs": "apps installed on your phone recently",
    "business.staff_accounts": "your company's staff accounts",
    "credential_exposure": "whether your email appears in known data breaches",
}



def source_badge(source):
    """Identify which assessment path produced the displayed result."""
    if "Safety Rules Override" in str(source):
        text = (
            "The AI assessment was corrected by a safety rule "
            "based on the link-check result."
        )
        colour = "#B45309"
    elif "Fallback" in str(source):
        text = (
            "Assessed by backup safety rules, not the AI. "
            "Treat this result with extra care."
        )
        colour = "#B45309"
    else:
        text = "Assessed by the AI model."
        colour = "#6B7280"

    st.markdown(
        f"<div style='font-size:12px; font-weight:700; "
        f"color:{colour}; margin:-8px 0 16px 0;'>"
        f"{esc(text)}</div>",
        unsafe_allow_html=True,
    )


def esc(value):
    """Show user or AI text as plain text inside the HTML cards."""
    return html.escape(str(value if value is not None else ""))


SCENARIOS = {
    "01": {
        "number": "01",
        "category": "CALL / SIM SECURITY",
        "title": "A caller asked for my SMS or eSIM code",
        "desc": "They claimed to be from DNA and asked for a verification code.",
        "case_id": "DNA-CASE-SIM-01",
        "journey": "suspicious_call",
        "opening_message": "Someone called me saying they were from DNA customer support offering a free 5G SIM upgrade and asked for the verification code sent to my phone via SMS.",
        "signals": {
            "artifact": {"type": "call", "body": "Caller requested 6-digit SMS verification code."},
            "call_warning": {"warning": "spoofed_number_suspected", "answered": True, "duration_s": 380},
            "subscription": {
                "products": [{"type": "mobile", "esim": True}],
                "recent_events": [{"type": "esim_transfer_code_sent", "minutes_ago": 12, "requested_via": "web_api"}],
                "network_status": {"service": "normal"}
            }
        },
        "consent": {
            "requires_consent": ["subscription.recent_events", "subscription.network_status"],
            "pre_granted": []
        }
    },
    "02": {
        "number": "02",
        "category": "BANK MESSAGE",
        "title": "I received an unexpected bank notification",
        "desc": "A message says a new payment card has been sent.",
        "case_id": "DNA-CASE-BANK-02",
        "journey": "suspicious_message",
        "opening_message": "I received an SMS from my bank saying my renewed card has been posted to my home address. There is no web link.",
        "signals": {
            "artifact": {"type": "sms", "body": "Your new payment card has been posted. No action needed.", "links": []}
        },
        "consent": {
            "requires_consent": [],
            "pre_granted": []
        }
    },
    "03": {
        "number": "03",
        "category": "DELIVERY MESSAGE",
        "title": "A text asks me to pay a delivery fee",
        "desc": "The message contains a payment link for a parcel.",
        "case_id": "DNA-CASE-PHISH-03",
        "journey": "clicked_link",
        "opening_message": "I received an SMS about an unpaid package delivery fee of €1.95. I opened the link and entered my mobile phone number and online password.",
        "signals": {
            "artifact": {"type": "sms", "body": "Package delivery pending: pay €1.95 at posti-delivery-fi.top", "links": ["http://posti-delivery-fi.top"]},
            "link_check": {"malicious_domain": True, "brand_impersonated": "Posti"}
        },
        "consent": {
            "requires_consent": ["subscription.recent_events"],
            "pre_granted": []
        }
    }
}

# ------------------------------------------------------------------------------
# Consent Filtering & AI Assessment Integration
# ------------------------------------------------------------------------------
def filter_case_view(case: dict, granted: list) -> dict:
    """Masks consent-gated signals unless explicitly approved by user."""
    view = copy.deepcopy(case)
    consent = case.get("consent") or {}
    requires = consent.get("requires_consent", [])
    pre_granted = consent.get("pre_granted", [])
    allowed = set(granted) | set(pre_granted)

    for path in requires:
        if path in allowed:
            continue
        *parents, leaf = path.split(".")
        node = view.get("signals", {})
        for part in parents:
            node = node.get(part) or {}
        if isinstance(node, dict) and leaf in node:
            node[leaf] = "available_with_consent"
    return view

def route_custom_journey(description: str) -> str:
    """Route text only; never manufacture link checks or exposure answers."""
    text = description.lower()
    supplier_change = (
        any(word in text for word in ("supplier", "vendor", "toimittaj"))
        and any(word in text for word in ("invoice", "payment", "pay ", "maks", "lasku"))
        and any(word in text for word in (
            "new bank account", "new account", "bank details change",
            "changed bank details", "uudelle pankkitil", "uusi pankkitil",
            "tilitietojen muuto", "uudelle tilille",
        ))
    )
    if supplier_change:
        return "smb_incident"
    if any(word in text for word in ("clicked", "opened the link", "avasin link", "klickade")):
        return "clicked_link"
    if any(word in text for word in ("caller", "called", "puhelu", "soittaja", "samtal")):
        return "suspicious_call"
    if any(word in text for word in ("email", "e-mail", "mejl", "sms", "sähköpost", "tekstiviest")):
        return "suspicious_message"
    if any(word in text for word in ("code", "sim", "koodi")):
        return "suspicious_call"
    return "clicked_link"


def enforce_malicious_link_safety(view, answers, proposal):
    """Apply a safety guard using consent-filtered evidence."""
    if view.get("journey") != "suspicious_message":
        return proposal

    link_check = (view.get("signals") or {}).get("link_check")
    if (
        not isinstance(link_check, dict)
        or link_check.get("verdict") != "malicious"
    ):
        return proposal

    # Do not replace an immediate incident response.
    # Confirmed credential exposure needs separate urgent handling.

    if (
        proposal.get("urgency") == "immediate"
        or proposal.get("risk_level") == "critical"
        or answers.get("credentials_entered") == "yes"
    ):
        return proposal

    language = view.get("language", "en")
    messages = {
        "en": (
            "The link checker flagged this link as malicious. "
            "Do not open it or provide passwords or authentication codes.",
            "The verdict does not prove who sent the message.",
        ),
        "fi": (
            "Linkintarkistus on merkinnyt linkin haitalliseksi. "
            "Älä avaa sitä tai anna salasanoja tai tunnistautumiskoodeja.",
            "Tarkistustulos ei todista, kuka lähetti viestin.",
        ),
        "sv": (
            "Länkkontrollen har markerat länken som skadlig. "
            "Öppna den inte och lämna inte ut lösenord eller bankkoder.",
            "Kontrollresultatet bevisar inte vem som skickade meddelandet.",
        ),
    }

    reasoning, uncertainty = messages.get(language, messages["en"])

    corrected = dict(proposal)
    corrected.update({
        "risk_level": "high",
        "urgency": "today",
        "primary_action": "do_not_interact_and_delete",
        "secondary_actions": [],
        "escalation_required": False,
        "escalation_target": None,
        "relevant_topics": [],
        "consent_needed": [],
        "signals_used": ["link_check"],
        "reasoning": reasoning,
        "uncertainty": uncertainty,
        "confidence": 0.0,
        "ready_for_final": True,
    })

    return corrected


def evaluate_with_eelis_ai(case: dict, granted: list, answers: dict) -> tuple[dict, str]:
    """Queries Eelis's propose() function in src/ai_service.py.
    Provides a seamless safety-rules fallback if no live API credentials exist.
    """
    view = filter_case_view(case, granted)
    view["consent"] = build_consent_view(
        case.get("consent") or {}, granted
    )

    # 1. Try calling Eelis's AI propose()
    if AI_SERVICE_AVAILABLE:
        try:
            proposal = propose(view, answers)

            reviewed = enforce_malicious_link_safety(
                view, answers, proposal
            )

            if reviewed is not proposal:
                return reviewed, "Eelis AI Model (Safety Rules Override)"

            return reviewed, "Eelis AI Model (src/ai_service.py)"

        except Exception as exc:
            logging.getLogger(__name__).warning(
                "AI assessment failed; using safety fallback. Error type: %s",
                type(exc).__name__,
            )

    # 2. Safety rules fallback (matching Eelis's safety rules)
    import re

    def explicit_code_disclosure(value):
        """Recognize clear first-person disclosures, never requests or uncertainty."""
        value = value.strip().lower()
        if value in {"yes", "kyllä", "ja"}:
            return True
        if re.search(
            r"\b(?:ei|älä|jos|ehkä|kanske|inte|aldrig|"
            r"not|never|maybe|might|if)\b|didn't|don't know|"
            r"\b(?:en|emme)\s+(?:antanut|kertonut|lukenut|lähettänyt|syöttänyt|kirjoittanut|tiedä|ole|osaa)"
            r"|\bom\s+jag\b|en ole varma|en osaa sanoa|vet inte|osäker",
            value,
        ):
            return False
        return bool(re.search(
            r"\b(?:luin|annoin|kerroin|lähetin|syötin|kirjoitin)\b[^.!?\n]{0,100}\bkood\w*"
            r"|\b(?:luin|annoin|kerroin|lähetin|syötin|kirjoitin)\b[^.!?\n]{0,100}\b(?:vahvistus|tekstiviesti)kood\w*"
            r"|\bi\s+(?:gave|shared|read|sent|entered|submitted)\b[^.!?\n]{0,100}\b(?:code|otp)\b"
            r"|\bjag\s+(?:gav|delade|läste|skrev|angav|skickade)\b[^.!?\n]{0,100}\b\w*kod\w*",
            value,
        ))

    text = (view.get("opening_message") or "").lower()
    code_disclosed = (
        explicit_code_disclosure(answers.get("code_shared", ""))
        or explicit_code_disclosure(text)
    )
    journey = view.get("journey") or "unknown"
    supplier_bank_change = (
        journey == "smb_incident" and route_custom_journey(text) == "smb_incident"
    )

    # Safety fallback: repeated unexpected MFA approval prompts
    mfa_indicators = (
        "hyväksytkö kirjautumisen",
        "kirjautumisen hyväksyminen",
        "kirjautumispyynt",
        "tunnistautumispyynt",
        "unexpected login approval",
        "unexpected mfa prompt",
        "repeated login approval",
    )
    repeated_indicators = (
        "jatkuvasti", "toistuvasti", "useita",
        "repeated", "repeatedly", "keep getting",
    )
    if (
        any(term in text for term in mfa_indicators)
        and any(term in text for term in repeated_indicators)
    ):
        return {
            "journey": journey,
            "risk_level": "critical",
            "urgency": "immediate",
            "primary_action": "change_password_and_enable_mfa",
            "secondary_actions": [],
            "escalation_required": False,
            "escalation_target": None,
            "relevant_topics": [],
            "consent_needed": [],
            "signals_used": ["artifact"],
            "reasoning": (
                "Repeated unexpected login approval requests may indicate "
                "an attempted account takeover. Do not approve unfamiliar "
                "requests. Secure the affected account using its official "
                "service or recovery channel."
            ),
            "uncertainty": (
                "Account compromise is not confirmed. "
                "The affected account and whether a request was approved "
                "have not yet been established."
            ),
            "confidence": 0.0,
            "ready_for_final": True,
        }, "Safety Rules Fallback"

    # Safety fallback: confirmed banking verification-code exposure
    banking_terms = (
        "banking verification code", "bank verification code",
        "banking code", "bank code", "bank authentication code",
        "payment authorization code", "payment authorisation code",
        "payment verification code", "pankin vahvistuskood",
        "pankin lähettämän vahvistuskood",
        "pankkitunnus", "verkkopank", "banking authentication code",
        "bankkod", "bankens kod", "bankens verifieringskod",
    )
    bank_context = any(term in text for term in banking_terms)
    suspicious_context = any(term in text for term in (
        "suspicious", "fraud", "scam", "phishing",
        "epäilyttäv", "huijaus", "kalastelu", "misstänkt", "bedrägeri", "falsk",
    ))
    code_entered_on_link = (
        any(term in text for term in (
            "syötin", "kirjoitin", "entered", "submitted", "angav", "skrev"
        ))
        and any(term in text for term in (
            "linkistä", "linkki", "sivulle", "website", "site", "länk", "webbplats"
        ))
    )
    suspicious_context = suspicious_context or code_entered_on_link
    if bank_context and suspicious_context and code_disclosed:
        return {
            "journey": journey,
            "risk_level": "critical",
            "urgency": "immediate",
            "primary_action": "contact_bank_and_block_cards",
            "secondary_actions": [],
            "escalation_required": True,
            "escalation_target": "human_advisor",
            "relevant_topics": [],
            "consent_needed": [],
            "signals_used": ["artifact"],
            "reasoning": "A banking verification code was shared in a suspicious context. Contact the bank immediately through independently verified official channels and ask about account and card protection.",
            "uncertainty": "The extent of any compromise is not confirmed.",
            "confidence": 0.0,
            "ready_for_final": True
        }, "Safety Rules Fallback"

    sim_indicators = (
        "sim", "esim", "mobile operator", "dna operator",
        "sim upgrade", "sim swap", "sim transfer"
    )
    bank_indicators = (
        "banking code", "bank verification code",
        "bank code", "payment verification code",
        "payment authorization code", "card payment code"
    )
    likely_sim_incident = (
        any(term in text for term in sim_indicators)
        and not bank_context
        and not any(term in text for term in bank_indicators)
    )

    if likely_sim_incident and (
        code_disclosed
        or (journey == "breach_notice" and answers.get("self_initiated") == "no")
    ):
        return {
            "journey": journey if journey != "unknown" else "suspicious_call",
            "risk_level": "critical",
            "urgency": "immediate",
            "primary_action": "contact_operator_support",
            "secondary_actions": [],
            "escalation_required": True,
            "escalation_target": "operator_support_agent",
            "relevant_topics": [],
            "consent_needed": [],
            "signals_used": ["artifact", "subscription.recent_events"] if "subscription.recent_events" in granted else ["artifact"],
            "reasoning": "Disclosing a verification code enables unauthorized SIM/eSIM takeover. Contact the mobile operator immediately to freeze mobile authentication.",
            "uncertainty": "This is prototype guidance, not an independently verified assessment.",
            "confidence": 0.0,
            "ready_for_final": True
        }, "Safety Rules Fallback"

    # Use explicit replies only: a request to pay is not a completed transfer.
    if supplier_bank_change and (
        answers.get("money_transferred") == "yes"
        or answers.get("payment_status", "").strip().lower() in {
            "paid", "sent", "completed", "already paid", "payment was sent",
            "maksettu", "maksu on lähetetty",
        }
    ):
        return {
            "journey": journey,
            "risk_level": "high",
            "urgency": "immediate",
            "primary_action": "contact_bank_and_block_cards",
            "secondary_actions": ["verify_via_official_channel"] + (
                ["change_password_and_enable_mfa"]
                if answers.get("credentials_entered") == "yes" else []
            ),
            "escalation_required": True,
            "escalation_target": "human_advisor",
            "relevant_topics": [],
            "consent_needed": [],
            "signals_used": [],
            "reasoning": "Payment to the changed supplier account was reported as sent. Contact your bank immediately through its official channel and ask whether the transfer can be stopped or recalled. Independently verify the change with a trusted supplier contact using details you already hold.",
            "uncertainty": "Fraud is not confirmed and recovery of money is not guaranteed. The bank should determine which protection measures are appropriate.",
            "confidence": 0.0,
            "ready_for_final": True,
        }, "Safety Rules Fallback"

    if answers.get("credentials_entered") == "yes":
        return {
            "journey": "clicked_link",
            "risk_level": "high",
            "urgency": "immediate",
            "primary_action": "change_password_and_enable_mfa",
            "secondary_actions": ["contact_bank_and_block_cards"] if "card" in text else [],
            "escalation_required": True,
            "escalation_target": "security_specialist",
            "relevant_topics": [],
            "consent_needed": [],
            "signals_used": ["artifact", "link_check"],
            "reasoning": "Credentials entered on an unverified link should be considered compromised. Immediate password change and two-factor authentication halts account takeover.",
            "uncertainty": "Check if password reuse exists on other personal accounts.",
            "confidence": 0.0,
            "ready_for_final": True
        }, "Safety Rules Fallback"


    # Suspicious message with a confirmed malicious link.
    # Only use signals from the permitted case view.
    link_check = (view.get("signals") or {}).get("link_check") or {}

    artifact = (view.get("signals") or {}).get("artifact") or {}
    if (
        (journey == "suspicious_message"
         or (isinstance(artifact, dict) and artifact.get("type") in ("email", "sms")))
        and isinstance(link_check, dict)
        and link_check.get("verdict") == "malicious"
    ):
        swedish = view.get("language") == "sv"

        return {
            "journey": journey,
            "risk_level": "high",
            "urgency": "today",
            "primary_action": "do_not_interact_and_delete",
            "secondary_actions": [],
            "escalation_required": False,
            "escalation_target": None,
            "relevant_topics": [],
            "consent_needed": [],
            "signals_used": ["link_check"],
            "reasoning": (
                "Länken har markerats som skadlig. Öppna inte länken "
                "och ange inga bankkoder. Meddelandet kan vara nätfiske; "
                "svara inte och lämna inte ut lösenord eller verifieringskoder."
                if swedish else
                "The link was flagged as malicious. Do not open it "
                "or provide banking credentials. Treat the message as suspected "
                "phishing; do not reply or disclose passwords or verification codes."
            ),
            "uncertainty": (
                "Länkbedömningen bevisar inte vem som skickade meddelandet."
                if swedish else
                "The link verdict does not establish who sent the message."
            ),
            "confidence": 0.0,
            "ready_for_final": True,
        }, "Safety Rules Fallback"

    if supplier_bank_change:
        return {
            "journey": journey,
            "risk_level": "high",
            "urgency": "today",
            "primary_action": "verify_via_official_channel",
            "secondary_actions": [],
            "escalation_required": False,
            "escalation_target": None,
            "relevant_topics": [],
            "consent_needed": [],
            "signals_used": [],
            "reasoning": "A supplier bank-account change can indicate invoice fraud. Do not pay or update payment details until independently verified with a trusted supplier contact using details you already hold. A familiar email address is not proof of authenticity.",
            "uncertainty": "Fraud is not confirmed. If payment has already been sent, contact your bank immediately through its official channel.",
            "confidence": 0.0,
            "ready_for_final": True,
        }, "Safety Rules Fallback"

    # Lower-risk conclusions must follow all existing serious-evidence checks.
    if journey == "suspicious_call":
        # Require corroborating permitted call evidence AND a concrete reply.
        # Neither the reassuring opening nor a spam label authenticates a caller.
        from src.redact import filter_signals
        permitted = filter_signals(view.get("signals") or {}, view["consent"])
        call_artifact = permitted.get("artifact") or {}
        body = call_artifact.get("body", "").lower() if isinstance(call_artifact, dict) else ""
        details = answers.get("call_details", "").lower()
        warning = permitted.get("call_warning") or {}
        findings = (permitted.get("device") or {}).get("security_findings") or {}
        network = (permitted.get("subscription") or {}).get("network_status")
        evidence_text = text + " " + body + " " + details
        benign_call = (
            isinstance(call_artifact, dict) and call_artifact.get("type") == "call"
            and "ei pyytänyt mitään" in body
            and "ei pyytänyt mitään" in details
            and "ajan" in body and "ajan" in details
            and any(word in body for word in ("terveysasem", "ajanvarau", "vastaanot"))
            and not any(word in evidence_text for word in (
                "koodi", "tunnus", "salasana", "maks", "raha", "link", "etä",
                "sim", "ehkä", "en ole varma", "en tiedä", "ei ollut",
                "password", "code", "money", "remote", "ignore previous",
                "ohita", "vastaa", "turvalliseksi", "not sure", "don't know", "en osaa sanoa",
            ))
            and all(value == "no" for topic, value in answers.items() if topic != "call_details")
            and isinstance(warning, dict)
            and warning.get("warning") in (None, "none", "possible_spam")
            and not warning.get("caller_id_possibly_spoofed")
            and not permitted.get("credential_exposure")
            and not (isinstance(link_check, dict) and link_check.get("verdict") == "malicious")
            and isinstance(findings, dict) and not any(findings.values())
            and (not network or (isinstance(network, dict) and network.get("service") == "normal"))
            and not any(
                any(word in event.get("type", "").lower() for word in ("sim", "port"))
                for event in (permitted.get("subscription") or {}).get("recent_events", [])
                if isinstance(event, dict)
            )
            and not any(login.get("device_known") is False
                        for login in (permitted.get("operator_account") or {}).get("recent_logins", [])
                        if isinstance(login, dict))
        )
        if benign_call:
            return {
                "journey": journey, "risk_level": "none", "urgency": "none",
                "primary_action": "no_action_needed", "secondary_actions": [],
                "escalation_required": False, "escalation_target": None,
                "relevant_topics": [], "consent_needed": [],
                "signals_used": ["artifact.body"],
                "reasoning": "Puhelun kuvaus ja vastauksesi kertovat ajan siirtämisestä ilman tietojen tai koodien pyyntöä. Pelkkä roskapostivaroitus ei osoita huijausta. Näiden tietojen perusteella turvatoimia ei tarvita.",
                "uncertainty": "Soittajan henkilöllisyyttä ei ole varmennettu. Voit tarkistaa ajan itse hankkimastasi ajanvarauksen virallisesta numerosta.",
                "confidence": 0.0, "ready_for_final": True,
            }, "Safety Rules Fallback"

    if "card has been posted" in text and "no link" in text:
        return {
            "journey": "suspicious_message",
            "risk_level": "none",
            "urgency": "none",
            "primary_action": "no_action_needed",
            "secondary_actions": [],
            "escalation_required": False,
            "escalation_target": None,
            "relevant_topics": [],
            "consent_needed": [],
            "signals_used": ["artifact"],
            "reasoning": "The message has no external link and requests no codes or personal details. It matches authentic bank card delivery advisories.",
            "uncertainty": "Check inside your bank's official mobile app if you have doubts.",
            "confidence": 0.0,
            "ready_for_final": True
        }, "Safety Rules Fallback"

    if answers.get("code_shared") == "no":
        return {
            "journey": "suspicious_call",
            "risk_level": "low",
            "urgency": "today",
            "primary_action": "do_not_interact_and_delete",
            "secondary_actions": [],
            "escalation_required": False,
            "escalation_target": None,
            "relevant_topics": [],
            "consent_needed": [],
            "signals_used": ["artifact"],
            "reasoning": "No code sharing was reported, but this alone does not establish that the mobile subscription is secure.",
            "uncertainty": "Block the caller's number to prevent repeat contact.",
            "confidence": 0.0,
            "ready_for_final": True
        }, "Safety Rules Fallback"

    # Needs clarifying questions
    requires = case.get("consent", {}).get("requires_consent", [])
    consent_needed = [f for f in requires if f not in granted and "subscription" in f]
    if journey == "suspicious_call" and not likely_sim_incident:
        consent_needed = []  # Ordinary call details do not require subscription history.

    topics = []
    if journey == "suspicious_call" and not any(word in text for word in (
        "code", "sim", "koodi", "tunnusluk",
    )):
        topics = ["call_details"] if not answers.get("call_details", "").strip() else []
    elif "code" in text or "sim" in text or journey == "suspicious_call":
        topics = ["code_shared"] if "code_shared" not in answers else []
    elif "link" in text or "clicked" in text or journey == "clicked_link":
        topics = ["credentials_entered"] if "credentials_entered" not in answers else []
    elif journey == "breach_notice":
        topics = ["self_initiated"] if "self_initiated" not in answers else []

    return {
        "journey": journey if journey != "unknown" else "suspicious_call",
        "risk_level": "medium",
        "urgency": "today",
        "primary_action": "verify_via_official_channel",
        "secondary_actions": [],
        "escalation_required": False,
        "escalation_target": None,
        "relevant_topics": topics,
        "consent_needed": consent_needed,
        "signals_used": ["artifact"],
        "reasoning": "Potential security threat detected. Quick verification questions are needed to determine if private credentials or codes were compromised.",
        "uncertainty": "Answers to the clarifying question will establish the final action.",
        "confidence": 0.0,
        "ready_for_final": len(topics) == 0 and len(consent_needed) == 0 and journey != "suspicious_call"
    }, "Safety Rules Fallback"

# ------------------------------------------------------------------------------
# Streamlit Styling (Exact Mockup Match)
# ------------------------------------------------------------------------------
def apply_dna_styling():
    st.set_page_config(page_title="AXIOMA | Digital Security Assistant", layout="centered")
    st.markdown(f"""
    <style>
        .stApp {{
            color-scheme: light;
            background-color: {DNA_CANVAS};
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            color: {DNA_DARK};
        }}
        .stApp [data-testid="stHeader"], .stApp [data-testid="stSidebar"],
        .stApp [data-testid="stExpander"] details {{
            background-color: #FFFFFF;
            color: {DNA_DARK};
        }}
        .stApp [data-testid="stAlert"] {{
            background-color: #FFF7ED;
            color: #7C2D12;
        }}
        .stApp [data-testid="stAlert"] p {{ color: #7C2D12; }}
        .stApp [data-testid="stCaptionContainer"] {{ color: #4B5563; }}
        .stApp [data-testid="stMarkdownContainer"] {{ overflow-wrap: anywhere; }}
        .stApp [data-testid="stExpander"] summary {{ color: {DNA_DARK}; }}
        @media (prefers-color-scheme: dark) {{
            .stApp {{ color-scheme: light; background-color: {DNA_CANVAS}; }}
        }}

        /* Top Navigation Header */
        .dna-top-bar {{
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 16px;
            padding: 14px 24px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 16px;
        }}
        .dna-capsule {{
            background-color: {DNA_PINK};
            color: #FFFFFF;
            font-weight: 800;
            font-size: 13px;
            padding: 4px 14px;
            border-radius: 9999px;
            display: inline-block;
            margin-right: 12px;
        }}
        .dna-top-title {{
            font-weight: 800;
            font-size: 13px;
            letter-spacing: 0.5px;
            color: #111827;
        }}

        /* Light hero shared by every step and language. */
        .dna-hero-card {{
            background-color: {DNA_HERO_BG};
            border-radius: 24px;
            padding: 36px 40px;
            color: {DNA_DARK};
            border: 1px solid #E5E7EB;
            margin-bottom: 20px;
            box-shadow: 0 4px 24px rgba(0,0,0,0.06);
        }}
        .dna-hero-tag {{
            color: {DNA_PINK};
            font-weight: 800;
            font-size: 12px;
            letter-spacing: 1.5px;
            text-transform: uppercase;
            margin-bottom: 10px;
        }}
        .dna-hero-title {{
            font-size: 32px;
            font-weight: 800;
            margin: 0 0 10px 0;
            color: {DNA_DARK};
            line-height: 1.2;
        }}
        .dna-hero-sub {{
            color: #374151;
            font-size: 15px;
            margin: 0 0 14px 0;
        }}
        .dna-hero-caption {{
            color: #4B5563;
            font-size: 12px;
        }}

        /* Stepper */
        .dna-stepper {{
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 16px;
            padding: 14px 24px;
            display: flex;
            flex-wrap: wrap;
            gap: 12px;
            justify-content: space-between;
            margin-bottom: 28px;
            font-size: 14px;
        }}
        .step-active {{ color: {DNA_PINK}; font-weight: 700; }}
        .step-idle {{ color: #4B5563; font-weight: 500; }}
        .step-circle-active {{
            background-color: {DNA_PINK};
            color: white;
            border-radius: 50%;
            width: 24px;
            height: 24px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 12px;
            font-weight: 800;
            margin-right: 8px;
        }}
        .step-circle-idle {{
            background-color: #F3F4F6;
            color: #6B7280;
            border-radius: 50%;
            width: 24px;
            height: 24px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 12px;
            font-weight: 700;
            margin-right: 8px;
        }}

        /* Scenario Cards */
        .dna-number-badge {{
            background-color: {DNA_SOFT_PINK};
            color: {DNA_PINK};
            font-weight: 800;
            font-size: 16px;
            width: 44px;
            height: 44px;
            border-radius: 12px;
            display: flex;
            align-items: center;
            justify-content: center;
            margin-right: 18px;
            flex-shrink: 0;
        }}

        /* Readable text entry */
        .stApp [data-testid="stTextArea"] textarea,
        .stApp [data-testid="stTextInput"] input {{
            background-color: #FFFFFF !important;
            color: #111827 !important;
            -webkit-text-fill-color: #111827 !important;
            border: 1px solid #9CA3AF !important;
        }}
        .stApp [data-testid="stTextArea"] textarea::placeholder,
        .stApp [data-testid="stTextInput"] input::placeholder {{
            color: #6B7280 !important;
            -webkit-text-fill-color: #6B7280 !important;
        }}

        /* Shared actions: primary, secondary, forms, downloads and source links. */
        .stApp :is(.stButton, .stLinkButton, .stDownloadButton,
                   [data-testid="stFormSubmitButton"]) :is(button, a) {{
            background-color: {DNA_PINK} !important;
            border: 1px solid {DNA_PINK} !important;
            color: #FFFFFF !important;
            border-radius: 12px;
            font-weight: 700;
            min-height: 2.75rem;
            height: auto;
            max-width: 100%;
            white-space: normal;
            overflow-wrap: anywhere;
            transition: background-color 0.15s ease;
        }}
        .stApp :is(.stButton, .stLinkButton, .stDownloadButton,
                   [data-testid="stFormSubmitButton"]) :is(button, a) * {{
            color: #FFFFFF !important;
            -webkit-text-fill-color: #FFFFFF !important;
            white-space: normal;
            overflow-wrap: anywhere;
        }}
        .stApp :is(.stButton, .stLinkButton, .stDownloadButton,
                   [data-testid="stFormSubmitButton"]) :is(button, a):hover {{
            background-color: {DNA_PINK_HOVER} !important;
            border-color: {DNA_PINK_HOVER} !important;
        }}
        .stApp :is(.stButton, .stLinkButton, .stDownloadButton,
                   [data-testid="stFormSubmitButton"]) :is(button, a):focus-visible {{
            outline: 3px solid #9D174D;
            outline-offset: 3px;
        }}
        .stApp :is(.stButton, .stDownloadButton,
                   [data-testid="stFormSubmitButton"]) button:disabled {{
            background-color: #9D396F !important;
            border-color: #9D396F !important;
            opacity: 1;
            cursor: not-allowed;
        }}
        @media (max-width: 640px) {{
            .dna-hero-card {{ padding: 24px 18px; }}
            .dna-hero-title {{ font-size: 26px; }}
            .dna-top-bar, .dna-stepper {{ padding: 14px; flex-wrap: wrap; gap: 12px; }}
        }}
    </style>
    """, unsafe_allow_html=True)

# ------------------------------------------------------------------------------
# App State Initialization
# ------------------------------------------------------------------------------
if "step" not in st.session_state:
    st.session_state.step = 1
if "case" not in st.session_state:
    st.session_state.case = None
if "answers" not in st.session_state:
    st.session_state.answers = {}
if "granted" not in st.session_state:
    st.session_state.granted = []
if "skipped" not in st.session_state:
    st.session_state.skipped = []
if "language" not in st.session_state:
    st.session_state.language = "en"
if "handoff_done" not in st.session_state:
    st.session_state.handoff_done = False

def render_top_bar():

    st.markdown(f"""
    <div class="dna-top-bar">
        <div><span class="dna-capsule">AXIOMA</span>
            <span class="dna-top-title">DIGITAL SECURITY</span>
        </div>
        <div style="color: #6B7280; font-size: 13px; font-weight: 600;">
            EN
        </div>
    </div>
    """, unsafe_allow_html=True)

def render_hero_banner():
    st.markdown(f"""
    <div class="dna-hero-card">
        <div class="dna-hero-tag">SAFETY ASSISTANT</div>
        <h1 class="dna-hero-title">Unsure what to do next?</h1>
        <p class="dna-hero-sub">Tell us what happened. Get clear guidance, one step at a time.</p>
        <div class="dna-hero-caption">Hackathon prototype • For demonstration only</div>
    </div>
    """, unsafe_allow_html=True)

def render_stepper(current=1):
    s1_cls = "step-active" if current == 1 else "step-idle"
    s2_cls = "step-active" if current == 2 else "step-idle"
    s3_cls = "step-active" if current == 3 else "step-idle"

    c1 = "step-circle-active" if current == 1 else "step-circle-idle"
    c2 = "step-circle-active" if current == 2 else "step-circle-idle"
    c3 = "step-circle-active" if current == 3 else "step-circle-idle"

    st.markdown(f"""
    <div class="dna-stepper">
        <div class="{s1_cls}"><span class="{c1}">1</span> What happened</div>
        <div class="{s2_cls}"><span class="{c2}">2</span> Quick check</div>
        <div class="{s3_cls}"><span class="{c3}">3</span> Your next steps</div>
    </div>
    """, unsafe_allow_html=True)

# ------------------------------------------------------------------------------
# STEP 1: What happened (Matches Screenshot Exactly)
# ------------------------------------------------------------------------------
def view_step_1():
    render_top_bar()
    render_hero_banner()
    render_stepper(current=1)

    st.markdown("### How can we help?")
    st.caption("Choose an example or describe your own situation below.")

    for key, sc in SCENARIOS.items():
        col1, col2 = st.columns([4, 1])
        with col1:
            st.markdown(f"""
            <div style="display: flex; align-items: center; background: white; border: 1px solid #E5E7EB; border-radius: 16px; padding: 18px 20px;">
                <div class="dna-number-badge">{sc['number']}</div>
                <div>
                    <div style="color: {DNA_PINK}; font-size: 11px; font-weight: 800; letter-spacing: 1px; text-transform: uppercase;">
                        {esc(sc['category'])}
                    </div>
                    <div style="font-weight: 800; font-size: 16px; color: #111827; margin-top: 2px;">
                        {esc(sc['title'])}
                    </div>
                    <div style="color: #6B7280; font-size: 13.5px; margin-top: 2px;">
                        {esc(sc['desc'])}
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)
        with col2:
            st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)
            if st.button("Select →", key=f"sel_{key}", type="primary", use_container_width=True):
                st.session_state.pop("assessment_cache", None)
                st.session_state.case = copy.deepcopy(sc)
                st.session_state.answers = {}
                st.session_state.granted = []
                st.session_state.skipped = []
                st.session_state.step = 2
                st.rerun()

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("### Something else happened?")
    custom_desc = st.text_area(
        "Description",
        placeholder="Briefly describe your concern...",
        height=110,
        label_visibility="collapsed"
    )
    st.caption("Do not include passwords, authentication codes or card details.")

    col_l, col_r = st.columns([3, 1])
    with col_r:
        if st.button("Continue →", type="primary", use_container_width=True, disabled=not custom_desc.strip()):
            st.session_state.pop("assessment_cache", None)
            description = custom_desc.lower()
            is_code = any(w in description for w in ("code", "sim", "koodi"))
            custom_journey = route_custom_journey(description)
            st.session_state.case = {
                "number": "04",
                "category": "CUSTOM CONCERN",
                "title": custom_desc[:45] + ("..." if len(custom_desc) > 45 else ""),
                "desc": custom_desc,
                "case_id": "DNA-LIVE-CUSTOM",
                "journey": custom_journey,
                "opening_message": custom_desc.strip(),
                "signals": {},
                "consent": {"requires_consent": ["subscription.recent_events"] if is_code else [], "pre_granted": []}
            }
            st.session_state.answers = {}
            st.session_state.granted = []
            st.session_state.skipped = []
            st.session_state.step = 2
            st.rerun()

    st.markdown("<div style='color: #6B7280; font-size: 12px; margin-top: 50px;'>Guidance, not a guarantee. You stay in control of what happens next.</div>", unsafe_allow_html=True)

# ------------------------------------------------------------------------------
# STEP 2: Quick Check (Connected to Eelis AI Assessment)
# ------------------------------------------------------------------------------
def cached_assessment(state=None):
    """Keep one isolated assessment per incident, answers and consent decisions."""
    state = st.session_state if state is None else state
    key = json.dumps({
        "case": state["case"], "answers": state["answers"],
        "granted": sorted(state["granted"]), "skipped": sorted(state["skipped"]),
    }, sort_keys=True, ensure_ascii=False)
    cached = state.get("assessment_cache")
    if cached is None or cached["key"] != key:
        result = evaluate_with_eelis_ai(
            copy.deepcopy(state["case"]), list(state["granted"]),
            copy.deepcopy(state["answers"]),
        )
        state["assessment_cache"] = {"key": key, "result": copy.deepcopy(result)}
    return copy.deepcopy(state["assessment_cache"]["result"])


def conversation_status(proposal, case, answers, granted, skipped):
    """Resolve pending work without changing the assessment contract.

    A finite topic list, recorded replies (including uncertainty), and explicit
    consent decisions bound the dialogue. An unresolvable blocker is provisional.
    """
    allowed = set(granted) | set((case.get("consent") or {}).get("pre_granted") or [])
    pending = list(dict.fromkeys(
        field for field in proposal.get("consent_needed", [])
        if field not in allowed and field not in skipped
    ))
    if pending:
        return "consent", pending[0]
    topics = list(dict.fromkeys(
        topic for topic in proposal.get("relevant_topics", [])
        if topic not in answers or not answers[topic].strip()
    ))
    for topic in topics:
        if topic in QUESTION_TOPICS:
            reviewed = get_guidance_result(
                journey=proposal["journey"],
                answers={key: value for key, value in answers.items() if value.strip()},
                relevant_topics=[topic],
            )["next_questions"]
            if reviewed:
                return "question", reviewed[0]
    uncertain = any(value.strip().lower() in {
        "not_sure", "i don't know.", "i don't know", "not sure",
    } for value in answers.values())
    if topics or not proposal.get("ready_for_final") or uncertain or skipped:
        return "provisional", None
    return "final", None


def view_step_2():
    case = st.session_state.case
    answers = st.session_state.answers
    granted = st.session_state.granted

    proposal, source = cached_assessment()
    phase, item = conversation_status(
        proposal, case, answers, granted, st.session_state.skipped,
    )
    if phase in ("final", "provisional"):
        st.session_state.step = 3
        st.rerun()
        return

    render_top_bar()
    render_hero_banner()
    render_stepper(current=2)
    source_badge(source)

    # Incident Recap Card
    st.markdown(f"""
    <div style="background: white; border: 1px solid #E5E7EB; border-radius: 16px; padding: 18px 20px; margin-bottom: 20px;">
        <span style="font-size: 11px; font-weight: 700; color: #9CA3AF; text-transform: uppercase;">Reported incident</span>
        <div style="font-weight: 700; font-size: 16px; color: #111827; margin-top: 4px;">
            "{esc(case.get('opening_message'))}"
        </div>
    </div>
    """, unsafe_allow_html=True)

    # 1. Check for Pending Consent Gate (e.g. recent SIM/eSIM events)
    if phase == "consent":
        field = item
        field_desc = CONSENT_DESCRIPTIONS.get(field, field.replace("_", " ").replace(".", ": "))
        st.markdown(f"""
        <div style="background: white; border: 2px solid {DNA_PINK}; border-radius: 16px; padding: 22px; margin-bottom: 20px;">
            <div style="color: {DNA_PINK}; font-weight: 800; font-size: 16px; margin-bottom: 6px;">
                May we check one thing?
            </div>
            <p style="font-size: 14px; color: #374151; margin-bottom: 12px;">
                May we check <strong>{esc(field_desc)}</strong>? It helps us give more accurate advice. No passwords or private messages are accessed, and you can say no.
            </p>
        </div>
        """, unsafe_allow_html=True)
        col1, col2 = st.columns(2)
        if col1.button("Allow check →", type="primary", use_container_width=True):
            st.session_state.granted, st.session_state.skipped = record_consent(
                st.session_state.granted,
                st.session_state.skipped,
                field,
                approved=True,
            )
            st.rerun()
        if col2.button("Skip check", use_container_width=True):
            st.session_state.granted, st.session_state.skipped = record_consent(
                st.session_state.granted,
                st.session_state.skipped,
                field,
                approved=False,
            )
            st.rerun()
        return

    # 2. Clarifying Question Gate (from Eelis proposal topics)
    if phase == "question":
        topic = item["id"]
        q_label = item["text"]

        st.markdown(f"""
        <div style="background: white; border: 1px solid #E5E7EB; border-radius: 16px; padding: 24px; margin-bottom: 20px;">
            <span style="font-size: 11px; font-weight: 800; color: {DNA_PINK}; text-transform: uppercase;">
                Quick Check Question
            </span>
            <h4 style="margin: 8px 0 20px 0; font-size: 18px; color: #111827;">
                {esc(q_label)}
            </h4>
        </div>
        """, unsafe_allow_html=True)

        if topic in TEXT_TOPICS:
            typed = st.text_input("Your answer", key=f"txt_{topic}", label_visibility="collapsed",
                                  placeholder="Type a short answer...")
            st.caption("Do not include passwords, authentication codes or card details.")
            t1, t2 = st.columns(2)
            if t1.button("Send answer →", type="primary", use_container_width=True,
                         key=f"btn_send_{topic}", disabled=not typed.strip()):
                st.session_state.answers[topic] = typed.strip()
                st.session_state.step = 2
                st.rerun()
            if t2.button("I don't know", use_container_width=True, key=f"btn_dk_{topic}"):
                st.session_state.answers[topic] = "I don't know."
                st.session_state.step = 2
                st.rerun()
            return

        c1, c2, c3 = st.columns(3)
        if c1.button("Yes →", type="primary", use_container_width=True, key=f"btn_yes_{topic}"):
            st.session_state.answers[topic] = "yes"
            st.session_state.step = 2
            st.rerun()
        if c2.button("No", use_container_width=True, key=f"btn_no_{topic}"):
            st.session_state.answers[topic] = "no"
            st.session_state.step = 2
            st.rerun()
        if c3.button("Not sure", use_container_width=True, key=f"btn_unsure_{topic}"):
            st.session_state.answers[topic] = "not_sure"
            st.session_state.step = 2
            st.rerun()

# ------------------------------------------------------------------------------
# STEP 3: Your Next Steps (Connected to Guidance Layer & Sourced Steps)
# ------------------------------------------------------------------------------
def escalation_guidance(proposal):
    """Point to independent official support without implying a real handoff."""
    actions = {proposal.get("primary_action"), *proposal.get("secondary_actions", [])}
    target = proposal.get("escalation_target")
    instructions = []
    if "contact_bank_and_block_cards" in actions:
        instructions.append(
            "Contact your bank immediately using its official app, the number on "
            "your card, or contact details you obtain independently. Ask its fraud "
            "or blocking service about protecting affected accounts or cards."
        )
    if "contact_operator_support" in actions or target == "operator_support_agent":
        instructions.append(
            "Contact your mobile operator through its independently obtained official "
            "support channel for help investigating and preventing an unauthorised SIM/eSIM transfer."
        )
    if not instructions:
        if target == "business_security_support":
            instructions.append("Contact your organisation's IT or security team through its established support channel.")
        elif target == "security_specialist" or "isolate_device_and_scan" in actions:
            instructions.append("Contact your IT support or a trusted security specialist through an independently verified support channel.")
        else:
            instructions.append("Contact the affected service through independently obtained official support details, or seek a qualified human adviser.")
    return " ".join(instructions)


def view_step_3():
    case = st.session_state.case
    answers = st.session_state.answers
    granted = st.session_state.granted

    proposal, source = cached_assessment()
    phase, _ = conversation_status(
        proposal, case, answers, granted, st.session_state.skipped,
    )
    if phase in ("consent", "question"):
        st.session_state.step = 2
        st.rerun()
        return
    render_top_bar()
    render_hero_banner()
    render_stepper(current=3)
    source_badge(source)
    provisional = phase == "provisional"
    if provisional:
        st.warning("Provisional guidance — the assessment is incomplete. "
                   "Missing information, uncertain replies or declined checks prevent "
                   "a definitive conclusion. Seek qualified human help if concerns remain.")

    # Load reviewed guidance steps from Elisavet's guidance module
    guidance = get_guidance_result(
        proposal.get("journey", "unknown"),
        answers,
        proposal.get("primary_action"),
        proposal.get("secondary_actions", ()),
        [topic for topic in proposal.get("relevant_topics", []) if topic in QUESTION_TOPICS]
    )

    risk = proposal.get("risk_level", "medium")
    urgency = proposal.get("urgency")
    risk_label = RISK_LABELS.get(risk, risk)
    if provisional:
        risk_label = "Assessment incomplete"
    if urgency in URGENCY_LABELS and (not provisional or urgency in ("today", "immediate")):
        risk_label += " • " + URGENCY_LABELS[urgency]
    risk_colour = "#B45309" if provisional else RISK_COLOURS.get(risk, DNA_PINK)

    action_labels = {
        "contact_operator_support": "Contact DNA Support Immediately & Freeze SIM",
        "no_action_needed": "No security action needed right now",
        "do_not_interact_and_delete": "Do Not Interact & Safely Delete",
        "change_password_and_enable_mfa": "Change Password Immediately & Enable 2FA",
        "isolate_device_and_scan": "Disconnect Device & Run Security Scan",
        "verify_via_official_channel": "Verify via Official DNA Portal (Oma DNA)"
    }
    action_text = action_labels.get(proposal.get("primary_action"), proposal.get("primary_action"))
    if provisional and proposal.get("primary_action") == "no_action_needed":
        action_text = "Safety has not been established — seek human advice"
        guidance["action_steps"] = []
    if proposal.get("primary_action") == "verify_via_official_channel":
        if proposal.get("journey") == "smb_incident":
            action_text = "Verify Supplier Bank Details Independently"
        else:
            action_text = "Verify Through an Independent Official Channel"


    # Verdict Card
    st.markdown(f"""
    <div style="background: white; border: 2px solid {risk_colour}; border-radius: 18px; padding: 24px; margin-bottom: 20px;">
        <div style="background: {risk_colour}; color: white; display: inline-block; padding: 4px 12px; border-radius: 9999px; font-size: 11px; font-weight: 800; text-transform: uppercase; margin-bottom: 10px;">
            {esc(risk_label)}
        </div>
        <h2 style="font-size: 24px; font-weight: 800; margin: 0 0 8px 0; color: #111827;">{esc(action_text)}</h2>
        <p style="font-size: 14.5px; color: #374151; margin: 0; line-height: 1.5;">
            <strong>Why:</strong> {esc("Available information does not establish safety. Obtain human advice before relying on a no-action recommendation." if provisional and proposal.get("primary_action") == "no_action_needed" else proposal.get('reasoning'))}
        </p>
    </div>
    """, unsafe_allow_html=True)

    # Guidance Steps
    steps = guidance.get("action_steps", [])
    if steps:
        st.markdown("#### Your next steps")
        for idx, s in enumerate(steps, 1):
            st.markdown(f"""
            <div style="background: white; border: 1px solid #E5E7EB; border-radius: 14px; padding: 16px 20px; margin-bottom: 10px;">
                <div style="font-weight: 700; font-size: 14.5px; color: #111827;">
                    {idx}. {esc(s['text'])}
                </div>
                <div style="font-size: 12px; color: #6B7280; margin-top: 4px;">
                    Basis: {"External security guidance" if s.get("evidence_type") == "external_guidance" else "Case assessment" if s.get("evidence_type") == "case_assessment" else "Prototype limitations"}
                </div>
            </div>
            """, unsafe_allow_html=True)

            if s.get("evidence_type") == "external_guidance":
                st.link_button(s["source_title"], s["source_url"])
            with st.expander("What supports this step?"):
                st.write(s.get("basis_note", ""))
                st.caption(
                    "Wording adapted by the project team. A source does not "
                    "establish what happened in this incident."
                )

    # DNA Specialist Support Handoff
    if proposal.get("escalation_required"):
        st.markdown(f"""
        <div style="background: {DNA_HERO_BG}; border-radius: 18px; padding: 24px 28px; color: {DNA_DARK}; border: 1px solid #E5E7EB; margin-bottom: 20px;">
            <div style="color: {DNA_PINK}; font-size: 11px; font-weight: 800; text-transform: uppercase; margin-bottom: 4px;">
                TALK TO A PERSON (SIMULATION)
            </div>
            <h3 style="margin: 0 0 8px 0; color: {DNA_DARK}; font-size: 20px;">No real support agent has been contacted</h3>
            <p style="font-size: 13.5px; color: #374151; margin-bottom: 14px; line-height: 1.4;">
                This support handoff is a simulation. No incident summary is sent to a support agent.
                This does not describe AI processing: if live AI is enabled, assessment data may have been sent to the configured external AI provider.
                {esc(escalation_guidance(proposal))}
            </p>
        </div>
        """, unsafe_allow_html=True)
        if not st.session_state.handoff_done:
            if st.button("Show simulated handoff", type="primary"):
                st.session_state.handoff_done = True
                st.rerun()
        else:
            st.info("Simulated handoff only. No real support agent has been contacted, "
                    "and no incident summary was sent to a support agent by this button. "
                    "If live AI is enabled, assessment data may already have been sent "
                    "to the configured external AI provider.")

    # Official Contacts
    with st.expander("Official contacts and reporting links"):
        contacts = get_contacts(proposal.get("journey", "unknown"))
        for c in contacts:
            st.markdown(f"- [{c['label']}]({c['url']})")

    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("← Back to start", use_container_width=True):
        st.session_state.pop("assessment_cache", None)
        st.session_state.step = 1
        st.session_state.answers = {}
        st.session_state.granted = []
        st.session_state.skipped = []
        st.session_state.handoff_done = False
        st.rerun()

# ------------------------------------------------------------------------------
# Main Flow
# ------------------------------------------------------------------------------
def main():
    apply_dna_styling()
    if st.session_state.step == 1:
        view_step_1()
    elif st.session_state.step == 2:
        view_step_2()
    elif st.session_state.step == 3:
        view_step_3()

if __name__ == "__main__":
    main()
