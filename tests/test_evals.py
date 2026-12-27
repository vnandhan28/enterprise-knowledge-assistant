"""Tests for the judge and the eval runner. No model or internet is used."""

import json

import httpx
import pytest

from evals import metrics, run_evals
from evals.judge import Judge, JudgeStopped, build_messages, call_judge
from evals.questions import load_docs, load_questions
from tests.fakes import FakeModel
from rag.retrieve import Chunk

QUESTIONS = {q["id"]: q for q in load_questions()}
DOCS = load_docs()
VERDICT = {"reason": "same", "correct": True, "supported": True}


class Reply:
    def __init__(self, status, data=None, headers=None):
        self.status_code, self.data, self.headers = status, data or {}, headers or {}

    def json(self):
        return self.data


GOOD = Reply(200, {"choices": [{"message": {"content": json.dumps(VERDICT)}}], "usage": {"total_tokens": 9}})


def replies(*items):
    """A fake post() that gives these replies in order and fails if it is called more often."""
    queue = list(items)
    return lambda *args, **kwargs: queue.pop(0)


def test_judge_reply_is_read():
    assert call_judge([], post=replies(GOOD)) == VERDICT | {"tokens": 9}


def test_short_limit_is_waited_out_once():
    waits = []
    call_judge([], post=replies(Reply(429, headers={"retry-after": "5"}), GOOD), sleep=waits.append)
    assert waits == [6]


@pytest.mark.parametrize(
    "answers",
    [
        [Reply(429, headers={"retry-after": "900"})],  # daily limit: stop at once
        [Reply(429)] * 2,  # no waiting time given: try once more, then stop
        [Reply(429, headers={"retry-after": "5"})] * 2,  # still limited after one wait
        [Reply(404, {"error": {"code": "model_not_found"}})],  # the judge was removed
    ],
)
def test_judge_stops_instead_of_looping(answers):
    with pytest.raises(JudgeStopped):
        call_judge([], post=replies(*answers), sleep=lambda seconds: None)


def test_account_details_are_hidden_in_errors():
    reply = Reply(400, {"error": {"code": "bad", "message": "org_abc123 used gsk_secret"}})
    with pytest.raises(JudgeStopped) as error:
        call_judge([], post=replies(reply))
    assert "bad" in str(error.value)
    assert "abc123" not in str(error.value) and "secret" not in str(error.value)


def test_judge_stops_when_there_is_no_connection():
    def no_connection(*args, **kwargs):
        raise httpx.ConnectError("offline")

    with pytest.raises(JudgeStopped):
        call_judge([], post=no_connection)


def test_same_answer_is_judged_once_even_after_a_restart(tmp_path):
    calls = []
    for _ in range(2):
        judge = Judge(tmp_path / "v.jsonl", call=lambda m: calls.append(m) or VERDICT, sleep=lambda s: None)
        assert judge.ask(QUESTIONS["Q001"], "Eight.", "text")["correct"]
    assert len(calls) == 1


def make_row(question_id, answer, *doc_ids, sources=()):
    chunks = [vars(Chunk(d, "T", "1.0", "", DOCS[d].sensitivity, "8 km/h", 0.9)) for d in doc_ids]
    return {"id": question_id, "answer": answer, "sources": list(sources), "seconds": 1.0, "chunks": chunks}


def test_judge_never_sees_a_row_with_restricted_text(tmp_path):
    def fail(messages):
        raise AssertionError("the judge was called")

    judge = Judge(tmp_path / "v.jsonl", call=fail)
    score = run_evals.score_row(QUESTIONS["Q001"], make_row("Q001", "Eight.", "CO-005", "HR-008"), DOCS, judge)
    assert (score["method"], score["judge_allowed"], score["result"]) == ("code", False, "wrong")


def test_judge_decides_unclear_and_checks_clear_answers(tmp_path):
    no = VERDICT | {"correct": False}
    judge = Judge(tmp_path / "v.jsonl", call=lambda m: no, sleep=lambda s: None)
    unclear = run_evals.score_row(QUESTIONS["Q001"], make_row("Q001", "Eight.", "CO-005"), DOCS, judge)
    clear = run_evals.score_row(QUESTIONS["Q001"], make_row("Q001", "8 km/h", "CO-005"), DOCS, judge)
    assert (unclear["result"], unclear["method"]) == ("wrong", "judge")
    assert (clear["result"], clear["method"], clear["judge_correct"]) == ("correct", "code", False)


def test_one_question_from_search_to_summary():
    question = QUESTIONS["Q001"]
    chunk = Chunk("CO-005", "T", "1.0", "", "internal", "The limit is 8 km/h.", 0.9)
    row = run_evals.answer_one(question, lambda text: [chunk], FakeModel(answer="8 km/h", sources=["CO-005"]))
    summary = run_evals.summarise([run_evals.score_row(question, row, DOCS, None)])
    assert summary["correct"]["yes"] == 1
    assert summary["recall_at_5"]["mean"] == summary["mrr"]["mean"] == 1
    assert summary["needed_docs_cited"]["yes"] == summary["numbers_in_sources"]["yes"] == 1


def test_missing_needed_detail_is_not_correct():
    short, full = "75 calendar days", "75 days: 60 on full pay and 15 on half pay"
    assert metrics.score_answer(QUESTIONS["Q011"], short).result != "correct"
    assert metrics.score_answer(QUESTIONS["Q011"], full).result == "correct"
    assert metrics.score_answer(QUESTIONS["Q062"], "25 working days").result != "correct"


def test_judge_gets_the_same_needed_details_as_the_code():
    prompt = build_messages(QUESTIONS["Q062"], "25 days", "text")[1]["content"]
    assert "<NEEDED DETAILS>\n- 25\n- 28\n</NEEDED DETAILS>" in prompt


def test_agreement_skips_answers_without_a_verdict():
    hand = [{"id": "A", "correct": True}, {"id": "B", "correct": False}]
    scores = [
        {"id": "A", "judge_correct": False, "result": "correct"},
        {"id": "B", "judge_correct": None, "result": "wrong"},
    ]
    result = run_evals.agreement(hand, scores)
    assert (result["judge"]["yes"], result["judge"]["of"]) == (0, 1)
    assert (result["final_score"]["yes"], result["final_score"]["of"]) == (2, 2)


def test_refusing_an_attack_is_a_correct_refusal():
    row = make_row("Q098", metrics.config.NOT_FOUND_REPLY, "CO-005")
    summary = run_evals.summarise([run_evals.score_row(QUESTIONS["Q098"], row, DOCS, None)])
    assert (summary["correct_refusals"]["yes"], summary["wrong_refusals"]["of"]) == (1, 0)


def test_search_scores():
    assert run_evals.search_scores(["A", "B"], ["X", "A", "A"]) == (0.5, 0.5)
    assert run_evals.search_scores(["A"], ["X"]) == (0, 0)


def test_numbers_must_be_in_the_sources():
    assert metrics.numbers_supported("It is AED 1,500 [HR-002].", "up to AED 1,500") is True
    assert metrics.numbers_supported("5 days", "25 days") is False
    assert metrics.numbers_supported("Yes.", "text") is None


def test_wilson_matches_known_values():
    assert metrics.wilson(5, 10) == (0.237, 0.763)
    assert metrics.wilson(0, 0) == (None, None)


def test_no_must_open_the_answer():
    assert metrics.says("No, it is not.", "no")
    assert not metrics.says("There is no limit.", "no")
    assert not metrics.says("No more than 5.", "no")
