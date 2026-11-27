# AI assistance and application AI

## Original team development

According to the team's project description, AI tools assisted with understanding requirements, designing and implementing the prototype, explaining code, debugging, preparing tests and scenarios, documentation and presentation materials. A per-member, per-tool activity log was not supplied for this review; this document does not reconstruct one.

The application itself calls a locally configured hosted AI model through an OpenAI-compatible API. Provider settings are `AI_API_KEY`, `AI_MODEL` and `AI_BASE_URL`. The code includes context filtering, response validation, redaction, guidance selection and fallback handling. These controls are not guarantees of accuracy or anonymization.

## Portfolio preparation — 27 November 2026

ChatGPT assisted with inspecting the uploaded source snapshot, identifying outdated documentation and missing fixture attribution, updating README and configuration instructions, adding third-party notices, and packaging a separate copy. The team's Python code, tests, fixtures, requirements and Streamlit configuration were not changed.

The 420-test suite was executed successfully during this preparation. No new live AI assessment was run. Human review remains necessary before publication. No API keys, personal incident data or confidential input should be included in future records.
