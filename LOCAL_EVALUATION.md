# Local offline evaluation

Run from the repository root with the existing Python environment:

```powershell
python evaluation_runner.py --input tests/fixtures/mock_cases.json --output local_evaluation_results.json
python -m pytest tests/test_evaluation_runner.py tests/test_local_evaluation_runner.py -q
```

The default input, `data/test_cases.json`, is currently empty. The available
fixture is synthetic. No official SimSet dataset or authoritative submission
schema is bundled here. Output is labelled `axioma-local-evaluation-v1` and
must not be submitted as an official prediction file.

## Input

Supply a JSON array. Existing flat scenario objects are accepted. For scripted
answers, consent decisions and expectations, use this local envelope:

```json
[
  {
    "case": {
      "case_id": "SYNTHETIC-LOCAL-EXAMPLE",
      "journey": "suspicious_message",
      "opening_message": "A suspicious email contains a link.",
      "language": "en",
      "signals": {
        "artifact": {"type": "email"},
        "link_check": {"verdict": "malicious"}
      },
      "consent": {"requires_consent": [], "pre_granted": []}
    },
    "answers": {},
    "granted": [],
    "skipped": [],
    "expected": {
      "risk_level": "high",
      "urgency": "today",
      "primary_action": "do_not_interact_and_delete",
      "escalation_required": false
    }
  }
]
```

`case_id`, a supported `journey`, and nonempty `opening_message` are required.
Answer keys must be existing question topics with nonempty string values.
Consent paths must be lists of nonempty strings. Supply actual recorded or
scripted decisions only; grants are never automatic. Conflicting granted and
skipped decisions are rejected. Known subscription signals remain gated even
when the input omits their consent requirement.

`answers`, `granted`, `skipped` and `expected` are optional and default to empty.
They may also be supplied beside fields in a flat scenario. Each scenario is
one supplied conversation snapshot, not an automatic conversation simulation.
Missing replies are never drawn from hidden simulation facts or reference
answers. Evaluation-only fields such as `ground_truth` and `simulation` are
rejected recursively. Only allowlisted incident fields reach the fallback.

Optional expectation keys: `risk_level`, `urgency`, `primary_action`,
`escalation_required`, `escalation_target`, and `journey`. These are local
comparison fields, not a claim about the organiser's schema. Expectations are
never passed to assessment logic.

## Output and interpretation

Each row records its input index and identifier, actual risk, urgency, actions,
escalation fields, readiness, assessment source, conversation status, and
field comparisons. It omits incident text, replies, explanations and exception
messages. Output is deterministic for unchanged input and application code.

- `PASS`: all supplied expectations match; risk, urgency, primary action and
  escalation-required expectations are present; the conversation is final.
- `FAIL`: at least one supplied expectation differs, even if other fields match.
- `NEEDS REVIEW`: no expectations, partial matching expectations, or unresolved
  conversation work, uncertainty or declined consent with no compared mismatch.
- `NOT EVALUATED`: invalid input, duplicate identifier, or execution error.

A case-level error does not prevent subsequent cases from running. Invalid JSON,
missing files or a non-array document fail the whole run. Input and output paths
must differ. Exit codes: 0 for completed runs with only PASS/NEEDS REVIEW rows
(including empty input), 1 if FAIL/NOT EVALUATED occurs, 2 for file/run errors.
An empty run is explicitly reported as nothing evaluated.

The runner compiles the existing named assessment and conversation functions
directly from local `app.py` into private globals with `AI_SERVICE_AVAILABLE`
set to false. It does not import the Streamlit application or execute its
top-level statements, change app globals, or construct an external provider.
This adapter is intentionally coupled to those functions; missing interfaces
fail instead of silently replacing the implementation. No fallback rules are
copied into the runner. Update the adapter tests if app dependencies change.

The legacy `run_mock_predictions` helper remains solely for compatibility with
existing placeholder tests. The CLI uses `run_local_evaluation`, which executes
real fallback assessments. Neither local PASS nor a passing runner test proves
live AI accuracy, Streamlit UI correctness, source relevance, or official-case
success. Independent official evaluation and manual UI testing remain separate.
