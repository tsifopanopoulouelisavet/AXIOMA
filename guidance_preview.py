"""Developer preview of guidance, questions and sources.

All facts, actions and relevant question topics are selected manually.
This is not an AI threat assessment or a live DNA service.
Use synthetic information only.
"""

import streamlit as st

from src.guidance import (
    GuidanceError,
    JOURNEYS,
    PRIMARY_ACTIONS,
    QUESTION_TOPICS,
    get_guidance_result,
)


# These topics can be represented as yes/no/not_sure.
# Other topics accept short synthetic text in this preview.
BINARY_TOPICS = {
    "credentials_entered",
    "card_details_entered",
    "code_shared",
    "money_transferred",
    "app_installed",
    "remote_access_given",
    "self_initiated",
    "signal_lost",
    "password_reused",
    "business_access",
    "user_safety",
}

ANSWER_LABELS = {
    None: "Not answered",
    "yes": "Yes",
    "no": "No",
    "not_sure": "Not sure",
}


def readable_name(value):
    """Display identifiers as readable labels."""
    return value.replace("_", " ").capitalize()


def action_label(value):
    """Keep no proposal distinct from a no-action assessment."""
    if value is None:
        return "No action proposed"

    return readable_name(value)


st.set_page_config(
    page_title="AXIOMA — Guidance preview",
    page_icon="🛡️",
)

st.title("Guidance, questions and sources")

st.warning(
    "Development preview: facts, actions and question topics are "
    "entered manually. This screen does not assess threats."
)

st.caption(
    "Use synthetic information only. Not a live DNA service. "
    "No security action or human handoff is performed."
)


# Separate widget keys prevent facts from one journey from being
# silently reused when another journey is selected.
journey = st.selectbox(
    "Test journey",
    options=JOURNEYS,
    format_func=readable_name,
    key="preview_journey",
)

action = st.selectbox(
    "Manually proposed action",
    options=[None, *PRIMARY_ACTIONS],
    format_func=action_label,
    key=f"{journey}:action",
)

st.caption(
    "'No action proposed' means the assessment has not supplied an "
    "action. 'No action needed' is a separate assessment choice."
)


st.subheader("Synthetic user answers")

provided_topics = st.multiselect(
    "Which topics have recorded answers?",
    options=QUESTION_TOPICS,
    format_func=readable_name,
    key=f"{journey}:provided_topics",
)

answers = {}

for topic in provided_topics:
    if topic in BINARY_TOPICS:
        value = st.selectbox(
            f"Recorded answer: {readable_name(topic)}",
            options=[None, "yes", "no", "not_sure"],
            format_func=lambda item: ANSWER_LABELS[item],
            key=f"{journey}:answer:{topic}",
        )

        # Missing is different from an explicit negative answer.
        if value is not None:
            answers[topic] = value

    else:
        value = st.text_input(
            f"Synthetic answer: {readable_name(topic)}",
            key=f"{journey}:answer:{topic}",
        ).strip()

        if value:
            answers[topic] = value

st.caption(
    "A topic is passed to guidance only when it has an answer. "
    "'Not sure' is recorded as uncertainty, not as 'No'."
)


st.subheader("Proposed question topics")

relevant_topics = st.multiselect(
    "Topics proposed for follow-up, in selection order",
    options=QUESTION_TOPICS,
    format_func=readable_name,
    key=f"{journey}:relevant_topics",
)

st.caption(
    "These topics are developer inputs. The guidance component "
    "selects at most one unanswered question from this list."
)


try:
    result = get_guidance_result(
        journey=journey,
        answers=answers,
        primary_action=action,
        relevant_topics=relevant_topics,
    )

except GuidanceError as error:
    st.error(f"Guidance could not be loaded: {error}")
    st.stop()


st.subheader("Next selected question")

if result["next_questions"]:
    question = result["next_questions"][0]

    st.info(question["text"])
    st.caption(f"Question topic: {question['id']}")

else:
    st.write(
        "No question selected. No topics were proposed, "
        "or the proposed topics already have recorded answers."
    )


st.subheader("Selected guidance")

if not result["action_steps"]:
    st.write(
        "No guidance steps selected. This is not a statement "
        "that the situation is safe."
    )

for number, step in enumerate(result["action_steps"], start=1):
    st.markdown(f"**Step {number}**")

    evidence_type = step["evidence_type"]

    if evidence_type == "case_assessment":
        st.caption("Assessment template — no assessment performed here")

    st.write(step["text"])

    if evidence_type == "external_guidance":
        st.caption("Basis: external security guidance")

        st.link_button(
            label=step["source_title"],
            url=step["source_url"],
        )

        with st.expander(
            f"What supports step {number}?"
        ):
            st.write(step["basis_note"])
            st.caption(
                "The wording is adapted by the project team. "
                "The source does not establish that this action "
                "is appropriate for every incident."
            )

    elif evidence_type == "case_assessment":
        st.info(
            "Incident-specific reasoning is required. These "
            "manually entered facts have not been assessed by "
            "this preview."
        )

        with st.expander(
            f"Assessment requirement for step {number}"
        ):
            st.write(step["basis_note"])

    elif evidence_type == "prototype_policy":
        st.caption("Basis: this prototype's own limitations")
        st.write(step["basis_note"])


with st.expander("Additional reporting and information links"):
    st.caption(
        "These are contact resources, not evidence for every "
        "selected action. Opening a link does not complete a handoff."
    )

    for contact in result["contacts"]:
        st.link_button(
            label=contact["label"],
            url=contact["url"],
        )


with st.expander("Developer inspection"):
    st.write("Inputs passed to guidance")

    st.json(
        {
            "journey": journey,
            "answers": answers,
            "primary_action": action,
            "relevant_topics": relevant_topics,
        }
    )

    st.write("Selected step identifiers")

    st.json(
        [
            step["id"]
            for step in result["action_steps"]
        ]
    )

    st.write("Selected evidence citations")
    st.json(result["citations"])