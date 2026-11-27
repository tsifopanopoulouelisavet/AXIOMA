# AXIOMA — DNA Guidance Integration

## 1. Purpose and owner

Owner: Elisavet.

This document describes the guidance component prepared for the
DNA Digital Security Assistant challenge.

It is a hackathon prototype, not a live DNA service.

The guidance component selects configured questions and sourced
instructions. It does not assess incidents or call an AI model.

## 2. Current status

Last reported local result: 99 component tests passed.

Implemented:

- Five official journey identifiers and an internal fallback.
- Selection of one relevant unanswered question.
- Guidance selection for proposed primary and secondary actions.
- Source metadata and citation extraction.
- Separation of external guidance, case assessment and prototype policy.
- Supplier bank-detail verification guidance.
- SIM-transfer and eSIM guidance.
- Conditional mobile-application recovery guidance.
- Explanation of phishing SMS messages appearing in genuine bank threads.
- A separate manual Streamlit preview.

Not yet demonstrated:

- AI assessment of incident evidence.
- Integrated multi-turn conversation.
- Consent enforcement.
- Finnish and Swedish response generation.
- Actual or simulated handoff flow in the final application.
- Official submission export.
- End-to-end results for the organiser's five examples.
- Comparison of our assistant against the organiser baseline.

Component tests do not establish advice accuracy or production readiness.

## 3. Files

| File | Purpose |
|---|---|
| src/guidance.py | Validation, selection and citation functions |
| data/guidance.json | Questions, action templates and source metadata |
| guidance_preview.py | Manual preview; not an AI assessment |
| tests/test_guidance.py | Core behaviour and evidence validation |
| tests/test_business_guidance.py | Supplier-payment guidance selection |
| tests/test_sim_guidance.py | SIM and eSIM guidance selection |
| tests/test_mobile_guidance.py | Conditional mobile guidance |
| tests/test_sms_guidance.py | Bank-SMS thread explanation |
| DNA_JOURNEY_CHECKS.md | Five-example expectations and remaining checks |

The main app.py is not part of these guidance changes.

## 4. Journeys and audience

Official journeys:

- suspicious_message
- clicked_link
- suspicious_call
- breach_notice
- smb_incident

`unknown` is an internal fallback, not an official journey.

Audience is separate:

- consumer
- small_business

A journey label does not establish that an incident is malicious.

## 5. Main interface

```python
from src.guidance import GuidanceError, get_guidance_result

result = get_guidance_result(
    journey="suspicious_call",
    answers={"code_shared": "yes", "signal_lost": "no"},
    primary_action="contact_operator_support",
    secondary_actions=None,
    relevant_topics=None,
)
```

Returned internal structure:

```python
{
    "journey": "suspicious_call",
    "action_steps": [...],
    "citations": [...],
    "contacts": [...],
    "next_questions": [...],
}
```

An unrecognised journey uses fallback guidance and returns
`None` in the journey field.

This result is not the official submission JSON.

### Responsibilities of the caller

The AI/conversation integration must:

- Assess permitted incident evidence.
- Extract and normalise answers.
- Select justified primary and secondary actions.
- Propose relevant question topics in priority order.
- Provide incident-specific reasoning and uncertainty.
- Handle consent and escalation decisions.
- Produce advice in the user's language.

The selector does not verify that proposed actions are justified.

## 6. Questions and answers

```python
get_questions(
    journey,
    answers=None,
    relevant_topics=None,
)
```

Returns at most one configured unanswered question.

Without relevant_topics, no question is selected automatically.

Example:

```python
get_questions(
    "suspicious_call",
    answers={"money_transferred": "no"},
    relevant_topics=["money_transferred", "code_shared"],
)
```

This selects code_shared.

Use the official question-topic vocabulary, represented by
QUESTION_TOPICS in guidance.py.

For binary facts, normalise answers to:

- yes
- no
- not_sure

Other topics may contain short text.

The current validator accepts recognised topic keys and non-empty
strings. It does not enforce topic-specific answer semantics.

Missing information is not equivalent to no.
An uncertain answer is not an unanswered question.

For breach_notice, the self_initiated question specifically concerns
eSIM activation or transfer. Propose it only when that topic is relevant.

Never request actual passwords, card details or authentication codes.

## 7. Action selection

```python
get_action_steps(
    journey,
    answers,
    primary_action=None,
    secondary_actions=None,
)
```

Returns steps for explicitly selected actions.

No action proposal means no selected action guidance.

A reported installation, payment or shared code does not independently
cause this component to classify an incident.

Conditions refine selected guidance.

The component:

- Sorts urgent steps before non-urgent steps.
- Uses configured priorities within those groups.
- Removes duplicate step identifiers.
- Rejects no_action_needed combined with another action.

