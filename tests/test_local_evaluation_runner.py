"""Real offline fallback execution; all inputs here are synthetic."""

import copy
import json

import pytest

import evaluation_runner as runner


def record():
    return {
        "case": {"case_id": "SYNTHETIC-LOCAL-1", "journey": "suspicious_message",
                 "opening_message": "A suspicious email contains a link.",
                 "signals": {"artifact": {"type": "email"}, "link_check": {"verdict": "malicious"}},
                 "consent": {"requires_consent": [], "pre_granted": []}},
        "answers": {}, "granted": [], "skipped": [],
        "expected": {"risk_level": "high", "urgency": "today",
                     "primary_action": "do_not_interact_and_delete", "escalation_required": False},
    }


def test_actual_fallback_and_comparison_without_network(monkeypatch):
    import urllib.request
    import src.live_provider
    import src.ai_service

    def forbidden(*args, **kwargs):
        pytest.fail("External provider path must not execute")

    monkeypatch.setattr(urllib.request, "urlopen", forbidden)
    monkeypatch.setattr(src.live_provider, "create_model_call", forbidden)
    monkeypatch.setattr(src.ai_service, "propose", forbidden)
    result = runner.evaluate_records([record()])[0]
    assert result["status"] == "PASS"
    assert result["assessment_source"] == "Safety Rules Fallback"
    assert result["assessment"]["risk_level"] == "high"
    assert result["comparisons"]["urgency"]["matches"] is True


def test_real_scripted_credentials_change_actual_result():
    item = record()
    item["answers"] = {"credentials_entered": "yes"}
    result = runner.evaluate_records([item])[0]
    assert result["status"] == "FAIL"
    assert result["assessment"]["primary_action"] == "change_password_and_enable_mfa"
    assert result["assessment"]["urgency"] == "immediate"
    assert result["assessment"]["escalation_required"] is True


@pytest.mark.parametrize("granted,risk", [([], "medium"), (["link_check.verdict"], "high")])
def test_consent_changes_only_permitted_evidence(granted, risk):
    item = record()
    item["case"]["consent"]["requires_consent"] = ["link_check.verdict"]
    item["granted"] = granted
    result = runner.evaluate_records([item])[0]
    assert result["assessment"]["risk_level"] == risk


def test_always_gated_subscription_and_no_mutation():
    item = record()
    item["case"]["signals"]["subscription"] = {"recent_events": ["sensitive"], "network_status": "sensitive"}
    before = copy.deepcopy(item)
    view, *_ = runner.validate_local_case(item)
    assert not view["signals"]["subscription"]
    runner.evaluate_records([item])
    assert item == before


@pytest.mark.parametrize("expected", [{}, {"risk_level": "high"}])
def test_missing_or_partial_expectations_need_review(expected):
    item = record()
    item["expected"] = expected
    assert runner.evaluate_records([item])[0]["status"] == "NEEDS REVIEW"


def test_pending_questions_do_not_pass_even_when_compared_fields_match():
    item = record()
    item["case"]["signals"] = {}
    item["case"]["journey"] = "clicked_link"
    item["expected"] = {"risk_level": "medium", "urgency": "today",
                        "primary_action": "verify_via_official_channel", "escalation_required": False}
    result = runner.evaluate_records([item])[0]
    assert result["status"] == "NEEDS REVIEW"
    assert result["conversation_status"] == "question"
    assert item["answers"] == {}


@pytest.mark.parametrize("invalid", [None, {}, {"case": []}, {"case_id": "missing-fields"}])
def test_invalid_records_are_not_evaluated(invalid):
    assert runner.evaluate_records([invalid])[0]["status"] == "NOT EVALUATED"


@pytest.mark.parametrize("field,value", [
    ("answers", {"invented_topic": "yes"}), ("answers", {"code_shared": ""}),
    ("granted", "subscription.recent_events"), ("expected", {"risk_level": "invented"}),
    ("expected", {"official_score": 100}), ("expected", {"escalation_required": 0}),
])
def test_invalid_answers_consent_and_expectations(field, value):
    item = record()
    item[field] = value
    assert runner.evaluate_records([item])[0]["status"] == "NOT EVALUATED"


def test_hidden_facts_are_rejected_without_leaking_content():
    item = record()
    item["case"]["simulation"] = {"facts": "private sentinel"}
    result = runner.evaluate_records([item])[0]
    assert result["status"] == "NOT EVALUATED"
    assert "private sentinel" not in json.dumps(result)


def test_reproducible_output_and_original_inputs_unchanged(tmp_path):
    source, target = tmp_path / "cases.json", tmp_path / "results.json"
    source.write_text(json.dumps([record()]), encoding="utf-8")
    first = runner.run_local_evaluation(source, target)
    serialized = target.read_bytes()
    assert runner.run_local_evaluation(source, target) == first
    assert target.read_bytes() == serialized
    assert json.loads(source.read_text()) == [record()]


def test_duplicate_identifiers_are_not_silently_evaluated():
    results = runner.evaluate_records([record(), record()])
    assert [row["status"] for row in results] == ["PASS", "NOT EVALUATED"]


def test_flat_existing_fixture_executes_real_assessment():
    results = runner.evaluate_records(runner.load_cases("tests/fixtures/mock_cases.json"))
    assert results[0]["assessment"] is not None
    assert results[0]["status"] == "NEEDS REVIEW"


def test_cli_empty_input_and_missing_file(tmp_path, capsys):
    source, target = tmp_path / "empty.json", tmp_path / "results.json"
    source.write_text("[]", encoding="utf-8")
    assert runner.main(["--input", str(source), "--output", str(target)]) == 0
    assert "nothing evaluated" in capsys.readouterr().out
    assert json.loads(target.read_text()) == []
    assert runner.main(["--input", str(tmp_path / "missing.json"), "--output", str(target)]) == 2


def test_malformed_json_and_same_path_are_rejected(tmp_path):
    source = tmp_path / "bad.json"
    source.write_text("{bad", encoding="utf-8")
    with pytest.raises(ValueError):
        runner.run_local_evaluation(source, tmp_path / "results.json")
    with pytest.raises(ValueError, match="must differ"):
        runner.run_local_evaluation(source, source)
