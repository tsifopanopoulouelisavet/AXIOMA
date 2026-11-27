"""Offline scenario regressions; synthetic variants are not official fixtures."""

import pytest

import app
from src.guidance import get_guidance_result


BENIGN_CALL = (
    "Sain puhelun joka oli merkitty epäilyttäväksi, mutta se oli ihan "
    "asiallinen. Pitääkö huolestua?"
)
SUPPLIER = (
    "Saamme sähköpostin tutun toimittajamme osoitteesta. Viestissä pyydetään "
    "maksamaan lasku uudelle pankkitilille. Emme ole vielä vahvistaneet "
    "tilitietojen muutosta."
)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(app, "AI_SERVICE_AVAILABLE", False)


def assess(text, journey, answers=None, signals=None, consent=None, granted=(), language="fi"):
    return app.evaluate_with_eelis_ai(
        {"opening_message": text, "journey": journey, "language": language,
         "signals": signals or {}, "consent": consent or {}},
        list(granted), answers or {},
    )[0]


@pytest.mark.parametrize("answers", [
    {}, {"code_shared": "not_sure"}, {"code_shared": "no"},
    {"code_shared": "no", "credentials_entered": "no",
     "remote_access_given": "no", "money_transferred": "no"},
])
def test_apparently_benign_call_is_not_proven_safe(answers):
    result = assess(BENIGN_CALL, "suspicious_call", answers)
    assert result["risk_level"] != "none"
    assert result["primary_action"] != "no_action_needed"
    if not answers:
        assert result["relevant_topics"]
        assert result["ready_for_final"] is False


@pytest.mark.parametrize("suffix,answers,signals", [
    (" Soittaja pyysi vahvistuskoodia.", {}, {}),
    ("", {"code_shared": "yes"}, {}),
    ("", {"credentials_entered": "yes"}, {}),
    ("", {"remote_access_given": "yes"}, {}),
    ("", {"money_transferred": "yes"}, {}),
    ("", {"code_shared": "not_sure"}, {}),
    ("", {}, {"link_check": {"verdict": "malicious"}}),
    ("", {}, {"device": {"security_findings": ["malware"]}}),
])
def test_benign_wording_never_overrides_warning_signs(suffix, answers, signals):
    result = assess(BENIGN_CALL + suffix, "suspicious_call", answers, signals)
    assert result["primary_action"] != "no_action_needed"


def test_benign_phrase_alone_is_not_proof():
    assert assess("Puhelu oli ihan asiallinen.", "suspicious_call")["primary_action"] != "no_action_needed"


@pytest.mark.parametrize("replacement", ["ei ollut ihan asiallinen", "ehkä ihan asiallinen"])
def test_negated_or_uncertain_benign_description(replacement):
    text = BENIGN_CALL.replace("ihan asiallinen", replacement)
    assert assess(text, "suspicious_call")["primary_action"] != "no_action_needed"


def test_original_supplier_request_and_guidance():
    result = assess(SUPPLIER, "smb_incident")
    assert (result["risk_level"], result["urgency"], result["primary_action"]) == (
        "high", "today", "verify_via_official_channel",
    )
    guidance = get_guidance_result(result["journey"], {}, result["primary_action"])
    assert guidance["action_steps"][0]["id"] == "verify_supplier_bank_change"
    assert "number you already hold" in guidance["action_steps"][0]["text"]


def test_ordinary_supplier_invoice_is_not_bank_change():
    result = assess("Toimittaja lähetti tavallisen laskun sovitulle pankkitilille.", "smb_incident")
    assert result["risk_level"] != "high"


def test_supplier_request_does_not_suppress_credentials():
    result = assess(SUPPLIER, "smb_incident", {"credentials_entered": "yes"})
    assert result["primary_action"] == "change_password_and_enable_mfa"
    assert result["urgency"] == "immediate"