It does not detect every possible contradiction between actions.

Templates sometimes contain conditional language because journeys
cover multiple incident types. The final response needs contextual review.

## 8. Evidence and sources

Each step contains:

- evidence_type
- basis_note
- source_title
- source_url

### external_guidance

Requires an allowed official HTTPS URL, title and basis note.

The note describes source support, applicability and any team adaptation.

An authority page does not establish that the selected action is
appropriate for this particular incident.

### case_assessment

Used for no_action_needed.

source_title and source_url must be null.

The application must explain which incident-specific facts support
the assessment. A generic source cannot prove that the user is safe.

### prototype_policy

Used for decline_out_of_scope.

source_title and source_url must be null.

These are our prototype limitations, not statements endorsed by
DNA, Traficom or the police.

### Citations and contacts

get_citations(steps) returns unique URLs from selected external guidance.

get_contacts(journey) returns additional contact resources.

Do not treat all contact links as evidence citations.
Do not claim that displaying a link completes a human handoff.

URL validation checks format and allowed host.
It does not verify page availability, source relevance or advice correctness.

## 9. Privacy and consent

The guidance component does not enforce consent.

Before optional signals reach the AI or influence an assessment,
the integration must respect:

- consent.requires_consent
- consent.pre_granted

Request only relevant optional information and explain why it is needed.

If consent is refused, continue using permitted information.

Record the fields requested and signals actually used.

Do not store raw user input or secrets in Git or debug logs.

## 10. UI integration

Daniel should display:

1. The next action.
2. Incident-specific reasoning and uncertainty.
3. Relevant supporting steps.
4. Source titles and links beside external guidance.
5. Clear assessment or prototype-policy labels where applicable.
6. Appropriate human-support information.

guidance_preview.py demonstrates source presentation only.

Its action selection is manual.
Its current answers dictionary is empty, so it does not display
mobile steps requiring app_installed=yes.

Do not present the preview as a working AI assistant.

## 11. Languages

Configured question and guidance text is currently English.

The organiser's examples include Finnish, English and Swedish.
The five selected demonstration cases are Finnish.

Agree on reviewed translations or controlled language generation
before evaluation.

Preserve:

- Action meaning and urgency.
- Conditions and uncertainty.
- Source attribution.
- Privacy boundaries.
- Exact official identifiers in exported structured fields.

Do not translate action IDs or question-topic IDs.

## 12. Official submission adapter

The organiser's submission schema is the authority.

Required fields include:

- case_id
- risk_level
- primary_action
- advice_text
- escalation_required

The final adapter must combine guidance with assessment,
conversation, consent and escalation records.

Internal action_steps are dictionaries.
Exported steps must follow the official schema's string-array format.

Do not export internal fields as unsupported top-level properties.

advice_text must match the final advice actually shown to the user.

Use actual questions asked and signals used.
Do not invent confidence, consent or handoff records.

insufficient_information is not an allowed risk level.

Any confidence value is an estimate, not an evaluated probability
unless calibration has actually been assessed.

## 13. Data boundaries

Use only input fields permitted by the organiser's test-input schema.

Never pass these as incident evidence:

- ground_truth
- reference answers
- simulation.facts
- scenario-family labels
- hidden branches
- other evaluation-only metadata

Simulation facts become available only through simulated user replies.

The supplied synthetic guidance corpus is marked official=false.
Do not present it as official DNA or authority-endorsed advice.

Preserve the organiser's licences and attribution when reusing files.

## 14. Team handoff

| Member | Next responsibility |
|---|---|
| Elisavet | Guidance handoff, source review and review of integrated advice |
| Eelis | AI assessment, answer extraction, validation and permitted context |
| Daniel | Conversation UI, state, consent controls and module integration |
| Olga | Scenario execution, benign controls, evaluation and comprehension checks |
| Noel | Coordination, documentation, pitch and submission checklist |

The remaining assessment and UI interfaces are proposed until agreed
by their owners.

Do not claim that the whole system is implemented based on guidance tests.

## 15. Verification

From the repository root:

```bash
python -m pytest tests -q
```

Last reported result: 99 passed.

Manual preview:

```bash
python -m streamlit run guidance_preview.py
```

See DNA_JOURNEY_CHECKS.md for scenario expectations and limitations.

## 16. Remaining work

1. Agree on the assessment and UI integration contract.
2. Run one organiser case through the complete application.
3. Inspect evidence access, questions, actions, sources and language.
4. Run all five journeys and a labelled benign control.
5. Test consent refusal, uncertainty and escalation.
6. Record failures and development-evaluation results.
7. Generate and validate the official test predictions.
8. Prepare the final demo, setup instructions and submission materials.

The organiser's baseline result is not our assistant's result.
No end-to-end improvement has been established yet.