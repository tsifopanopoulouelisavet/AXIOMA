"""Strict topic contract and Scenario 01; all provider requests are mocked."""
import ast
import copy
import io
import json
from pathlib import Path

import pytest

from src import ai_service as ai, live_provider as provider
from src.guidance import QUESTION_TOPICS
from tests.test_conversation_flow import button, ui


def response(topics):
    return {
        "journey": "suspicious_call", "risk_level": "medium", "urgency": "today",
        "primary_action": "verify_via_official_channel", "secondary_actions": [],
        "relevant_topics": topics, "explanation": "Synthetic SIM call assessment.",
        "escalation_required": False, "escalation_target": None,
    }


def scenario():
    tree = ast.parse(Path("app.py").read_text(encoding="utf-8"))
    assignment = next(node for node in tree.body if isinstance(node, ast.Assign)
                      and any(isinstance(target, ast.Name) and target.id == "SCENARIOS" for target in node.targets))
    return ast.literal_eval(assignment.value)["01"]


def test_prompt_schema_uses_exact_validator_vocabulary():
    prefix = "The relevant_topics field must satisfy this JSON Schema: "
    line = next(line for line in provider._SYSTEM_PROMPT.splitlines() if line.startswith(prefix))
    schema = json.loads(line[len(prefix):])
    assert schema == {"type": "array", "items": {"type": "string", "enum": list(QUESTION_TOPICS)}, "uniqueItems": True}
    assert 'Use [] when no further question is needed' in provider._SYSTEM_PROMPT
    assert 'not question sentences' in provider._SYSTEM_PROMPT


@pytest.mark.parametrize("topics", [[], *[[topic] for topic in QUESTION_TOPICS], ["code_shared", "signal_lost"]])
def test_valid_string_arrays_remain_accepted(topics):
    assert ai.validate_assessment(response(topics))["relevant_topics"] == topics


@pytest.mark.parametrize("topics", [
    None, "code_shared", {}, {"code_shared": True}, True, 1,
    [None], [1], [True], [[]], [{"id": "code_shared"}],
    ["sim_code_shared"], ["subscription.recent_events"], ["contact_operator_support"],
    ["Did you share the code?"], ["kod_delad"], ["CODE_SHARED"], ["code_shared "],
    ["code_shared", "unsupported"],
])
def test_invalid_topics_are_rejected_without_repair(topics):
    with pytest.raises(ai.AssessmentError, match="Invalid relevant_topics"):
        ai.validate_assessment(response(topics))


def test_duplicates_have_separate_rejection():
    with pytest.raises(ai.AssessmentError, match="Duplicate question topics"):
        ai.validate_assessment(response(["code_shared", "code_shared"]))


@pytest.mark.parametrize("invalid", ["code_shared", ["sim_code_shared"], [{"id": "code_shared"}]])
def test_invalid_final_topics_rejected_before_safety_override(invalid):
    with pytest.raises(ai.AssessmentError, match="Invalid relevant_topics"):
        ai.assess_with_model(scenario(), answers={"code_shared": "yes"}, model_call=lambda context: response(invalid))


def test_scenario_01_real_adapter_flow_with_mocked_http(monkeypatch):
    import dotenv
    import app
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *args, **kwargs: False)
    requests = []
    factory = provider.create_model_call

    def http(request, timeout):
        payload = json.loads(request.data)
        context = json.loads(payload["messages"][1]["content"].split("\n", 1)[1])
        requests.append(context)
        topics = [] if "code_shared" in context["answers"] else ["code_shared"]
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": json.dumps(response(topics))}}]}).encode())

    monkeypatch.setattr(provider, "create_model_call", lambda: factory(
        api_key="synthetic-key", model="synthetic-model", base_url="https://provider.invalid/v1", opener=http,
    ))
    actual = app.evaluate_with_eelis_ai
    case = scenario()
    # ui() supplies its own minimal case; replace it with the exact sample on calls.
    def evaluate(ignored_case, granted, answers):
        return actual(copy.deepcopy(case), granted, answers)

    at = ui(monkeypatch, evaluate)
    assert not at.exception
    assert any(item.key == "btn_yes_code_shared" for item in at.button)
    button(at, "Yes →").click().run()
    assert not at.exception
    result, source = at.session_state.assessment_cache["result"]
    assert source == "Eelis AI Model (src/ai_service.py)"
    assert result["risk_level"] == "critical"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == "contact_operator_support"
    assert result["escalation_target"] == "operator_support_agent"
    assert result["relevant_topics"] == []
    assert len(requests) == 2
    assert "recent_events" not in requests[0]["signals"]["subscription"]
    button(at, "Show simulated handoff").click().run()
    assert len(requests) == 2
