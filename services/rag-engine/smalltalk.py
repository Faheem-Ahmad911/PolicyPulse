"""Replies for greetings and questions about the assistant itself.

These never reach retrieval or the LLM: they have no answer in the policy wording,
and answering them locally saves Groq quota.
"""
import re

INTRO = (
    "Hello! I'm PolicyPulse. I answer questions about the UBL Insurers policy wordings for "
    "**Motor**, **Home**, **Personal Accident**, **Domestic Air Travel** and **International Travel** insurance.\n\n"
    "Ask me about cover, exclusions, conditions or how to claim, for example: "
    "*\"Is theft covered under home insurance?\"*"
)

_REPLIES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^(hi+|hello+|hey+|hiya|salam|assalam\w*( o alaikum)?|aoa|good (morning|afternoon|evening)|greetings)\W*$"), INTRO),
    (re.compile(r"^(thanks?|thank you|thx|ty|great|ok(ay)?|nice|cool)( (so much|a lot|very much))?\W*$"),
     "You're welcome! Ask me anything else about your policies."),
    (re.compile(r"^(bye|goodbye|see you|khuda hafiz|allah hafiz)\W*$"), "Goodbye! Come back any time you have a policy question."),
    (re.compile(r"^(who are you|what are you|what can you do|help|how (do|can) (i|you) use (this|you))\W*\??$"), INTRO),
]


def smalltalk_reply(query: str) -> str | None:
    """Return a canned reply when the whole message is small talk, otherwise None."""
    text = re.sub(r"\s+", " ", query.strip().lower())
    for pattern, reply in _REPLIES:
        if pattern.match(text):
            return reply
    return None
