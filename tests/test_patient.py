"""Tests that test runs respect the free limits and never loop."""

import pytest

from evals.patient import PAUSE, PatientSend, SavedSend, StopRun
from gateway.checkpoint import OutsideError, OutsideReply


def patient(*replies):
    queue, waits = list(replies), []

    def send(*args):
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    return PatientSend(send, waits.append, lambda: 0.0), waits, queue


def test_calls_are_spaced_out():
    send, waits, _ = patient("a", "b")
    assert (send(), send(), waits) == ("a", "b", [PAUSE])


def test_a_daily_limit_stops_at_once():
    send, _, queue = patient(OutsideError("limit", 900, "tokens per day"), "never sent")
    with pytest.raises(StopRun, match="tokens per day"):
        send()
    assert queue == ["never sent"]


def test_a_short_limit_is_waited_out_once_only():
    send, waits, _ = patient(OutsideError("limit", 20), "ok")
    assert send() == "ok" and 20 in waits
    send, _, queue = patient(*[OutsideError("limit", 20)] * 3)
    with pytest.raises(StopRun):
        send()
    assert len(queue) == 1


def test_only_exactly_the_same_request_is_reused(tmp_path):
    send, _, queue = patient(*[OutsideReply(text, 10, 5) for text in ("first", "second", "third", "fourth")])
    file, message = tmp_path / "replies.jsonl", [{"role": "user", "content": "Hi"}]

    def ask(model="m", messages=message, schema={}):
        return SavedSend(file, send)(model, messages, schema, 10, 1).text  # a new one each time, as after a restart

    assert [ask(), ask()] == ["first", "first"]
    assert ask(messages=[{"role": "user", "content": "Hi!"}]) == "second"
    assert ask(model="other") == "third"
    assert ask(schema={"type": "object"}) == "fourth"
    assert queue == []


def test_waiting_does_not_count_as_answer_time(tmp_path):
    send, waits, _ = patient(OutsideReply("a", 1, 1), OutsideReply("b", 1, 1))
    saved = SavedSend(tmp_path / "replies.jsonl", send)
    for text in ("one", "two"):
        saved("m", [{"role": "user", "content": text}], {}, 10, 1)
    assert waits == [PAUSE] and saved.extra_seconds == -PAUSE
