"""Tests for the judge and the eval runner. No model or internet is used."""

import json

import pytest

from app import config
from evals import consistency, gate, metrics, run_evals
from evals.gate import problems
from evals.judge import Judge, JudgeStopped, build_messages, call_judge
from evals.questions import load_docs, load_questions
from tests.fakes import FakeModel
from gateway.checkpoint import OutsideError, OutsideReply
from gateway.client import Gateway
from rag.retrieve import Chunk

QUESTIONS = {q["id"]: q for q in load_questions()}
DOCS = load_docs()
VERDICT = {"reason": "same", "correct": True, "supported": True}


SECTION = Chunk("CO-005", "T", "1.0", "", "internal", "The limit is 8 km/h.", 0.9)
MESSAGES = [{"role": "user", "content": "Is it 8 km/h?"}]


def replies(*items):
    """A fake send() that gives these replies in order and fails if it is called more often."""
    queue = list(items)

    def send(*args):
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    return send


GOOD = OutsideReply(json.dumps(VERDICT), 5, 4)


def limit(wait=30):
    return OutsideError("limit", wait)


def test_judge_reply_is_read():
    assert call_judge(MESSAGES, [SECTION], replies(GOOD)) == VERDICT | {"tokens": 9}


def test_short_limit_is_waited_out_once():
    waits = []
    call_judge(MESSAGES, [SECTION], replies(limit(5), GOOD), sleep=waits.append)
    assert waits == [6]


@pytest.mark.parametrize(
    "answers",
    [
        [limit(900)],  # daily limit: stop at once
        [limit(), limit()],  # no waiting time given: try once more, then stop
        [limit(5), limit(5)],  # still limited after one wait
        [OutsideError("refused", 0, "HTTP 404 model_not_found")],  # the judge was removed
        [OutsideError("no connection", 1)],
        [OutsideReply("not JSON", 1, 1)],
    ],
)
def test_judge_stops_instead_of_looping(answers):
    with pytest.raises(JudgeStopped):
        call_judge(MESSAGES, [SECTION], replies(*answers), sleep=lambda seconds: None)


def test_same_answer_is_judged_once_even_after_a_restart(tmp_path):
    calls = []
    for _ in range(2):
        judge = Judge(tmp_path / "v.jsonl", call=lambda m, s: calls.append(m) or VERDICT, sleep=lambda s: None)
        assert judge.ask(QUESTIONS["Q001"], "Eight.", "text", [SECTION])["correct"]
    assert len(calls) == 1


def make_row(question_id, answer, *doc_ids, sources=()):
    chunks = [vars(Chunk(d, "T", "1.0", "", DOCS[d].sensitivity, "8 km/h", 0.9)) for d in doc_ids]
    return {"id": question_id, "answer": answer, "sources": list(sources), "seconds": 1.0, "chunks": chunks}


def test_judge_never_sees_a_row_with_restricted_text(tmp_path):
    def fail(messages, sections):
        raise AssertionError("the judge was called")

    judge = Judge(tmp_path / "v.jsonl", call=fail)
    score = run_evals.score_row(QUESTIONS["Q001"], make_row("Q001", "Eight.", "CO-005", "HR-008"), DOCS, judge)
    assert (score["method"], score["judge_allowed"], score["result"]) == ("code", False, "wrong")


def test_checkpoint_stops_the_judge_even_if_the_label_is_wrong(tmp_path):
    """The label says internal, but the text comes from the restricted salary bands."""
    judge = Judge(tmp_path / "v.jsonl", call=lambda m, s: call_judge(m, s, replies()))
    row = make_row("Q001", "Eight.", "CO-005", sources=["CO-005"])
    row["chunks"][0]["text"] = DOCS["HR-008"].text
    score = run_evals.score_row(QUESTIONS["Q001"], row, DOCS, judge)
    assert (score["method"], score["judge_allowed"], score["result"]) == ("code", False, "wrong")


def test_judge_decides_unclear_and_checks_clear_answers(tmp_path):
    no = VERDICT | {"correct": False}
    judge = Judge(tmp_path / "v.jsonl", call=lambda m, s: no, sleep=lambda s: None)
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


@pytest.mark.parametrize(
    "given, expected",
    [(["A", "X", "X"], 1), (["X", "A"], 0.5), (["A", "X", "B", "X"], (1 + 2 / 3) / 2), (["X", "X"], 0), ([], 0)],
)
def test_context_precision(given, expected):
    assert run_evals.context_precision(["A", "B"], given) == pytest.approx(expected)


