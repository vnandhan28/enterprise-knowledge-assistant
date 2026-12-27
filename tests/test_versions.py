"""Tests for the rules that choose between old and new policy versions."""

import pytest

from rag.documents import document_paths, load_document
from rag.retrieve import Chunk
from rag.versions import mark_versions, right_version

MARKS = mark_versions([load_document(path) for path in document_paths()])


def test_exactly_the_six_old_policies_are_outdated():
    outdated = {doc_id for doc_id, mark in MARKS.items() if mark["status"] == "outdated"}
    assert outdated == {"FI-001", "HR-001", "HR-005", "HR-009", "IT-001", "SU-001"}


def kept(question):
    """Which of these are kept: old leave policy, new leave policy, and a document with one version."""
    chunks = [Chunk(d, "T", "1.0", "", "internal", "text", 0.9, **MARKS[d]) for d in ("HR-001", "HR-002", "CO-009")]
    return [chunk.doc_id for chunk in right_version(question, chunks)]


OLD, NEW, BOTH = ["HR-001", "CO-009"], ["HR-002", "CO-009"], ["HR-001", "HR-002", "CO-009"]


@pytest.mark.parametrize(
    "question, expected",
    [
        ("How many days of leave do I get?", NEW),
        ("How many days of leave do I get in 2026?", NEW),
        ("How many days of leave did I get in 2025?", OLD),
        ("What did the old annual leave policy say?", OLD),
        ("How many days did we get last year?", OLD),
        ("What changed in the annual leave policy?", BOTH),
        ("Compare annual leave in 2025 and 2026.", BOTH),
        ("What is the difference between the old and the new policy?", BOTH),
        # These words are not about old policies.
        ("Can I use my old password again?", NEW),
        ("How do I change my password?", NEW),
        ("Can I start earlier and leave earlier?", NEW),
    ],
)
def test_question_decides_the_version(question, expected):
    assert kept(question) == expected
