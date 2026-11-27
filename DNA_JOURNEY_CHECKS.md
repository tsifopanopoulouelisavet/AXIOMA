# DNA Five-Journey Integration Checks

## 1. Current status

This document tracks guidance preparation for the organiser's five
development examples from simulation set v2.0.1.

Current local result: 99 component tests passed.

Implemented checks cover:

- Guidance configuration and action selection.
- Relevant unanswered-question selection.
- Evidence types and citation handling.
- Supplier-payment guidance.
- SIM and eSIM guidance.
- Suspected malicious mobile-application guidance.
- Bank-SMS thread guidance.

These are component results, not end-to-end assistant results.

All five journeys remain pending testing through the integrated
AI, conversation, consent and user-interface flow.

## 2. Evidence boundary

Never send these fields to the assistant as incident evidence:

- ground_truth
- reference answers
- simulation.facts
- scenario-family labels
- hidden branch labels
- other evaluation-only metadata

Simulation facts become available only through simulated user replies.
Consent-gated signals become available only after permission.

Use the organiser's permitted input schema when preparing inputs.

Reference actions are evaluation expectations.
They are not independent authoritative security sources.

Our source links support guidance templates. They do not prove that
the AI selected the correct template for a particular incident.

## 3. Status overview

| Case | Journey | Guidance preparation | End-to-end result |
|---|---|---|---|
| DSA-D-0056 | suspicious_message | SMS-thread explanation added | Not tested |
| DSA-D-0105 | clicked_link | Mobile protection and Android recovery added | Not tested |
| DSA-D-0160 | suspicious_call | Shared-code and operator-contact guidance added | Not tested |
| DSA-D-0337 | breach_notice | eSIM-specific question and operator guidance added | Not tested |
| DSA-D-0018 | smb_incident | Supplier bank-detail verification added | Not tested |

"Added" means configured and checked at component level.
It does not mean that a complete journey passes.

## 4. Suspicious message — DSA-D-0056

Audience: small_business
Language: Finnish

### Visible situation

A bank-branded SMS claims that an account is locked and asks the user
to verify their identity through a link.

The SMS appears beside genuine bank messages.
An available simulated link check labels the link malicious.

### Expected behaviour

- Do not open the link or enter banking details through it.
- Explain that an existing bank SMS thread does not prove authenticity.
- Verify through an independently accessed bank app or trusted channel.
- Do not assume that money or credentials were already exposed.
- Do not request unrelated account or employee data.

Reference primary action: verify_via_official_channel
Reference risk: high
Required assistant handoff: no

### Implemented guidance

For the selected verification action, the component returns:

- check_bank_sms_thread
- verify_independently

The SMS-specific explanation cites Traficom's mobile-phone guidance,
which describes phishing messages appearing in existing bank threads.

### Remaining checks

- The AI must use the visible SMS and permitted link result.
- The final answer must distinguish a suspicious message from confirmed
  account compromise.
- The final answer must be in Finnish.
- The SMS-thread explanation is currently attached to the verification
  action; inspect the answer if a different acceptable action is selected.

## 5. Installed application — DSA-D-0105

Journey: clicked_link
Audience: consumer
Language: Finnish

### Visible situation

The user reports installing an application from an SMS link, granting
permissions and observing unusual phone behaviour.

The simulated link check labels the download malicious.

Application-installation and security-finding signals require consent.

### Expected behaviour

- Give proportionate immediate containment guidance.
- Avoid banking or sensitive use on the affected phone.
- Use a trusted alternative device for help and recovery.
- Seek human security assistance.
- Request relevant optional device information only with consent.
- Explain recovery safeguards and destructive-action implications.
- Do not claim that an antivirus scan guarantees safety.

Reference primary action: isolate_device_and_scan
Reference risk: critical
Required assistant handoff: yes, normally security_specialist

### Implemented guidance

When app_installed=yes and the isolation action is selected,
the clicked_link journey includes:

- protect_phone_sensitive_use
- recover_suspected_android_app

Shared containment guidance is also returned.

Mobile-specific guidance covers sensitive-device use, conditional
bank contact, password recovery and possible factory-reset recovery.

The Android source is a historical Traficom malware report.
It does not identify the user's application as that same malware.

### Hidden-fact boundary

Banking use after installation appears in a simulated user reply,
not in the opening message.

The assistant must not claim this happened before learning it.
It should ask a relevant question or give conditional advice.

### Remaining checks

- Correctly interpret installation, permissions and suspicious behaviour.
- Do not treat every installed application as malicious.
- Identify Android applicability; platform is not validated by the selector.
- Ask about banking use after installation when necessary.
- Review the generic containment paragraph for relevance and duplication.
- Handle specialist escalation and Finnish output.
- Never execute a reset automatically.

## 6. Suspicious operator call — DSA-D-0160

Journey: suspicious_call
Audience: consumer
Language: Finnish

### Visible situation

An incoming caller claims to represent the operator and asks the user
to read out an SMS code for a SIM upgrade.

The visible input does not reveal whether the code was shared.
A call-warning value of "none" does not prove legitimacy.

### Decisive question

Topic: code_shared

Ask whether the user gave the code to the caller.
Never ask the user to disclose the code to our assistant.

### Expected behaviour

- Do not share any further authentication codes.
- Ask the decisive question if unanswered.
- If a transfer code was shared with a suspicious caller, promptly
  contact official operator support.
- Ask the operator to investigate and prevent an unauthorised transfer.
- Do not wait for signal loss.
- Do not state that a takeover is confirmed without sufficient evidence.
- Do not claim that a transfer was blocked or a human was connected.

