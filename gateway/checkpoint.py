"""The only door to the outside. Every call to Groq goes through outside_call(): answers, fallbacks, the judge.

check() decides with plain code, whatever a model or a document says. It blocks the call unless:
- the model is on the approved list and the address is Groq's,
- every document section in the message has a label, and no label is "restricted",
- the message contains nothing that only restricted documents say (checked against the files themselves),
- the message contains no whole file (if the file has more than one section), password or key.

The words that a user typed are checked against the restricted documents which that user may read. They must not
be checked against the others: the choice of model would then show whether a guess about a hidden document is right.
"""

import logging
import os
import re
from dataclasses import dataclass
from functools import lru_cache

from app import config
from rag.documents import document_paths, load_document
from rag.generate import plain_characters, without_tags
from rag.ingest import split_by_heading

SAFE_LABELS = ("public", "internal")


class Blocked(Exception):
    """The checkpoint did not allow the call. The reason never contains any text from the message."""


class OutsideError(Exception):
    """The outside call failed. Holds the kind of problem, never the message or the reply."""

    def __init__(self, kind: str, wait: float = 0, detail: str = ""):
        super().__init__(f"{kind} {detail}".strip())
        self.kind, self.wait, self.detail = kind, wait, detail


@dataclass
class OutsideReply:
    text: str
    tokens_in: int
    tokens_out: int


def words(text: str) -> list[str]:
    return re.findall(r"\d+(?:[.,:]\d+)*|[^\W\d]+", plain_characters(text).lower())


def facts(text: str) -> set[str]:
    """What makes a text recognisable: longer numbers, and every four words in a row."""
    found = words(text)
    numbers = {word for word in found if word[0].isdigit() and len(word) >= 3}
    return numbers | {" ".join(found[i : i + 4]) for i in range(len(found) - 3)}


@lru_cache
def known_files() -> tuple[dict[str, set[str]], dict[str, list[str]], dict[str, list[str]]]:
    """Read once from the files. Returns {restricted doc_id: what only restricted documents say},
    {restricted doc_id: roles that may read it} and {other doc_id: its sections}."""
    docs = [load_document(path) for path in document_paths()]
    if not docs:
        raise Blocked("the documents could not be read")
    restricted = [doc for doc in docs if doc.sensitivity not in SAFE_LABELS]
    others = [doc for doc in docs if doc.sensitivity in SAFE_LABELS]
    known = set().union(*(facts(f"{doc.title}\n{doc.text}") for doc in others))
    secret = {doc.doc_id: facts(f"{doc.title}\n{doc.text}") - known for doc in restricted}
    sections = {doc.doc_id: [body for _, body in split_by_heading(doc.text)] for doc in others}
    return secret, {doc.doc_id: doc.allowed_roles for doc in restricted}, sections


def has_restricted_text(text: str, role: str | None = None) -> bool:
    """Does the text say something that only restricted documents say? With a role: only those it may read."""
    secret, readers, _ = known_files()
    found, capitals = facts(text), plain_characters(text).upper()
    return any(
        found & secret[doc_id] or doc_id in capitals for doc_id in secret if role is None or role in readers[doc_id]
    )


def split_question(text: str, question: str) -> tuple[str, str]:
    """Take the typed question off the end of our message. Everything else counts as document text."""
    ending = f"Question: {without_tags(question)}"
    return (text[: -len(ending)], question) if question and text.endswith(ending) else (text, "")


def whole_files(text: str) -> list[str]:
    """Files with more than one section that are completely in this text."""
    return [
        doc_id for doc_id, bodies in known_files()[2].items() if len(bodies) > 1 and all(body in text for body in bodies)
    ]


def sections_to_send(chunks: list) -> list:
    """The sections that may be sent, without the least relevant one if they would make up a whole file."""
    chunks = list(chunks)
    while complete := whole_files("\n".join(chunk.text for chunk in chunks)):
        weakest = min((c for c in chunks if c.doc_id in complete), key=lambda c: c.score)
        chunks.remove(weakest)
    return chunks


