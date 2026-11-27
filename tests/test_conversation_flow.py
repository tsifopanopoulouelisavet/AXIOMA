"""Offline conversation and Streamlit rerun regressions."""

import copy

import pytest
from streamlit.testing.v1 import AppTest

import app


def proposal(**updates):
    result = {
        "journey": "suspicious_call", "risk_level": "high", "urgency": "today",
        "primary_action": "verify_via_official_channel", "secondary_actions": [],
        "escalation_required": True, "escalation_target": "human_advisor",
        "relevant_topics": [], "consent_needed": [], "signals_used": [],
        "reasoning": "Synthetic assessment", "uncertainty": "Not independently verified",
        "confidence": 0.0, "ready_for_final": True,
    }
    return dict(result, **updates)


def state():
    return {
        "case": {"case_id": "synthetic-flow", "journey": "suspicious_call",
                 "opening_message": "A caller asked for a code.", "signals": {},
                 "consent": {"requires_consent": ["subscription.recent_events"]}},
        "answers": {}, "granted": [], "skipped": [],
    }


def status(result, answers=None, granted=(), skipped=()):
    return app.conversation_status(result, state()["case"], answers or {}, granted, skipped)


def test_pending_questions_override_premature_ready_flag():
    result = proposal(relevant_topics=["code_shared", "credentials_entered"])
    assert status(result)[1]["id"] == "code_shared"
    assert status(result, {"code_shared": "no"})[1]["id"] == "credentials_entered"
    assert status(result, {"code_shared": "no", "credentials_entered": "no"})[0] == "final"


@pytest.mark.parametrize("answer", ["not_sure", "I don't know."])
def test_uncertainty_is_provisional_and_never_reasked(answer):
    assert status(proposal(relevant_topics=["code_shared"]), {"code_shared": answer})[0] == "provisional"


def test_blank_answer_still_needs_question():
    phase, question = status(proposal(relevant_topics=["code_shared"]), {"code_shared": " "})
    assert phase == "question"
    assert question["id"] == "code_shared"


@pytest.mark.parametrize("result", [
    proposal(ready_for_final=False),
    proposal(ready_for_final=False, relevant_topics=["code_shared", "code_shared"]),
    proposal(relevant_topics=["unsupported_topic"]),
])
def test_unresolvable_blockers_do_not_loop_or_finalize(result):
    assert status(result, {"code_shared": "no"})[0] == "provisional"


def test_consent_is_not_bypassed_and_refusal_is_provisional():
    result = proposal(consent_needed=["subscription.recent_events"])
    assert status(result)[0] == "consent"
    assert status(result, granted=["subscription.recent_events"])[0] == "final"
    assert status(result, skipped=["subscription.recent_events"])[0] == "provisional"
    assert result["consent_needed"] == ["subscription.recent_events"]


def test_cache_isolated_and_stable_across_ui_reruns(monkeypatch):
    calls = []
    monkeypatch.setattr(app, "evaluate_with_eelis_ai", lambda *args: (calls.append(args) or proposal(), "Offline"))
    current = state()
    first, _ = app.cached_assessment(current)
    first["risk_level"] = "none"
    current["handoff_done"] = True
    second, _ = app.cached_assessment(current)
    assert second["risk_level"] == "high"
    assert len(calls) == 1


@pytest.mark.parametrize("change", ["answers", "case", "granted", "skipped"])
def test_cache_invalidates_for_evidence_and_consent(monkeypatch, change):
    calls = []
    monkeypatch.setattr(app, "evaluate_with_eelis_ai", lambda *args: (calls.append(args) or proposal(), "Offline"))
    current = state()
    app.cached_assessment(current)
    if change == "answers":
        current[change]["code_shared"] = "no"
    elif change == "case":
        current[change]["opening_message"] = "A different incident"
    else:
        current[change].append("subscription.recent_events")
    app.cached_assessment(current)
    assert len(calls) == 2