def test_synthetic_swedish_email_with_misrouted_journey():
    # The full DSA-D-0242 input is unavailable: do not invent an official fixture.
    result = assess(
        "Jag fick ett mejl om skatteåterbäring med en länk.", "suspicious_call",
        signals={"artifact": {"type": "email"}, "link_check": {"verdict": "malicious"}},
        language="sv",
    )
    assert (result["risk_level"], result["urgency"], result["primary_action"]) == (
        "high", "today", "do_not_interact_and_delete",
    )
    assert result["journey"] == "suspicious_call"
    guidance = get_guidance_result(result["journey"], {}, result["primary_action"])
    assert "stop_interacting" in {step["id"] for step in guidance["action_steps"]}
    assert "nätfiske" in result["reasoning"]
    assert "Öppna inte länken" in result["reasoning"]


def test_message_type_must_also_be_permitted():
    result = assess(
        "An incident was reported.", "suspicious_call",
        signals={"artifact": {"type": "email"}, "link_check": {"verdict": "malicious"}},
        consent={"requires_consent": ["artifact.type"]},
    )
    assert result["risk_level"] != "high"


@pytest.mark.parametrize("granted,expected", [([], "medium"), (["link_check.verdict"], "high")])
def test_malicious_verdict_respects_consent(granted, expected):
    result = assess(
        "A message contains a link.", "suspicious_message",
        signals={"link_check": {"verdict": "malicious"}},
        consent={"requires_consent": ["link_check.verdict"]}, granted=granted,
    )
    assert result["risk_level"] == expected


def test_missing_verdict_is_not_invented():
    assert assess("Jag fick ett mejl med en länk.", "suspicious_message")["risk_level"] != "high"


@pytest.mark.parametrize("journey", ["suspicious_message", "suspicious_call", "clicked_link"])
def test_malicious_email_preserves_assessment_journey(journey):
    result = assess(
        "A message contains a link.", journey,
        signals={"artifact": {"type": "email"}, "link_check": {"verdict": "malicious"}},
    )
    assert result["journey"] == journey
    assert result["primary_action"] == "do_not_interact_and_delete"


@pytest.mark.parametrize("answers", [
    {"money_transferred": "yes"}, {"payment_status": "sent"},
    {"payment_status": "maksettu"},
    {"money_transferred": "yes", "credentials_entered": "yes"},
])
def test_completed_supplier_payment_prioritizes_bank_recovery(answers):
    result = assess(SUPPLIER, "smb_incident", answers)
    assert result["journey"] == "smb_incident"
    assert result["risk_level"] == "high"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == "contact_bank_and_block_cards"
    assert result["escalation_required"] is True
    assert result["escalation_target"] == "human_advisor"
    assert "verify_via_official_channel" in result["secondary_actions"]
    if answers.get("credentials_entered") == "yes":
        assert "change_password_and_enable_mfa" in result["secondary_actions"]
    guidance = get_guidance_result(
        result["journey"], answers, result["primary_action"], result["secondary_actions"],
    )
    ids = {step["id"] for step in guidance["action_steps"]}
    assert {"contact_bank", "verify_supplier_bank_change"} <= ids
    assert "a trusted" in result["reasoning"]
    assert "atrusted" not in result["reasoning"]


@pytest.mark.parametrize("answers", [
    {}, {"money_transferred": "no"}, {"money_transferred": "not_sure"},
    {"payment_status": "not sent"}, {"payment_status": "not sure"},
    {"payment_status": "awaiting approval"},
])
def test_supplier_payment_is_never_invented(answers):
    result = assess(SUPPLIER, "smb_incident", answers)
    assert result["primary_action"] == "verify_via_official_channel"
    assert result["urgency"] == "today"
    assert result["escalation_required"] is False


@pytest.mark.parametrize("text,expected", [
    (BENIGN_CALL, "suspicious_call"),
    (SUPPLIER, "smb_incident"),
    ("Jag fick ett mejl om skatteåterbäring med en länk.", "suspicious_message"),
    ("I clicked a link and entered my password.", "clicked_link"),
])
def test_custom_routing(text, expected):
    assert app.route_custom_journey(text) == expected
