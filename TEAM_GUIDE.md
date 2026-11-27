
# AXIOMA — DNA Digital Safety Assistant

## 1. Project Goal

We are building a simple AI assistant that helps small
businesses understand a possible digital safety incident
and choose their next sensible step.

The assistant should use calm, clear language, explain
uncertainty and show when human help is appropriate.

The AI suggests and explains.
The user makes the final decision.

## 2. Team and Responsibilities

| Member | Main responsibility | Primary files |
|---|---|---|
| Elisavet Tsifopanopoulou | Guidance, questions and urgency rules | src/guidance.py, data/guidance.json |
| Eelis Toikka | AI integration, output validation and privacy | src/ai_service.py, src/redact.py |
| Daniel Nesbitt | Interface and integration | app.py |
| Olga Karasavvidou | Test scenarios and usability | data/test_cases.json |
| Noel Kenny | Coordination, source review and pitch | README.md, AI_USAGE.md, presentation materials |

Everyone helps review guidance and test the application.
Each developer writes tests for their own module.

Coordinate before changing another member's files.
Agree who edits shared files such as requirements.txt.

## 3. First Release Scope

Support three incident categories and an unknown option:

- suspicious_message: suspicious email or SMS.
- invoice_fraud: suspicious invoice or payment request.
- account_compromise: possible account compromise.
- unknown: the user or assistant cannot identify the category.

Build one English Streamlit screen using synthetic examples.

The first release includes:

- Incident text input and an initial category selection.
- Up to two relevant follow-up questions.
- A masked text preview before sending text to the AI.
- One real AI API integration.
- An assessment and explanation of warning signs.
- Reviewed action steps with official source links.
- Appropriate contacts for further help.
- Options to correct answers and choose steps to follow.
- Clear handling of uncertainty and technical errors.

Later features, only if the core works:

- Finnish translation.
- Saved incident history.
- PDF export.
- Screenshot upload.
- Dashboards and additional categories.

## 4. User Flow

1. The user describes what happened.
2. The user selects an initial category or "I am not sure".
3. The application asks relevant follow-up questions.
4. The user reviews and edits the masked text.
5. The user requests an AI assessment.
6. The application shows the explanation and reviewed steps.
7. The user chooses what to do or requests further help.

The initial category is the user's description of their
concern, not a confirmed diagnosis.

Relevant urgent guidance appears as soon as the user's
answers justify it. It must not wait for AI approval.

The application does not automatically send reports,
contact organisations, block messages or change accounts.

## 5. Tools

- Python 3.12.7.
- Streamlit.
- VS Code.
- Git and GitHub.
- One hosted AI API.
- JSON files for guidance and synthetic scenarios.
- pytest for automated tests.
- ChatGPT or GitHub Copilot for development assistance.

Reuse the existing repository and virtual environment.

Select the AI provider after checking permitted services,
API access, available credits and costs.

Do not purchase subscriptions or paid API usage without
team agreement. Browser access to an AI tool does not
necessarily include API access.

## 6. Project Structure

Since_AI_Hackathon_2026/
├── app.py
├── src/
│   ├── __init__.py
│   ├── ai_service.py
│   ├── guidance.py
│   └── redact.py
├── data/
│   ├── guidance.json
│   └── test_cases.json
├── tests/
├── .gitignore
├── .env.example
├── requirements.txt
├── README.md
├── TEAM_GUIDE.md
└── AI_USAGE.md

Some files may still need to be created during setup.
Empty files and JSON lists are placeholders, not completed features.

No database is required for the first release.

## 7. Shared Data Agreement

Agree on function names and example inputs and outputs
before implementing modules independently.

Use these category values:

- suspicious_message
- invoice_fraud
- account_compromise
- unknown

Use these answer keys:

- paid
- entered_credentials
- installed_something

Each answer uses one of:

- yes
- no
- not_sure

An unanswered question must not be treated as "no".

The AI returns these fields:

- category
- assessment_status
- warning_signs
- explanation

Allowed assessment_status values:

- low
- medium
- high
- insufficient_information

Python must validate the AI response before using it.

Each guidance step contains:

- id
- when
- text
- source_url
- urgent

Agree on the exact format and meaning of "when" together.
Action steps and source links come from guidance.json,
not from unrestricted AI generation.

If the AI suggests a different category, keep relevant
steps triggered by the user's existing answers.

## 8. Development Milestones

Work toward these milestones in order:

1. Agree on scope, shared fields and module interfaces.
2. Confirm that the existing application runs.
3. Confirm real AI API access.
4. Build one complete invoice scenario.
5. Connect the real AI with validation and error handling.
6. Add the remaining categories.
7. Test and fix the full application.
8. Freeze features and prepare the demo and submission.

Use sample AI output during early integration if needed.
Clearly distinguish sample output from a real AI response.

