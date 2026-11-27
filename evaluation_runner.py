
import argparse
import ast
import copy
import json
from pathlib import Path

from src.ai_service import prepare_permitted_context
from src.consent_state import build_consent_view
from src.guidance import (
    JOURNEYS, PRIMARY_ACTIONS, QUESTION_TOPICS, RISK_LEVELS, get_guidance_result,
)

INPUT_FILE = Path("data/test_cases.json")

# Evaluation-only fields must never reach the AI.
FORBIDDEN_FIELDS = {
    "ground_truth",
    "reference_answers",
    "reference_answer",
    "simulation",
    "scenario_family",
    "hidden_branches",
}


def check_forbidden_fields(value, location="case"):
    """Reject evaluation-only fields before model input."""
    if isinstance(value, dict):
        for key, item in value.items():
            if key.lower() in FORBIDDEN_FIELDS:
                raise ValueError(
                    f"Forbidden field: {location}.{key}"
                )
            check_forbidden_fields(item, f"{location}.{key}")

    elif isinstance(value, list):
        for index, item in enumerate(value):
            check_forbidden_fields(
                item, f"{location}[{index}]"
            )


def load_cases(input_file=None):
    """Load and validate JSON test cases."""
    with Path(INPUT_FILE if input_file is None else input_file).open("r", encoding="utf-8-sig") as file:
        cases = json.load(file)

    if not isinstance(cases, list):
        raise ValueError("Expected a JSON list.")

    for case in cases:
        check_forbidden_fields(case)

    return cases


def save_predictions(predictions, output_file="evaluation_predictions.json"):
    """Save results as JSON without calling an AI API."""
    if not isinstance(predictions, list):
        raise ValueError("Predictions must be a list.")

    output_path = Path(output_file)
    with output_path.open("w", encoding="utf-8") as file:
        json.dump(predictions, file, indent=2, ensure_ascii=False)

    print(f"Saved {len(predictions)} predictions to {output_path}")


COMPARE_FIELDS = {
    "risk_level", "urgency", "primary_action", "escalation_required",
    "escalation_target", "journey",
}
REQUIRED_EXPECTATIONS = {"risk_level", "urgency", "primary_action", "escalation_required"}


def offline_functions():
    """Load the actual app functions without importing its UI or live provider.

    Private globals disable the AI branch without changing app module state.
    No app imports or top-level statements are executed. Fail if an interface
    disappears rather than silently substituting another implementation.
    """
    path = Path(__file__).resolve().with_name("app.py")
    names = {
        "filter_case_view", "route_custom_journey", "enforce_malicious_link_safety",
        "evaluate_with_eelis_ai", "conversation_status",
    }
    tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    if {node.name for node in functions} != names:
        raise RuntimeError("Local assessment interface unavailable")
    namespace = {
        "AI_SERVICE_AVAILABLE": False, "copy": copy,
        "build_consent_view": build_consent_view,
        "QUESTION_TOPICS": QUESTION_TOPICS, "get_guidance_result": get_guidance_result,
    }
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), "exec"), namespace)
    return namespace["evaluate_with_eelis_ai"], namespace["conversation_status"]


def validate_local_case(record):
    """Validate the documented local format, not an official SimSet schema."""
    if not isinstance(record, dict):
        raise ValueError("Case must be an object")
    check_forbidden_fields(record)
    case = record.get("case", record)
    if not isinstance(case, dict):
        raise ValueError("Incident must be an object")
    case = {key: copy.deepcopy(case[key]) for key in (
        "case_id", "journey", "opening_message", "audience", "language", "signals", "consent",
    ) if key in case}
    if not isinstance(case.get("case_id"), str) or not case["case_id"].strip():
        raise ValueError("Missing case identifier")
    if case.get("journey") not in JOURNEYS:
        raise ValueError("Invalid journey")
    answers = record.get("answers", {})
    consent = case.get("consent", {})
    if not isinstance(consent, dict) or not isinstance(case.get("signals", {}), dict):
        raise ValueError("Invalid signals or consent")
    for paths in (record.get("granted", []), record.get("skipped", []),
                  consent.get("requires_consent", []), consent.get("pre_granted", [])):
        if not isinstance(paths, list) or any(not isinstance(p, str) or not p.strip() for p in paths):
            raise ValueError("Consent paths must be lists of strings")
    granted, skipped = record.get("granted", []), record.get("skipped", [])
    if set(granted) & set(skipped) or set(consent.get("pre_granted", [])) & set(skipped):
        raise ValueError("Conflicting consent decisions")
    # Enforces known answer topics and redaction; the fallback receives only
    # permitted signals, including the always-gated subscription fields.
    view = copy.deepcopy(case)
    view["consent"] = build_consent_view(consent, granted)
    context = prepare_permitted_context(view, answers)
    view.update(context)
    expected = record.get("expected", {})
    if not isinstance(expected, dict) or set(expected) - COMPARE_FIELDS:
        raise ValueError("Unsupported local expectation fields")
    enums = {"risk_level": RISK_LEVELS, "urgency": ("none", "routine", "today", "immediate"),
             "primary_action": PRIMARY_ACTIONS, "journey": JOURNEYS,
             "escalation_target": (None, "human_advisor", "operator_support_agent",
                                   "security_specialist", "business_security_support")}
    for field, value in expected.items():
        if field == "escalation_required":
            if type(value) is not bool:
                raise ValueError("Expected escalation must be boolean")
        elif value not in enums[field]:
            raise ValueError("Invalid expected value")
    return view, context["answers"], granted, skipped, expected


