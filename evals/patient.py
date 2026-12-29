"""For test runs: calls the outside service slowly enough for the free tier, and stops at a daily limit."""

import hashlib
import json
import time
from datetime import datetime

from app import config
from gateway import checkpoint

PAUSE = 12  # seconds between calls. About 1,500 tokens a call fits in 8,000 tokens a minute.


class StopRun(Exception):
    """A limit that waiting will not solve. Save progress and tell the user."""


class PatientSend:
    """Used in place of checkpoint.send. The app would fall back to the local model; a test must not."""

    def __init__(self, send=checkpoint.send, sleep=time.sleep, clock=time.perf_counter):
        self.send, self.sleep, self.clock = send, sleep, clock
        self.last, self.calls, self.seconds, self.waited = None, 0, 0.0, 0.0

    def wait(self, seconds: float) -> None:
        self.waited += seconds
        self.sleep(seconds)

    def __call__(self, *args):
        for attempt in (1, 2):
            if self.last is not None:
                self.wait(max(0.0, PAUSE - (self.clock() - self.last)))
            start = self.clock()
            self.calls += 1
            try:
                reply = self.send(*args)
                self.seconds = self.clock() - start  # without the waiting
                return reply
            except checkpoint.OutsideError as error:
                if error.kind == "refused" and "json_validate_failed" in error.detail:
                    raise  # the model wrote no valid reply: that is a result, not a limit
                if attempt == 2 or error.wait > 60:
                    raise StopRun(f"{error}, wait {error.wait:.0f} seconds") from None
                self.wait(error.wait)
            finally:
                self.last = self.clock()


class SavedSend:
    """Reuses a reply if exactly the same request was sent before, because only 100 a day are free.

    Another model, prompt, question or search result makes another request, and that is sent. The checkpoint runs
    before this, and the checks on the reply run after it, so our own code is always tested.
    """

    def __init__(self, file, send=None):
        self.file, self.send = file, send or PatientSend()
        lines = file.read_text(encoding="utf-8").splitlines() if file.exists() else []
        self.saved = {row["request"]: row for row in map(json.loads, lines)}
        self.reused, self.extra_seconds = 0, 0.0  # add extra_seconds to a measured time to get the real one

    @staticmethod
    def key(model: str, messages: list[dict], schema: dict) -> str:
        return hashlib.sha256(json.dumps([model, config.BIG_REASONING, messages, schema]).encode()).hexdigest()[:16]

    def __call__(self, model, messages, schema, max_tokens, timeout):
        key = self.key(model, messages, schema)
        if key in self.saved:
            row = self.saved[key]
            self.reused += 1
            self.extra_seconds += row["seconds"]
            return checkpoint.OutsideReply(row["text"], row["tokens_in"], row["tokens_out"])
        waited = self.send.waited
        reply = self.send(model, messages, schema, max_tokens, timeout)
        self.extra_seconds -= self.send.waited - waited
        self.save(key, model, reply, self.send.seconds, datetime.now().astimezone().isoformat(timespec="seconds"))
        return reply

    def save(self, key: str, model: str, reply: checkpoint.OutsideReply, seconds: float, date: str, **more) -> None:
        row = {
            "request": key, "model": model, "date": date, "seconds": round(seconds, 2),
            "tokens_in": reply.tokens_in, "tokens_out": reply.tokens_out, "text": reply.text, **more,
        }  # fmt: skip
        self.saved[key] = row
        with self.file.open("a", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