def ui(monkeypatch, evaluator):
    monkeypatch.setattr(app, "evaluate_with_eelis_ai", evaluator)
    script = '''
import app
import streamlit as st
if "step" not in st.session_state:
    st.session_state.update(
        step=2, case={"journey": "suspicious_call", "opening_message": "Synthetic incident", "consent": {}, "signals": {}},
        answers={}, granted=[], skipped=[], handoff_done=False,
    )
app.main()
'''
    return AppTest.from_string(script, default_timeout=10).run()


def button(at, label):
    return next(item for item in at.button if item.label == label)


@pytest.mark.parametrize("topics", [["code_shared"], ["code_shared", "credentials_entered"]])
def test_streamlit_questions_then_stable_final_and_handoff(monkeypatch, topics):
    calls = []

    def evaluate(case, granted, answers):
        calls.append(copy.deepcopy(answers))
        remaining = [topic for topic in topics if topic not in answers]
        return proposal(relevant_topics=remaining, ready_for_final=not remaining), "Offline"

    at = ui(monkeypatch, evaluate)
    assert not at.exception
    assert at.session_state.step == 2
    for index, topic in enumerate(topics):
        button(at, "No").click().run()
        assert not at.exception
        assert at.session_state.answers[topic] == "no"
        assert at.session_state.step == (3 if index == len(topics) - 1 else 2)
    assert len(calls) == len(topics) + 1
    before = copy.deepcopy(at.session_state.assessment_cache)
    button(at, "Show simulated handoff").click().run()
    at.run()
    assert not at.exception
    assert at.session_state.assessment_cache == before
    assert len(calls) == len(topics) + 1


def test_streamlit_consent_refusal_and_uncertainty(monkeypatch):
    def evaluate(case, granted, answers):
        return proposal(
            consent_needed=["subscription.recent_events"],
            relevant_topics=["code_shared"], ready_for_final=False,
        ), "Offline"

    at = ui(monkeypatch, evaluate)
    button(at, "Skip check").click().run()
    assert at.session_state.step == 2
    button(at, "Not sure").click().run()
    assert not at.exception
    assert at.session_state.step == 3
    assert any("Provisional" in item.value for item in at.warning)
    assert not any(item.label == "Not sure" for item in at.button)


def test_streamlit_unready_no_action_is_not_presented_as_safe(monkeypatch):
    at = ui(monkeypatch, lambda *args: (proposal(
        ready_for_final=False, primary_action="no_action_needed", risk_level="none",
        urgency="none", escalation_required=False, escalation_target=None,
    ), "Offline"))
    assert not at.exception
    assert any("Provisional" in item.value for item in at.warning)
    text = " ".join(item.value for item in at.markdown)
    assert "Assessment incomplete" in text
    assert "No risk found" not in text
    assert "No security action needed right now" not in text


def test_final_screen_redirects_when_question_is_pending(monkeypatch):
    at = ui(monkeypatch, lambda *args: (proposal(
        relevant_topics=["code_shared"], ready_for_final=False,
    ), "Offline"))
    at.session_state.step = 3
    at.run()
    assert not at.exception
    assert at.session_state.step == 2
    assert any(item.label == "Not sure" for item in at.button)


def test_unavailable_question_shows_provisional_guidance(monkeypatch):
    at = ui(monkeypatch, lambda *args: (proposal(
        relevant_topics=["unsupported_topic"], ready_for_final=False,
    ), "Offline"))
    assert not at.exception
    assert any("Provisional" in item.value for item in at.warning)


def test_starting_same_example_again_clears_session_cache(monkeypatch):
    calls = []
    at = ui(monkeypatch, lambda *args: (calls.append(args) or proposal(), "Offline"))
    button(at, "← Back to start").click().run()
    button(at, "Select →").click().run()
    assert not at.exception
    assert len(calls) == 2
    button(at, "← Back to start").click().run()
    button(at, "Select →").click().run()
    assert not at.exception
    assert len(calls) == 3
