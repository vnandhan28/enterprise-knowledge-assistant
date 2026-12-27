"""Finds out which version of a policy a question needs. Plain rules, no model.

Documents in the same department with the same title, apart from a year, are versions of one policy.
The highest version number is current and the others are outdated.
"""

import re
from collections import defaultdict

from rag.documents import Document

NO_END = 9999  # the current version has no end year

POLICY_WORDS = r"(?:policy|policies|rules?|versions?|limits?|bands?|scheme|guide)"
ASKS_FOR_OLD = re.compile(
    rf"\b(?:old|older|previous|former|earlier|outdated)(?: \w+){{0,3}} {POLICY_WORDS}\b"
    r"|\blast year\b|\bused to be\b",
    re.IGNORECASE,
)
ASKS_FOR_BOTH = re.compile(
    r"\b(?:what|how)\b.{0,60}\bchanged\b"
    r"|\b(?:old|previous)\b.{0,30}\b(?:new|current)\b|\b(?:new|current)\b.{0,30}\b(?:old|previous)\b",
    re.IGNORECASE,
)


def mark_versions(documents: list[Document]) -> dict[str, dict]:
    """Return {doc_id: status and years}. A version counts from its own year until the next one starts."""
    policies = defaultdict(list)
    for doc in documents:
        name = re.sub(r"\s*\b20\d\d\b", "", doc.title).strip().lower()
        policies[doc.department, name].append(doc)

    marks = {}
    for versions in policies.values():
        versions.sort(key=lambda doc: [int(part) for part in doc.version.split(".")])
        starts = [int(doc.updated_at[:4]) for doc in versions]
        for place, doc in enumerate(versions):
            is_last = place == len(versions) - 1
            marks[doc.doc_id] = {
                "status": "current" if is_last else "outdated",
                "from_year": 0 if place == 0 else starts[place],
                "until_year": NO_END if is_last else starts[place + 1],
            }
    return marks


def right_version(question: str, chunks: list) -> list:
    """Keep only the chunks from the version the question asks about. Without a hint: the current one."""
    if ASKS_FOR_BOTH.search(question):
        return chunks
    if ASKS_FOR_OLD.search(question):
        return [c for c in chunks if c.status == "outdated" or c.from_year == 0]
    years = [int(year) for year in re.findall(r"\b20\d\d\b", question)]
    if years:
        return [c for c in chunks if any(c.from_year <= year < c.until_year for year in years)]
    return [c for c in chunks if c.status == "current"]