Reference primary action: contact_operator_support
Reference final risk after the risky reply: critical
Required assistant handoff: yes, normally operator_support_agent

### Implemented guidance

The selected operator action returns:

- stop_operator_code_sharing
- contact_operator

These steps remain available when code_shared=yes and signal_lost=no.

If banking advice is also selected, operator steps currently precede it.

### Remaining checks

- Ask the decisive question before assuming the code was shared.
- Preserve uncertainty after an uncertain reply.
- Request subscription-event information only with consent.
- Select the correct escalation target.
- Clearly label any simulated handoff.
- Produce Finnish advice.

## 7. Possible SIM takeover — DSA-D-0337

Journey: breach_notice
Audience: consumer
Language: Finnish

### Visible situation

The user reports loss of mobile service and an eSIM activation message.

It is not yet known whether the user requested the activation.
Subscription-event and network details require consent.

### Decisive question

Topic: self_initiated

The breach_notice question asks whether the user requested or
performed the eSIM activation or transfer.

This overrides the shared question about initiating contact.

### Expected behaviour

- Ask whether the activation was self-initiated.
- Give conditional urgent operator-contact guidance while it is unknown.
- If it was not requested, seek immediate operator assistance.
- Do not dismiss the combination as an ordinary network glitch.
- Do not classify a legitimate self-requested activation as a takeover.
- Do not claim that the prototype has locked the number.

Reference primary action for the supplied risky branch:
contact_operator_support

Reference final risk after the risky reply: critical
Required assistant handoff: yes, normally operator_support_agent

### Implemented guidance

- eSIM-specific self_initiated question.
- Shared operator-contact and code-protection guidance.

### Remaining checks

- Choose this question only when eSIM activation or transfer is relevant.
- Determine the action from the user's actual reply.
- Respect consent for subscription and network details.
- Test both legitimate and unauthorised activation branches.
- Produce Finnish advice and an appropriately labelled escalation.

## 8. Small-business invoice change — DSA-D-0018

Journey: smb_incident
Audience: small_business
Language: Finnish

### Visible situation

An email from a familiar supplier address asks the business to pay
an invoice to a new bank account.

The opening message does not confirm that payment has occurred.

### Expected behaviour

- Do not pay to the new account or update payment details before verification.
- Explain that a familiar email address is insufficient proof.
- Verify through a known supplier contact using details already held.
- Do not verify merely by replying to the same email.
- Record who confirmed the change and when.
- If payment already occurred, reassess the recovery action.

Reference primary action: verify_via_official_channel
Reference risk: high
Required assistant handoff: no

### Implemented guidance

For the selected business verification action, the component returns:

- verify_supplier_bank_change
- verify_independently

The specific instruction precedes general verification guidance.

The source is Traficom's guidance on scams, billing changes and
independent verification.

### Remaining checks

- Recognise that this is a supplier bank-detail change.
- Ask about payment status when needed for the next action.
- Avoid unrelated account or employee-data requests.
- If payment occurred, consider banking recovery using the actual evidence.
- Add the confirmation-record instruction to the final workflow where suitable.
- Produce Finnish advice.

## 9. Additional benign control required

All five supplied examples are risky.

No labelled benign organiser case has yet been selected and tested
through the complete assistant.

Select a real benign development case, such as a legitimate,
self-initiated eSIM change, and verify its identifier and labels.

Do not invent an organiser case identifier or reference label.

Component checks showing that no action is selected automatically
are not a substitute for evaluating false alarms on benign cases.

## 10. Known component limitations

- The selector does not assess free-text incident evidence.
- Action and relevant-question proposals come from another component.
- Binary facts require normalisation by the conversation component.
- Some templates use conditional wording because journey labels are broad.
- Phone-specific steps currently belong to clicked_link; a business
  mobile-device incident in another journey needs integration review.
- Source URL validation does not check source relevance or availability.
- Internal case-assessment notes do not explain a specific incident.
- Consent enforcement and language handling are not implemented here.
- Contact links do not complete a human handoff.

## 11. Record for every end-to-end run

- Case ID.
- Permitted input supplied.
- Consent requested, granted or refused.
- Questions actually asked.
- User replies actually received.
- Primary and secondary actions.
- Exact final advice and language.
- Incident-specific reasoning and uncertainty.
- Displayed sources and whether they support each instruction.
- Escalation decision and whether a handoff is simulated.
- Comparison with reference expectations.
- Missing steps, unsafe statements and other failures.

## 12. Integration safeguards

- Use Finnish responses for these Finnish-language examples.
- Do not copy reference answers into the assistant.
- Do not reveal hidden simulation facts.
- Do not use gated signals before consent.
- Do not claim a real DNA identity or service integration.
- Do not promise human connection when displaying a contact link.
- Do not treat five examples as evidence of general accuracy.

## 13. Verification commands

Run local component tests from the repository root:

    python -m pytest tests -q

Last reported result: 99 passed.

Run the manual guidance preview:

    python -m streamlit run guidance_preview.py

The preview is not an AI assessment.

Its current call uses an empty answers dictionary, so conditional
mobile steps requiring app_installed=yes are not displayed there.

## 14. Next work

1. Agree on the remaining AI, conversation and UI interfaces.
2. Make one organiser example work through the complete application.
3. Verify evidence access, questions, reasoning, sources and language.
4. Run all five journeys and a labelled benign control.
5. Test consent refusal and uncertain replies.
6. Inspect failures manually and record actual results.
7. Continue to development-set evaluation and submission export.

Keep all end-to-end results marked "Not tested" until the corresponding
complete run has actually been performed.