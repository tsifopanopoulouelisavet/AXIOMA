"""Consent state helpers for the AXIOMA prototype."""


def record_consent(granted, skipped, field, approved):
    """Record a user's explicit consent decision."""
    granted = list(granted)
    skipped = list(skipped)

    if approved:
        if field not in granted:
            granted.append(field)
        if field in skipped:
            skipped.remove(field)
    else:
        if field not in skipped:
            skipped.append(field)
        if field in granted:
            granted.remove(field)

    return granted, skipped


def build_consent_view(consent, granted):
    """Return consent metadata reflecting actual approved fields."""
    result = {
        "requires_consent": list(consent.get("requires_consent") or []),
        "pre_granted": list(consent.get("pre_granted") or []),
    }

    allowed = set(result["pre_granted"]) | set(granted)

    result["pre_granted"] = [
        field for field in allowed
        if isinstance(field, str)
    ]

    return result
