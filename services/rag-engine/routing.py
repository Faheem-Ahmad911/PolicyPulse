"""Infer which policy a question is about, so retrieval can be limited to it.

The travel wordings contain their own personal-accident and baggage sections, so an
unfiltered search often ranks them above the policy the user actually named.
When a question clearly names exactly one policy, we filter retrieval to it.
"""
import re

# Values are the exact `policy_name` payloads stored in Qdrant
_POLICY_PATTERNS: dict[str, re.Pattern[str]] = {
    "Motor Insurance": re.compile(r"\b(motor|car|vehicle|automobile|driver|driving)\b"),
    "Home Insurance": re.compile(r"\b(home|house|household|burglar\w*|housebreaking|dwelling)\b"),
    "Personal Accident Insurance": re.compile(r"\bpersonal[\s-]+accident\b"),
    "Domestic Air Travel": re.compile(r"\b(domestic (air )?travel|domestic flights?)\b"),
    "Policy Wording ScheduleEx. Countries": re.compile(r"\b(international|overseas|abroad|foreign) (travel|trips?)\b"),
}


def infer_policy(query: str) -> str | None:
    """Return the single policy a question names, or None if it names none or several."""
    text = query.lower()
    matches = [name for name, pattern in _POLICY_PATTERNS.items() if pattern.search(text)]
    return matches[0] if len(matches) == 1 else None