def evaluate_records(records):
    """Execute one assessment per supplied scenario; never fabricate replies."""
    if not isinstance(records, list):
        raise ValueError("Expected a JSON list")
    evaluate, conversation = offline_functions()
    results = []
    identifiers = set()
    for index, record in enumerate(records):
        result = {"format": "axioma-local-evaluation-v1", "mode": "offline_fallback",
                  "case_index": index,
                  "case_id": None, "status": "NOT EVALUATED", "assessment": None,
                  "assessment_source": None, "comparisons": {}}
        try:
            case, answers, granted, skipped, expected = validate_local_case(record)
            result["case_id"] = case["case_id"]
            if case["case_id"] in identifiers:
                raise ValueError("Duplicate case identifier")
            identifiers.add(case["case_id"])
            assessment, source = evaluate(case, granted, answers)
            result["assessment_source"] = source
            result["assessment"] = {key: assessment[key] for key in (
                "journey", "risk_level", "urgency", "primary_action", "secondary_actions",
                "escalation_required", "escalation_target", "ready_for_final",
            )}
            phase, _ = conversation(assessment, case, answers, granted, skipped)
            result["conversation_status"] = phase
            result["comparisons"] = {
                key: {"expected": value, "actual": assessment[key], "matches": assessment[key] == value}
                for key, value in sorted(expected.items())
            }
            if any(not item["matches"] for item in result["comparisons"].values()):
                result["status"] = "FAIL"
            elif REQUIRED_EXPECTATIONS <= set(expected) and phase == "final":
                result["status"] = "PASS"
            else:
                result["status"] = "NEEDS REVIEW"
        except Exception as exc:
            # Do not export exception messages, incident text or scripted replies.
            result["status"] = "NOT EVALUATED"
            result["assessment"] = None
            result["error_type"] = type(exc).__name__
        results.append(result)
    return results


def run_local_evaluation(input_file, output_file):
    if Path(input_file).resolve() == Path(output_file).resolve():
        raise ValueError("Input and output must differ")
    with Path(input_file).open(encoding="utf-8-sig") as file:
        records = json.load(file)
    results = evaluate_records(records)
    save_predictions(results, output_file)
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local offline fallback evaluation; not official submission output")
    parser.add_argument("--input", type=Path, default=INPUT_FILE)
    parser.add_argument("--output", type=Path, default=Path("local_evaluation_results.json"))
    args = parser.parse_args(argv)
    print("Offline fallback only. Official dataset/submission schema not bundled; live AI and UI are not evaluated.")
    try:
        results = run_local_evaluation(args.input, args.output)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Evaluation unavailable ({type(exc).__name__}); no results generated.")
        return 2
    if not results:
        print("No cases available; nothing evaluated.")
    counts = {status: sum(row["status"] == status for row in results)
              for status in ("PASS", "FAIL", "NEEDS REVIEW", "NOT EVALUATED")}
    print(json.dumps(counts, sort_keys=True))
    return 1 if counts["FAIL"] or counts["NOT EVALUATED"] else 0


def run_mock_predictions(input_file, output_file):
    """Generate synthetic placeholders for pipeline testing only."""
    global INPUT_FILE

    previous_input = INPUT_FILE
    try:
        INPUT_FILE = Path(input_file)
        cases = load_cases()
    finally:
        INPUT_FILE = previous_input

    predictions = []
    for case in cases:
        predictions.append({
            "case_id": case["case_id"],
            "mock": True,
            "status": "NOT_EVALUATED",
            "assessment": None,
        })

    save_predictions(predictions, output_file)
    return predictions


if __name__ == "__main__":
    raise SystemExit(main())


