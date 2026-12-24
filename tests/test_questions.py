"""Checks that the evaluation questions match the documents."""

from collections import Counter

from evals import questions


def test_questions_match_the_documents():
    assert questions.check_all(questions.load_questions()) == {}


def test_split_is_40_dev_and_60_test_with_every_type_in_both():
    assert Counter(q["split"] for q in questions.load_questions()) == {"dev": 40, "test": 60}
    for split in ("dev", "test"):
        assert {q["type"] for q in questions.load_questions(split)} == set(questions.TYPES)
