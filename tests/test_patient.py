"""Tests that test runs respect the free limits and never loop."""

import pytest

from evals.patient import PAUSE, PatientSend, StopRun
from gateway.checkpoint import OutsideError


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
