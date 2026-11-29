# AXIOMA — Digital Security Assistant

From digital uncertainty to a safer next step.

AXIOMA is a team-built AI-powered cybersecurity guidance prototype developed for the DNA digital-safety challenge at the Since AI Hackathon 2026.

It helps users describe suspicious digital incidents, answer relevant clarification questions, and understand risk, urgency and practical next steps.

**Status:** functional hackathon prototype. This is not a production security service. Support handoff is simulated: no DNA agent is contacted, no case is submitted, and no real account or SIM is blocked.
## Application preview

Portfolio interface with AXIOMA branding.
<img width="1182" height="838" alt="image" src="https://github.com/user-attachments/assets/71f5e6d5-1deb-4467-8e1b-5ae3769bf6bb" />



## Features

- Incident assessment through a hosted AI API.
- Consent handling for optional context and redaction of selected sensitive details.
- Strict response validation, rule-based checks and fallback guidance.
- Clarification questions, risk and urgency classifications, and sourced action guidance.
- Synthetic examples covering suspicious calls and messages, disclosed credentials, possible SIM/eSIM takeover, and business payment requests.
- English interface with Finnish, English and Swedish incident-handling paths tested in selected scenarios. Full interface localization has not been verified.

## How it works

The Streamlit interface gathers an incident description and permitted context. Python filters optional signals and masks selected sensitive information before an OpenAI-compatible Chat Completions API assesses the incident. The application validates the assessment and selects guidance from local rules and source-linked templates. Invalid or unavailable AI responses trigger fallback handling.

The code includes automated tests for consent boundaries, redaction, provider requests, validation, conversation flow, guidance selection and interface behavior. Passing these tests does not establish real-world detection accuracy or production reliability.

## Technology

Python 3.12, Streamlit, python-dotenv, pytest, Git and GitHub. The AI provider and model are configured locally; no credentials are included.

## Run locally

Download or clone this portfolio repository, then open a terminal in its root folder.

```bash
python -m venv .venv
```

Activate the environment:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```bash
# Windows Git Bash
source .venv/Scripts/activate
# macOS / Linux
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

For live AI assessment, copy `.env.example` to `.env` and configure:

```dotenv
AI_API_KEY=your_api_key
AI_MODEL=your_model_identifier
AI_BASE_URL=https://your-provider.example/v1
```

Use the HTTPS base URL and model identifier supplied by your chosen OpenAI-compatible provider. The adapter appends `/chat/completions`. Live assessment requires valid credentials and network access; API usage may incur provider charges. Without configured credentials, use the fallback/demo paths.

```bash
python -m streamlit run app.py
```

Open the local URL printed by Streamlit, usually `http://localhost:8501`.

## Testing and evidence

```bash
python -m pytest -q
```

The 420-test suite was rerun successfully for this portfolio preparation on 27 November 2026 with Python 3.12 and Streamlit 1.66.1: **420 passed, 1 warning**. The warning came from an environment-installed pytest plugin. See [PORTFOLIO_REVIEW.md](PORTFOLIO_REVIEW.md) and [validation/pytest-results.txt](validation/pytest-results.txt) for scope and limitations.

The team reports a completed live-AI Streamlit demonstration for Scenario 01 in the submitted version. That live demonstration was not independently repeated during this review. Not every scenario has been verified through a complete live-AI browser journey. A separately reported later 436-test diagnostics run is outside this snapshot.

Optional offline evaluation:

```bash
python evaluation_runner.py --input tests/fixtures/mock_cases.json --output local_evaluation_results.json
```

See [LOCAL_EVALUATION.md](LOCAL_EVALUATION.md) for interpreting local results. This is not the official organizer evaluation.

## Privacy and limitations

Use synthetic incidents only. Do not enter real passwords, verification codes, banking credentials or confidential customer information. Redaction handles selected patterns and does not guarantee complete anonymization. Permitted context is sent to the configured AI provider when live assessment is requested.

AI can make mistakes or fail validation. No real DNA support-system integration exists. Broader user testing, security assessment, operational validation and full multilingual interface testing remain future work. Customer benefits have not been measured.

This repository is a source-code portfolio, not a production deployment. Source links and contact details have not been freshly verified in this review. Historical development notes describe the original hackathon workflow and may contain plans or checks that were pending at that time.

## Team

- Elisavet Tsifopanopoulou
- Olga Karasavvidou
- Noel Kenny
- Eelis Toikka
- Daniel Nesbitt

## My contribution — Elisavet Tsifopanopoulou

Coordinated development and integration, with substantial contributions to the main Streamlit application, conversation flow, consent handling and safety fallbacks. Developed the source-backed guidance component and offline evaluation runner, and implemented regression tests and technical documentation.
The original team used AI tools to assist with requirements, implementation, debugging, tests and documentation. See [AI_USAGE.md](AI_USAGE.md).

## Provenance and third-party material

This portfolio is based on the submitted application commit `a3988e728413e37d5acb3b4a2353a2e11810ae7f` on `test/runner-assessment-integration`. Subsequent portfolio updates include documentation, the environment-variable example, an application screenshot, and display-only changes in `app.py`: the browser title, header branding and prototype caption. These display changes do not alter assessment or consent logic. This copy contains no original Git history, challenge brief or full SimSet package..

Selected synthetic fixtures derive from **DNA Digital Security Assistant simulation set v2.0.1, Since AI ry, 2026**, supplied under CC BY 4.0. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The data is synthetic and is not official advice from DNA Oyj or any authority.

DNA is a trademark of DNA Oyj. Its name identifies the hackathon challenge partner; no rights to the name or brand are granted here. This prototype is not an official DNA service.

No new license for the team's original code is assigned by this portfolio preparation. Public visibility alone does not grant a general reuse license. The team should agree on publication and any code license separately; existing third-party license terms remain applicable.
