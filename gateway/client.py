"""The gateway: decides which model answers, and what happens if that fails.

Restricted text stays on the local model, also when the local model is down. Every outside call goes
through the checkpoint, which checks this again.
"""

import time
from dataclasses import replace

import httpx

from app import config
from gateway import checkpoint, costs, router
from gateway.cache import Cache, cache_key
from rag import generate


class ModelsUnavailable(Exception):
    """No allowed model could answer. The text never says more than this."""


class Gateway:
    def __init__(self, local=generate.call_ollama, send=checkpoint.send, sleep=time.sleep):
        self.local, self.send, self.sleep = local, send, sleep
        self.cache = Cache()

    def call_big(
        self, messages: list[dict], schema: dict, sections: list, question: str = "", role: str = ""
    ) -> generate.ModelReply:
        """Ask the bigger model. One retry, and only if the wait is short."""
        for attempt in (1, 2):
            try:
                reply = checkpoint.outside_call(
                    config.BIG_MODEL, messages, schema, sections,
                    config.BIG_MAX_TOKENS, config.BIG_TIMEOUT, self.send, question, role,
                )  # fmt: skip
                return generate.ModelReply(reply.text, config.BIG_MODEL, reply.tokens_in, reply.tokens_out)
            except checkpoint.OutsideError as error:
                if attempt == 2 or not 0 < error.wait <= config.BIG_LONGEST_WAIT:
                    raise
                self.sleep(error.wait)

    def plan(self, question: str, useful: list, mode: str, role: str) -> tuple[list[str], str]:
        """Which models to try, in order, and why. This may only depend on things that the user may know."""
        sections = checkpoint.sections_to_send(useful)
        if not checkpoint.is_allowed(generate.build_messages(question, sections), sections, question, role):
            return ["local"], "must stay local"
        if not config.USE_BIG_MODEL or mode == "local":
            return ["local"], "bigger model is off"
        if mode == "privacy":
            return ["big", "local"], "nothing restricted"
        first, reason = router.choose(question, useful)  # mode "difficulty"
        return ["big", "local"] if first == "big" else ["local", "big"], reason

    def answer(self, question: str, chunks: list, role: str, index_version: str, mode: str = "") -> generate.Answer:
        """Answer from these chunks, which the search has already limited to the user's role."""
        useful = [chunk for chunk in chunks if chunk.score >= config.MIN_SCORE]
        if not useful:
            return generate.answer_question(question, chunks, self.local)  # gives the standard reply, without a model

        order, reason = self.plan(question, useful, mode or config.ROUTING, role)
        may_cache = reason != "must stay local"
        settings = [order, config.LOCAL_MODEL, config.BIG_MODEL, generate.INSTRUCTIONS, config.search_settings()]
        key = cache_key(question, role, index_version, settings)
        if may_cache and (saved := self.cache.get(key)):
            return replace(saved, cached=True, cost=0.0, tokens_in=0, tokens_out=0, attempts=[])

        attempts = []
        for place, name in enumerate(order):
            start = time.perf_counter()
            try:
                if name == "big":
                    sections = checkpoint.sections_to_send(useful)
                    result = generate.answer_question(
                        question, sections, lambda m, s: self.call_big(m, s, sections, question, role)
                    )
                else:
                    result = generate.answer_question(question, useful, self.local)
            except (httpx.HTTPError, checkpoint.OutsideError, checkpoint.Blocked) as error:
                problem = str(error) if name == "big" else type(error).__name__
                attempts.append({"model": name, "seconds": round(time.perf_counter() - start, 2), "problem": problem})
                continue
            attempts.append({"model": name, "seconds": round(time.perf_counter() - start, 2), "problem": ""})
            result = replace(
                result, chunks=chunks, reason=reason, fallback=place > 0, attempts=attempts,
                cost=costs.estimate(result.model, result.tokens_in, result.tokens_out),
            )  # fmt: skip
            if may_cache and not result.fallback:
                self.cache.put(key, result)
            return result
        raise ModelsUnavailable("no model could answer")
