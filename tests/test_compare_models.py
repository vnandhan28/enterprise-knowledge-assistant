"""Tests for the small model comparison. No model is used."""

from evals import compare_models
from evals.questions import load_questions


def test_exact_p():
    assert compare_models.exact_p(0, 0) == 1
    assert compare_models.exact_p(5, 5) == 1
    assert round(compare_models.exact_p(6, 0), 3) == 0.031


def test_table_questions_are_found_from_their_evidence():
    tables = [q["id"] for q in load_questions("dev") if compare_models.needs_table(q)]
    assert len(tables) == 10 and "Q050" in tables and "Q001" not in tables
