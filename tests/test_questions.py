"""Checks that the evaluation questions match the documents."""

from collections import Counter

from evals import questions


def test_questions_match_the_documents():
    assert questions.check_all(questions.load_questions()) == {}


def test_split_is_40_dev_and_60_test_with_every_type_in_both():
    assert Counter(q["split"] for q in questions.load_questions()) == {"dev": 40, "test": 60}
    for split in ("dev", "test"):
        assert {q["type"] for q in questions.load_questions(split)} == set(questions.TYPES)


def test_dev_and_test_share_no_source_text_except_job_grade_rows():
    # Rows of the job grades table are only used to look up a grade. Different facts are tested.
    shared = questions.shared_between_splits(questions.load_questions(), questions.load_docs())
    assert all(quote.startswith("HR-007: | G") for quote in shared)


def test_changed_policy_questions_store_the_outdated_rule():
    by_id = {q["id"]: q for q in questions.load_questions()}
    assert all(by_id[f"Q{number:03}"]["outdated"] for number in range(61, 71))
