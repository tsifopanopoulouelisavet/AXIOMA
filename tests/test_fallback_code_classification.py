import ast
from pathlib import Path


def test_fallback_does_not_escalate_bank_code_as_sim():
    source = Path("app.py").read_text(encoding="utf-8")
    tree = ast.parse(source)

    functions = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "evaluate_with_eelis_ai"
    ]
    assert len(functions) == 1

    function = functions[0]
    source_lines = source.splitlines()
    fallback_source = "\n".join(
        source_lines[function.lineno - 1:function.end_lineno]
    )

    assert "likely_sim_incident" in fallback_source
    assert "bank_indicators" in fallback_source
    assert "if likely_sim_incident and (" in fallback_source


def run_fallback(message, answers, journey="clicked_link"):
    """Execute the real fallback function with the AI disabled."""
    import copy

    source = Path("app.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    functions = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "evaluate_with_eelis_ai"
    ]
    assert len(functions) == 1

    module = ast.Module(body=[functions[0]], type_ignores=[])
    namespace = {
        "AI_SERVICE_AVAILABLE": False,
        "filter_case_view": lambda case, granted: copy.deepcopy(case),
        "build_consent_view": lambda consent, granted: consent,
    }
    exec(compile(module, "app.py", "exec"), namespace)

    case = {
        "journey": journey,
        "opening_message": message,
        "consent": {"requires_consent": [], "pre_granted": []},
        "signals": {},
    }
    proposal, source = namespace["evaluate_with_eelis_ai"](
        case, [], answers
    )
    assert source == "Safety Rules Fallback"
    return proposal


def test_finnish_bank_code_exposure_is_critical():
    result = run_fallback(
        "Syötin pankin vahvistuskoodin epäilyttävälle verkkosivulle.",
        {"code_shared": "yes"},
    )
    assert result["risk_level"] == "critical"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == "contact_bank_and_block_cards"


def test_english_bank_code_exposure_is_critical():
    result = run_fallback(
        "I entered a banking verification code on a suspicious website.",
        {"code_shared": "yes"},
    )
    assert result["risk_level"] == "critical"
    assert result["primary_action"] == "contact_bank_and_block_cards"


def test_bank_code_not_shared_does_not_trigger_critical_bank_rule():
    result = run_fallback(
        "A suspicious website asked for my banking verification code.",
        {"code_shared": "no"},
    )
    assert result["primary_action"] != "contact_bank_and_block_cards"


def test_sim_code_exposure_still_routes_to_operator():
    result = run_fallback(
        "A suspicious DNA operator caller requested a SIM upgrade code.",
        {"code_shared": "yes"},
        journey="suspicious_call",
    )
    assert result["risk_level"] == "critical"
    assert result["primary_action"] == "contact_operator_support"


def run_fallback(message, answers, journey="clicked_link"):
    """Execute the real fallback function with the AI disabled."""
    import copy

    source = Path("app.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    functions = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "evaluate_with_eelis_ai"
    ]
    assert len(functions) == 1

    module = ast.Module(body=[functions[0]], type_ignores=[])
    namespace = {
        "AI_SERVICE_AVAILABLE": False,
        "filter_case_view": lambda case, granted: copy.deepcopy(case),
        "build_consent_view": lambda consent, granted: consent,
    }
    exec(compile(module, "app.py", "exec"), namespace)

    case = {
        "journey": journey,
        "opening_message": message,
        "consent": {"requires_consent": [], "pre_granted": []},
        "signals": {},
    }
    proposal, source = namespace["evaluate_with_eelis_ai"](
        case, [], answers
    )
    assert source == "Safety Rules Fallback"
    return proposal


def test_finnish_bank_code_exposure_is_critical():
    result = run_fallback(
        "Syötin pankin vahvistuskoodin epäilyttävälle verkkosivulle.",
        {"code_shared": "yes"},
    )
    assert result["risk_level"] == "critical"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == "contact_bank_and_block_cards"


def test_english_bank_code_exposure_is_critical():
    result = run_fallback(
        "I entered a banking verification code on a suspicious website.",
        {"code_shared": "yes"},
    )
    assert result["risk_level"] == "critical"
    assert result["primary_action"] == "contact_bank_and_block_cards"


def test_bank_code_not_shared_does_not_trigger_critical_bank_rule():
    result = run_fallback(
        "A suspicious website asked for my banking verification code.",
        {"code_shared": "no"},
    )
    assert result["primary_action"] != "contact_bank_and_block_cards"


def test_sim_code_exposure_still_routes_to_operator():
    result = run_fallback(
        "A suspicious DNA operator caller requested a SIM upgrade code.",
        {"code_shared": "yes"},
        journey="suspicious_call",
    )
    assert result["risk_level"] == "critical"
    assert result["primary_action"] == "contact_operator_support"


def test_repeated_finnish_mfa_prompts_require_immediate_account_protection():
    """Regression for official scenario DSA-D-0243."""
    result = run_fallback(
        "Mulle tulee jatkuvasti 'hyväksytkö kirjautumisen' -ilmoituksia. Mitä ne on?",
        {"credentials_entered": "no"},
        journey="unknown",
    )

    assert result["risk_level"] == "critical"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == "change_password_and_enable_mfa"
    assert result["ready_for_final"] is True


def test_self_initiated_mfa_does_not_trigger_critical_override():
    result = run_fallback(
        "I keep getting MFA approval requests because I am signing in to my own account.",
        {"self_initiated": "yes"},
        journey="unknown",
    )
    assert result["risk_level"] != "critical"


def test_official_dsa_d_0247_finnish_bank_code_exposure():
    """Exact opening message from official DSA-D-0247."""
    result = run_fallback(
        "Nyt on hätä! Peruin 'uuden laitteen lisäyksen' linkistä "
        "ja syötin sinne pankin lähettämän vahvistuskoodin. "
        "Nyt tajuan että se oli väärin.",
        {"code_shared": "yes"},
        journey="suspicious_call",
    )
    assert result["risk_level"] == "critical"
    assert result["urgency"] == "immediate"
    assert result["primary_action"] == "contact_bank_and_block_cards"
    assert result["primary_action"] != "contact_operator_support"
