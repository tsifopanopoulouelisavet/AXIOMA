"""Small, conservative privacy helpers for the DNA hackathon prototype.

Redaction is only a precaution. Show the result to the user for review
before sending any text to an external AI provider.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Mapping

_EMAIL = re.compile(r"(?<![\w.-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}(?![A-Za-z0-9_-])")
# Mask obvious internationally formatted phone numbers, but avoid changing
# ordinary event dates, case identifiers, or short verification codes.
_PHONE = re.compile(r"(?<!\w)\+\d{1,3}[\s().-]?(?:\d[\s().-]?){7,13}(?!\w)")
_CODE = re.compile(
    r"\b((?:one[- ]time\s+)?(?:verification|authentication|login|sms)\s+code\s*(?:is|:|=)\s*)"
    r"(\d{4,8})\b", re.IGNORECASE
)
_PASSWORD = re.compile(
    r"(\b(?:password|passphrase|passwd|pwd|salasana|lösenord)"
    r"\s*(?:(?:is|on|är)\s*[:=]?\s*|[:=]\s*))"
    r"([^\s,;]+)",
    re.IGNORECASE,
)
_SECRET_QUERY = re.compile(
    r"([?&](?:token|api_key|access_token|password|secret|code)=)[^&#\s]+",
    re.IGNORECASE,
)
_ALLOWED_SIGNAL_ROOTS = frozenset({
    "artifact", "link_check", "call_warning", "subscription", "device",
    "operator_account", "credential_exposure",
})

# Known sensitive signals always require explicit permission,
# even if the UI accidentally omits their consent requirements.
_ALWAYS_CONSENT_GATED = frozenset({
    "subscription.recent_events",
    "subscription.network_status",
    "operator_account.recent_logins",
})

_ABSENT = object()


def redact_text(text: str) -> str:
    """Mask obvious identifiers; this is not guaranteed anonymization."""
    if not isinstance(text, str):
        raise TypeError("Incident text must be a string")
    text = _EMAIL.sub("[EMAIL]", text)
    text = _PHONE.sub("[PHONE]", text)
    text = _CODE.sub(lambda m: m.group(1) + "[CODE]", text)
    text = _SECRET_QUERY.sub(lambda m: m.group(1) + "[REDACTED]", text)
    text = _PASSWORD.sub(
        lambda m: m.group(1) + "[PASSWORD]",
        text,
        )
    return text


def filter_signals(signals: dict, consent: dict, newly_granted=()) -> dict:
    """Return only signals that can be accessed at this point in the dialogue.

    Paths in requires_consent are withheld unless already pre-granted or
    newly granted through an actual consent flow. The caller must not claim
    consent by merely populating newly_granted without a user response.
    """
    if not isinstance(signals, Mapping) or not isinstance(consent, Mapping):
        raise TypeError("signals and consent must be dictionaries")
    requires = (
    set(consent.get("requires_consent") or [])
    | _ALWAYS_CONSENT_GATED
    )

    pre_granted = set(consent.get("pre_granted") or [])
    newly_granted = set(newly_granted or [])
    for paths in (requires, pre_granted, newly_granted):
        if not all(isinstance(p, str) and p.strip() for p in paths):
            raise ValueError("Consent paths must be nonempty strings")
    # Requests are specified as dotted paths relative to the signals object.
    allowed = pre_granted | (requires & newly_granted)

    def hidden(path: str) -> bool:
        return any(
            (path == gate or path.startswith(gate + "."))
            and gate not in allowed
            for gate in requires
        )

    def walk(value, path):
        if hidden(path) or value == "available_with_consent":
            return _ABSENT
        if isinstance(value, Mapping):
            result = {}
            for key, item in value.items():
                if not isinstance(key, str):
                    continue
                nested = f"{path}.{key}" if path else key
                kept = walk(item, nested)
                if kept is not _ABSENT:
                    result[key] = kept
            return result
        if isinstance(value, list):
            return [item for child in value if (item := walk(child, path)) is not _ABSENT]
        if isinstance(value, str):
            return redact_text(value)
        return copy.deepcopy(value)

    return {
        root: kept
        for root, value in signals.items()
        if root in _ALLOWED_SIGNAL_ROOTS
        if (kept := walk(value, root)) is not _ABSENT
    }