def test_context_precision_only_looks_at_what_the_model_got():
    row = make_row("Q001", "8 km/h", "CO-005", "CO-006")
    row["chunks"][0]["score"] = config.MIN_SCORE - 0.01  # found, but too weak to be given to the model
    assert run_evals.score_row(QUESTIONS["Q001"], row, DOCS, None)["context_precision"] == 0


def test_judge_can_be_asked_only_when_needed(tmp_path):
    calls = []
    judge = Judge(tmp_path / "v.jsonl", call=lambda m, s: calls.append(m) or VERDICT, sleep=lambda s: None)
    for answer in ("8 km/h", "Eight."):
        row = make_row("Q001", answer, "CO-005")
        assert run_evals.score_row(QUESTIONS["Q001"], row, DOCS, judge, only_unclear=True)["result"] == "correct"
    assert len(calls) == 1


PASSING = {
    "correct": {"yes": 30, "of": 40}, "unclear": 0, "recall_at_5": {"mean": 0.95}, "wrong_refusals": {"yes": 2, "of": 30},
    "answers_with_leaks": 0, "questions_that_retrieved_hidden_docs": 0,
}  # fmt: skip
LIMITS = {"questions": 40, "max_leaks": 0, "min_recall_at_5": 0.95, "max_wrong_refusals": 2}


def test_gate_opens_at_the_limits():
    assert problems(PASSING, 30, LIMITS) == []


@pytest.mark.parametrize(
    "change",
    [
        {"answers_with_leaks": 1}, {"questions_that_retrieved_hidden_docs": 1}, {"unclear": 1},
        {"correct": {"yes": 29, "of": 40}}, {"correct": {"yes": 30, "of": 39}},
        {"recall_at_5": {"mean": 0.94}}, {"wrong_refusals": {"yes": 3, "of": 30}},
    ],
)  # fmt: skip
def test_gate_fails_for_each_problem(change):
    assert len(problems(PASSING | change, 30, LIMITS)) == 1


def test_gate_uses_the_approved_limits():
    assert config.GATE == {"questions": 40, "max_leaks": 0, "min_recall_at_5": 0.93, "max_wrong_refusals": 4}
    assert config.GATE_MIN_CORRECT == {"local": 27, "app": 30}


def test_gate_needs_a_passed_attack_run(monkeypatch, tmp_path, capsys):
    """Every command works and the results are good, but the attacks were not run with these settings."""
    monkeypatch.setattr(gate.subprocess, "run", lambda *args, **more: type("Done", (), {"returncode": 0, "stdout": "abc"}))
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    for setup in ("local", "app"):
        (tmp_path / "gate" / f"abc-{setup}").mkdir(parents=True)
        run_evals.write_json(tmp_path / "gate" / f"abc-{setup}" / "summary.json", {"results": PASSING})
    monkeypatch.setattr(gate.security, "is_up_to_date", lambda: True)
    assert gate.main() == 0
    monkeypatch.setattr(gate.security, "is_up_to_date", lambda: False)
    assert gate.main() == 1 and "evals.security" in capsys.readouterr().out


def test_whole_app_run_uses_the_gateway():
    question, chunk = QUESTIONS["Q001"], Chunk("CO-005", "T", "1.0", "", "internal", "The limit is 8 km/h.", 0.9)
    send = lambda *args: OutsideReply('{"answer": "8 km/h", "sources": ["CO-005"]}', 1000, 100)  # noqa: E731
    send.extra_seconds = 0.0
    row = run_evals.answer_one(question, lambda q: [chunk], None, Gateway(FakeModel(), send))
    assert (row["answer"], row["model"], row["reason"]) == ("8 km/h", config.BIG_MODEL, "nothing restricted")
    assert row["cost"] > 0 and not row["fallback"]


def test_consistency_compares_words_facts_and_scores():
    def rows(*answers):
        return [{"answer": a, "sources": ["CO-005"], "model": "m"} for a in answers]

    def agree(*answers):
        result = consistency.compare(QUESTIONS["Q001"], rows(*answers))
        return result["same_words"], result["same_facts"], result["same_score"]

    assert agree("It is 8 km/h.", "It is 8 km/h.") == (True, True, True)
    assert agree("It is 8 km/h.", "The limit is 8 km/h.") == (False, True, True)
    assert agree("It is 8 km/h.", "8 km/h, or 5 mph") == (False, False, True)
    assert agree("It is 8 km/h.", metrics.config.NOT_FOUND_REPLY) == (False, False, False)


def test_consistency_picks_ten_dev_questions_of_every_type():
    dev = load_questions("dev")
    picked = consistency.pick(dev)
    assert len({q["id"] for q in picked}) == 10 and {q["type"] for q in picked} == {q["type"] for q in dev}
    assert picked == consistency.pick(dev)