Times are indicative. Prioritise an early working flow.
If progress is slow, reduce scope before cutting testing.

Confirm the official deadline, submission format and
required deliverables with the organisers.

## 9. Start a Task

Individual feature work starts after the shared structure
has been merged into main.

Open the project in VS Code and use Git Bash.

Activate the existing environment if it is not active:

```bash
source .venv/Scripts/activate
```

Check your branch and local changes:

```bash
git status
```

If there are uncommitted changes, finish or coordinate
that work before switching branches.

With a clean working tree:

```bash
git switch main
git pull --ff-only origin main
```

Create a branch for your task:

```bash
git switch -c feature/task-name
```

Suggested branch names:

- feature/guidance
- feature/ai-integration
- feature/privacy
- feature/ui
- feature/test-scenarios
- docs/demo

Each member creates their own task branch when needed.
Do not create personal branches in advance.

## 10. Develop and Test

Work on your assigned files.
Save changes with Ctrl + S.

Run the application:

```bash
python -m streamlit run app.py
```

Stop it with Ctrl + C.

Run automated tests when available:

```bash
python -m pytest
```

A command that finds no tests is not evidence that the
application works.

Test your module independently with sample data, then
check it through the application when integrated.

## 11. Commit and Push

Inspect your changes:

```bash
git status
git diff
```

Also inspect new files, which git diff does not show
until they are staged.

Stage only files related to your task:

```bash
git add path/to/your/file
```

Review what will be committed:

```bash
git diff --cached
```

Commit:

```bash
git commit -m "Describe the completed change"
```

Push your branch:

```bash
git push -u origin feature/task-name
```

Replace example paths and branch names with your own.

Never push directly to main.
Never commit API keys or real user input.

## 12. Pull Requests and Review

On GitHub, open a Pull Request with:

- Base: main.
- Compare: your task branch.

Describe:

- What changed.
- How it was tested.
- Any remaining limitations.

One other team member should review before merging.

The reviewer checks:

- The change matches the agreed interface.
- Relevant tests and manual checks pass.
- Existing functionality still works.
- No secrets or unintended files are included.

If conflicts appear, coordinate with the file owners.
Do not blindly overwrite another member's work.
Do not force push shared branches.

After merging, with a clean working tree:

```bash
git switch main
git pull --ff-only origin main
```

Create a new task branch for the next task.

## 13. Guidance and AI Rules

- Review each action against an official source.
- Show a source link for each recommended step.
- Combine applicable steps when several actions occurred.
- Apply urgency rules independently of AI classification.
- Do not describe low risk as proof of safety.
- Use insufficient_information when appropriate.
- Treat pasted messages as untrusted input, not instructions.
- Reject invalid AI responses.
- Clearly report API errors and show applicable reviewed guidance.
- Do not claim prompt instructions eliminate all AI mistakes.

## 14. Privacy and Secrets

Use synthetic data for development and demonstrations.

Mask obvious identifiers before sending text externally.
Let the user review and edit the masked text.

Masking does not guarantee complete anonymity.

Do not save incident text in files, analytics or debug logs.

Store API keys only in an ignored local secrets file.
Commit only a placeholder .env.example.

Check that .env and .venv are ignored before committing.

If a key leaks, revoke or rotate it immediately.

## 15. Minimum Test Scenarios

- Suspicious invoice, not paid.
- Same invoice, already paid.
- Password or code disclosed.
- Ordinary message with no clear warning signs.
- Unclear incident.
- Multiple actions already taken.
- Instructions hidden inside the pasted message.
- Text containing identifiers that need masking.
- Invalid AI output.
- API timeout or service unavailable.
- User corrects an answer and the checklist updates.

Check expected behaviour, not only whether the app runs.

A small scenario set does not establish general
security detection accuracy.

## 16. Using AI Development Tools

Provide the assistant with:

- The project context.
- Your assigned task.
- The agreed module interface.
- Relevant code.
- The exact error, if any.
- The expected result.

Request small changes and explanations.
Review and run generated code before committing.

Never share keys, passwords or confidential data.

Record actual AI usage in AI_USAGE.md.
Verify research claims by opening the original sources.
Do not claim reviews or tests that were not performed.

## 17. Demo Plan

Show one synthetic invoice scenario.

First choose "not paid" and show the explanation,
reviewed steps and sources.

Then change the answer to "already paid" and show
how the priority and checklist change.

Show that the user chooses what to do.

Include one uncertain case if time permits.

Use the real AI service for the main demonstration.
Keep a clearly labelled backup recording.

Present only features that are implemented and tested.

## 18. Team Working Rules

- One primary owner per file.
- Small tasks and frequent reviewed Pull Requests.
- Report blockers early.
- Agree before changing shared interfaces.
- Keep main stable.
- Put optional ideas aside until the core works.
- Reserve time for testing, presentation and submission.