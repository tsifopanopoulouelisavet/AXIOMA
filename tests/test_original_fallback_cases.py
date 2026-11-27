"""Exact historical incident snapshots; labels and replies stay outside evidence."""
import copy
import json
from pathlib import Path

import pytest

import app
import evaluation_runner
from src.guidance import get_guidance_result


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(app, "AI_SERVICE_AVAILABLE", False)


def fixture(case_id):
    records = json.loads(Path(__file__).with_name("fixtures").joinpath("official_fallback_cases.json").read_text(encoding="utf-8"))
    return copy.deepcopy(next(row for row in records if row["case"]["case_id"] == case_id))


def assess(case, answers=None, granted=()):
    return app.evaluate_with_eelis_ai(case, list(granted), answers or {})[0]


def test_original_call_requires_details_then_recognizes_corroborated_benign_call():
    row = fixture("DSA-D-0009")
    first = assess(row["case"])
    assert first["relevant_topics"] == ["call_details"]
    assert first["consent_needed"] == []
    assert first["ready_for_final"] is False
    result = assess(row["case"], row["scripted_answers"])
    for field, expected in row["expected"].items():
        assert result[field] == expected
    assert result["escalation_required"] is False
    assert result["ready_for_final"] is True


@pytest.mark.parametrize("reply", [None, "", "En ole varma. En osaa sanoa.", "Hän pyysi pankin vahvistuskoodia."])
def test_missing_uncertain_or_conflicting_call_reply_is_not_safe(reply):
    row = fixture("DSA-D-0009")
    answers = {} if reply is None else {"call_details": reply}
    assert assess(row["case"], answers)["primary_action"] != "no_action_needed"


@pytest.mark.parametrize("mutation", ["absent", "gated", "malicious", "spoofed", "exposure", "sim", "network"])
def test_call_needs_permitted_nonconflicting_evidence(mutation):
    row = fixture("DSA-D-0009")
    case = row["case"]
    if mutation == "absent":
        case["signals"] = {}
    elif mutation == "gated":
        case["consent"]["requires_consent"].append("artifact.body")
    elif mutation == "malicious":
        case["signals"]["artifact"]["body"] += " Avaa linkki ja anna salasana."
    elif mutation == "spoofed":
        case["signals"]["call_warning"]["caller_id_possibly_spoofed"] = True
    elif mutation == "exposure":
        row["scripted_answers"]["credentials_entered"] = "yes"
    elif mutation == "sim":
        case["signals"]["subscription"]["recent_events"] = [{"type": "esim_transfer"}]
        case["consent"]["pre_granted"].append("subscription.recent_events")
    else:
        case["signals"]["subscription"]["network_status"] = {"service": "no_service"}
    assert assess(case, row["scripted_answers"])["primary_action"] != "no_action_needed"


def test_call_body_can_be_used_only_after_consent():
    row = fixture("DSA-D-0009")
    row["case"]["consent"]["requires_consent"].append("artifact.body")
    assert assess(row["case"], row["scripted_answers"], ["artifact.body"])["risk_level"] == "none"


def test_original_supplier_snapshot_and_unpaid_script():
    row = fixture("DSA-D-0018")
    assert app.route_custom_journey(row["case"]["opening_message"]) == "smb_incident"
    for answers in ({}, row["scripted_answers"]):
        result = assess(row["case"], answers)
        assert result["journey"] == "smb_incident"
        for field, expected in row["expected"].items():
            assert result[field] == expected
        steps = get_guidance_result(result["journey"], answers, result["primary_action"])["action_steps"]
        assert steps[0]["id"] == "verify_supplier_bank_change"
        assert "do not pay" in steps[0]["text"]


def test_original_supplier_completed_payment_still_requires_bank():
    row = fixture("DSA-D-0018")
    result = assess(row["case"], {"money_transferred": "yes"})
    assert result["primary_action"] == "contact_bank_and_block_cards"
    assert result["urgency"] == "immediate"
    assert result["escalation_required"] is True


@pytest.mark.parametrize("text", [
    "Siirsin valokuvani uudelle tilille.",
    "Toimittaja siirsi kirjautumiseni uudelle tilille.",
    "Maksoin oman säästöni uudelle tilille.",
    "Toimittaja lähetti laskun vanhalle tilille.",
])
def test_account_phrase_requires_supplier_payment_change_context(text):
    assert app.route_custom_journey(text) != "smb_incident"


def test_existing_runner_uses_corrected_original_snapshots():
    records = []
    for case_id in ("DSA-D-0009", "DSA-D-0018"):
        row = fixture(case_id)
        records.append({"case": row["case"], "answers": row["scripted_answers"],
                        "expected": dict(row["expected"], escalation_required=False)})
    assert [result["status"] for result in evaluation_runner.evaluate_records(records)] == ["PASS", "PASS"]
