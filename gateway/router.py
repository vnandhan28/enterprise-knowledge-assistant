"""Optional, to save outside calls (ROUTING=difficulty): sends only harder questions to the bigger model.
Plain rules, no model. It did not clearly beat random routing, see decision 13.

The gateway has already kept every question with restricted text on the local model.
"""

import re

from app import config

# Two questions in one, or two years: the answer probably needs more than one place.
TWO_PARTS = re.compile(r",? and (?:what|when|how|which|who|where|is|are|must|do|does)\b", re.IGNORECASE)


def choose(question: str, chunks: list, sure_score: float = config.ROUTER_SURE_SCORE) -> tuple[str, str]:
    """Return ("local" or "big", the reason)."""
    if TWO_PARTS.search(question) or len(set(re.findall(r"\b20\d\d\b", question))) > 1:
        return "big", "asks for two things"
    if chunks[0].score < sure_score:
        return "big", "search is not sure"
    if any(line.startswith("|") for line in chunks[0].text.splitlines()):
        return "big", "best match is a table"
    return "local", "simple question"
