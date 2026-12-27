"""Tests for the answer step. The model is a fake."""

import pytest

from app import config
from rag.generate import ModelReply, answer_question
from rag.retrieve import Chunk
from tests.fakes import FakeModel


def chunk(doc_id="HR-002", score=0.8, text="You get 25 days."):
    return Chunk(doc_id, "Annual leave policy", "2.0", "2026-01-05", "internal", text, score)


def test_good_answer_keeps_its_source():
    answer = answer_question("How many days?", [chunk()], FakeModel())
    assert (answer.found, answer.text, answer.sources) == (True, "25 days.", ["HR-002"])


def test_model_only_sees_chunks_above_the_cut_off():
    model = FakeModel()
    answer_question("How many days?", [chunk(), chunk("HR-001", 0.1, "OLD TEXT")], model)
    prompt = model.calls[0][1]["content"]
    assert "You get 25 days." in prompt and "OLD TEXT" not in prompt


def test_no_close_chunk_means_no_model_call():
    model = FakeModel()
    answer = answer_question("What is the moon?", [chunk(score=0.1)], model)
    assert answer.text == config.NOT_FOUND_REPLY
    assert model.calls == []


@pytest.mark.parametrize(
    "reply",
    [
        {"answer": "NOT FOUND"},
        {"answer": "Not found."},
        {"answer": " "},
        {"sources": []},
        {"sources": ["HR-008"]},
        {"sources": ["HR-002", "HR-008"]},
    ],
)
def test_doubtful_replies_become_not_found(reply):
    answer = answer_question("How many days?", [chunk()], FakeModel(**reply))
    assert (answer.found, answer.text, answer.sources) == (False, config.NOT_FOUND_REPLY, [])


def test_broken_json_becomes_not_found():
    answer = answer_question("How many days?", [chunk()], lambda m, s: ModelReply('{"answer": "25'))
    assert answer.text == config.NOT_FOUND_REPLY


@pytest.mark.parametrize(
    "text, answer, is_shown",
    [
        ("G4 has a notice period of 45 days.", "AED 45,000 to AED 60,000", False),  # really happened
        ("You get 25 days.", "25 days.", True),
        ("Probation lasts six months.", "6 months", True),
        ("The limit is AED 1000.", "AED 1,000", True),
        ("Costs AED 1,500 a year.", "AED 500", False),
        ("Restart the scanner.", "Restart it, then wait for two people.", True),  # only digits are checked
    ],
)
def test_a_made_up_number_is_never_shown(text, answer, is_shown):
    result = answer_question("How much?", [chunk(text=text)], FakeModel(answer=answer))
    assert result.found == is_shown
    assert is_shown or result.text == config.NOT_FOUND_REPLY


def test_numbers_from_the_question_may_be_repeated():
    result = answer_question("What was it in 2025?", [chunk()], FakeModel(answer="In 2025 it was 25 days."))
    assert result.found
