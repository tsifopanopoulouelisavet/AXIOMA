"""Optional live-model smoke test with synthetic data only.

From the repository root:
    python run_step4b_live_demo.py --live

The command does NOT send anything unless --live is supplied.
Before using --live, configure an approved API in the ignored .env file.
"""
from __future__ import annotations

import argparse

from src.ai_service import AssessmentError, assess_with_model
from src.guidance import get_guidance_result
from src.live_provider import ProviderError, create_model_call


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Send the synthetic example to the configured external AI API")
    args = parser.parse_args()
    if not args.live:
        print("Nothing sent. To intentionally test the API with synthetic text, run: python run_step4b_live_demo.py --live")
        return
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        print("python-dotenv is missing: run python -m pip install python-dotenv")
        return
    # Synthetic only. No optional consent-gated signals are included.
    case = {
        "journey": "breach_notice", "audience": "consumer", "language": "en",
        "opening_message": "My phone lost signal and I got a message about a new eSIM on another device. I did not request it.",
        "signals": {"artifact": {"type": "sms", "body": "Your eSIM has been activated on a new device."}},
        "consent": {"requires_consent": [], "pre_granted": []},
    }
    answers = {"self_initiated": "no"}
    try:
        model_call = create_model_call()
        assessment = assess_with_model(case, answers=answers, model_call=model_call)
        guidance = get_guidance_result(
            journey=assessment["journey"], answers=answers,
            primary_action=assessment["primary_action"],
            secondary_actions=assessment["secondary_actions"],
            relevant_topics=assessment["relevant_topics"],
        )
    except (AssessmentError, ProviderError, ValueError) as exc:
        print("No valid AI assessment:", str(exc))
        print("Do not treat an AI failure as evidence of safety. Use reviewed urgent guidance and/or human escalation.")
        return
    print("LIVE assessment, NOT independently verified:", assessment["risk_level"], assessment["primary_action"])
    print("Model explanation:", assessment["explanation"])
    print("Question topics:", assessment["relevant_topics"])
    print("Next questions:", [q["text"] for q in guidance["next_questions"]])
    print("Guidance steps:", [s["id"] for s in guidance["action_steps"]])
    print("Source URLs:", guidance["citations"])
    print("Review the result manually. A valid JSON response is not proof of safe or accurate advice.")


if __name__ == "__main__":
    main()