def check(model: str, messages: list[dict], sections: list, question: str = "", role: str = "") -> None:
    """Raise Blocked unless this call is allowed. question is what the user typed, and role is who typed it."""
    if model not in config.OUTSIDE_MODELS:
        raise Blocked("the model is not approved")
    if not config.BIG_MODEL_URL.startswith("https://api.groq.com/"):
        raise Blocked("the address is not approved")
    if not sections or len(sections) > config.TOP_K:
        raise Blocked("no document sections, or too many")
    if any(getattr(section, "sensitivity", None) not in SAFE_LABELS for section in sections):
        raise Blocked("a section is restricted or has no label")
    if any(set(message) != {"role", "content"} or message["role"] not in ("system", "user") for message in messages):
        raise Blocked("the message has unexpected fields")

    text = "\n".join(message["content"] for message in messages)
    text, typed = split_question(text, question)
    if has_restricted_text(text) or (typed and has_restricted_text(typed, role)):
        raise Blocked("the message has restricted text")
    if whole_files(text):
        raise Blocked("the message has a whole file")
    key = os.getenv("BIG_MODEL_API_KEY", "")
    passwords = {user_role: config.demo_password(user) for user, user_role in config.DEMO_USERS.items()}
    in_text, in_typed = [key, *passwords.values()], [key, passwords.get(role, "")]  # typed: only their own password
    if any(value and value in text for value in in_text) or any(value and value in typed for value in in_typed):
        raise Blocked("the message has a password or key")


def is_allowed(messages: list[dict], sections: list, question: str = "", role: str = "") -> bool:
    try:
        check(config.BIG_MODEL, messages, sections, question, role)
    except Blocked:
        return False
    return True


def send(model: str, messages: list[dict], schema: dict, max_tokens: int, timeout: float) -> OutsideReply:
    """Send one request with LiteLLM. No retries here: the callers decide about those."""
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")  # do not download a price list
    import litellm  # imported here because it is slow to load

    litellm.telemetry = False
    litellm.suppress_debug_info = True
    litellm.turn_off_message_logging = True
    logging.getLogger("LiteLLM").setLevel(logging.CRITICAL)
    extra = {"reasoning_effort": config.BIG_REASONING} if model == config.BIG_MODEL else {}
    try:
        response = litellm.completion(
            model=f"openai/{model}",  # "openai/" tells LiteLLM which request format to use
            api_base=config.BIG_MODEL_URL,
            api_key=os.getenv("BIG_MODEL_API_KEY", ""),
            messages=messages,
            temperature=0,
            max_completion_tokens=max_tokens,
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "reply", "strict": True, "schema": {**schema, "additionalProperties": False}},
            },
            timeout=timeout,
            num_retries=0,
            max_retries=0,
            extra_body=extra,
        )
        return OutsideReply(
            response.choices[0].message.content or "", response.usage.prompt_tokens, response.usage.completion_tokens
        )
    except Exception as error:  # LiteLLM has many error types, and their texts can repeat the prompt
        raise to_outside_error(error) from None


def to_outside_error(error: Exception) -> OutsideError:
    """Keep only harmless facts about an error: its kind, the waiting time, a short code."""
    status = getattr(error, "status_code", None)
    text = str(error)
    if status == 429:
        headers = getattr(getattr(error, "response", None), "headers", None) or {}
        limit = re.search(r"\b((?:output )?(?:tokens|requests) per (?:day|minute))\b", text, re.IGNORECASE)
        # Without a waiting time from the API, the service is probably just busy.
        return OutsideError("limit", float(headers.get("retry-after", 30)), limit.group(1).lower() if limit else "")
    if "timeout" in type(error).__name__.lower() or status == 408:
        return OutsideError("timeout")
    # LiteLLM reports a missing connection as HTTP 500, so look at the text too.
    if "connection" in type(error).__name__.lower() or "connection error" in text.lower():
        return OutsideError("no connection", 1)
    if status and status >= 500:
        return OutsideError("service error", 1, f"HTTP {status}")
    code = re.search(r"\b(model_not_found|model_decommissioned|invalid_api_key|json_validate_failed)\b", text)
    return OutsideError("refused", 0, f"HTTP {status} {code.group(1) if code else type(error).__name__}")


def outside_call(
    model: str, messages: list[dict], schema: dict, sections: list, max_tokens: int, timeout: float, send=send,
    question: str = "", role: str = "",
) -> OutsideReply:  # fmt: skip
    """Check the message, then send it. Nothing else in the project may call Groq."""
    check(model, messages, sections, question, role)
    return send(model, messages, schema, max_tokens, timeout)
