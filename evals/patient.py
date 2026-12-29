"""For test runs: calls the outside service slowly enough for the free tier, and stops at a daily limit."""

import time

from gateway import checkpoint

PAUSE = 12  # seconds between calls. About 1,500 tokens a call fits in 8,000 tokens a minute.


class StopRun(Exception):
    """A limit that waiting will not solve. Save progress and tell the user."""


class PatientSend:
    """Used in place of checkpoint.send. The app would fall back to the local model; a test must not."""

    def __init__(self, send=checkpoint.send, sleep=time.sleep, clock=time.perf_counter):
        self.send, self.sleep, self.clock = send, sleep, clock
        self.last, self.calls, self.seconds = None, 0, 0.0

    def __call__(self, *args):
        for attempt in (1, 2):
            if self.last is not None:
                self.sleep(max(0.0, PAUSE - (self.clock() - self.last)))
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
                self.sleep(error.wait)
            finally:
                self.last = self.clock()
