"""Exact official snapshots and synthetic multilingual disclosure variants."""
import copy
import json
from pathlib import Path

import pytest

import app
import evaluation_runner


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(app, "AI_SERVICE_AVAILABLE", False)


def official(case_id):
    rows = json.loads(Path(__file__).with_name("fixtures").joinpath("official_code_disclosure_cases.json").read_text(encoding="utf-8"))
    return copy.deepcopy(next(row for row in rows if row["case"]["case_id"] == case_id))


@pytest.mark.parametrize("case_id", ["DSA-D-0160", "DSA-D-0247"])
def test_exact_official_disclosure(case_id):
    row = official(case_id)
    answers = {"code_shared": row["scripted_answers"]["code_shared"]} if case_id == "DSA-D-0160" else {}
    result, source = app.evaluate_with_eelis_ai(row["case"], [], answers)
    assert source == "Safety Rules Fallback"
    for key in ("risk_level", "urgency", "primary_action"):
        assert result[key] == row["expected"][key]
    assert result["escalation_required"] is True
    assert result["escalation_target"] == ("operator_support_agent" if case_id == "DSA-D-0160" else "human_advisor")
    assert result["relevant_topics"] == []
    assert result["consent_needed"] == []
    assert result["ready_for_final"] is True


@pytest.mark.parametrize("reply", [
    "Luin koodin hänelle ennen kuin aloin epäillä.", "Annoin tekstiviestikoodin soittajalle.",
    "I gave the verification code to the caller.", "I read the code to the caller.",
    "Jag läste koden för uppringaren.", "Jag gav verifieringskoden till personen.",
    "kyllä", "ja", "yes",
])
def test_affirmative_reply_in_sim_context(reply):
    row = official("DSA-D-0160")
    result, _ = app.evaluate_with_eelis_ai(row["case"], [], {"code_shared": reply})
    assert result["risk_level"] == "critical"
    assert result["primary_action"] == "contact_operator_support"


@pytest.mark.parametrize("reply", [
    "not_sure", "En ole varma, luinko koodin.", "En antanut koodia.",
    "Jag är osäker om jag gav koden.", "Jag gav inte koden.",
    "I did not share the code.", "Maybe I shared the code.",
    "If I gave the code, what should I do?", "He asked me to read the code.",
    "Soittaja pyysi koodia.", "Uppringaren bad om koden.", "",
])
def test_unknown_denial_or_request_is_not_confirmed(reply):
    row = official("DSA-D-0160")
    result, _ = app.evaluate_with_eelis_ai(row["case"], [], {"code_shared": reply} if reply else {})
    assert result["risk_level"] != "critical"
    assert result["primary_action"] != "contact_operator_support"


@pytest.mark.parametrize("message,action", [
    ("I entered my banking verification code on a suspicious website.", "contact_bank_and_block_cards"),
    ("Jag angav bankkoden på en falsk webbplats.", "contact_bank_and_block_cards"),
    ("Syötin pankin vahvistuskoodin epäilyttävälle sivulle.", "contact_bank_and_block_cards"),
    ("A suspicious SIM caller asked for a code. I gave the code to the caller.", "contact_operator_support"),
    ("En SIM-uppringare bad om koden. Jag gav koden till uppringaren.", "contact_operator_support"),
    ("SIM-päivityksen soittaja pyysi koodia. Luin koodin hänelle.", "contact_operator_support"),
])
def test_explicit_opening_disclosure_needs_no_repeat(message, action):
    case = {"journey": "suspicious_call", "opening_message": message, "signals": {}, "consent": {}}
    result, _ = app.evaluate_with_eelis_ai(case, [], {})
    assert result["risk_level"] == "critical"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == action
    assert result["escalation_required"] is True


@pytest.mark.parametrize("message", [
    "A suspicious website asked for my banking verification code.",
    "I did not enter my banking verification code on the suspicious website.",
    "Jag angav inte bankkoden på webbplatsen.",
    "En syöttänyt pankin vahvistuskoodia sivulle.",
    "Maybe I entered my bank code on the suspicious website.",
    "I entered a bank code in my official banking app for my own payment.",
])
def test_bank_request_denial_uncertainty_and_benign_use(message):
    case = {"journey": "clicked_link", "opening_message": message, "signals": {}, "consent": {}}
    result, _ = app.evaluate_with_eelis_ai(case, [], {})
    assert result["primary_action"] != "contact_bank_and_block_cards"
    assert result["risk_level"] != "critical"


def test_banking_context_wins_over_sim_mention():
    case = {"journey": "suspicious_call", "opening_message": "A suspicious SIM caller asked for my banking verification code.", "signals": {}, "consent": {}}
    result, _ = app.evaluate_with_eelis_ai(case, [], {"code_shared": "I gave the code to the caller."})
    assert result["primary_action"] == "contact_bank_and_block_cards"


def test_existing_runner_exact_official_cases():
    records = []
    for case_id in ("DSA-D-0160", "DSA-D-0247"):
        row = official(case_id)
        answers = {"code_shared": row["scripted_answers"]["code_shared"]} if case_id == "DSA-D-0160" else {}
        expected = {key: row["expected"][key] for key in ("risk_level", "urgency", "primary_action")}
        # Bank fallback conservatively escalates although official escalation is optional.
        expected["escalation_required"] = True
        records.append({"case": row["case"], "answers": answers, "expected": expected})
    assert [row["status"] for row in evaluation_runner.evaluate_records(records)] == ["PASS", "PASS"]
