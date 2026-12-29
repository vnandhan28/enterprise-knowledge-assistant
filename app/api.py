"""The API: log in, ask a question, check health.

The login is for a demo only and is not production security. See app/auth.py.
"""

import json
import logging
import secrets
import time
from datetime import datetime, timezone

import httpx
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app import auth, config
from gateway import costs
from gateway.client import Gateway, ModelsUnavailable
from rag import generate, ingest, retrieve

app = FastAPI(title="Enterprise Knowledge Assistant")
read_token = HTTPBearer(auto_error=False)
logger = logging.getLogger("uvicorn.error")
gateway = Gateway()
waiting_for_feedback: dict[str, tuple[auth.Session, dict]] = {}  # answer_id: who asked, and its log line


class LoginRequest(BaseModel):
    username: str
    password: str


class AskRequest(BaseModel):
    question: str


class FeedbackRequest(BaseModel):
    answer_id: str
    helpful: bool


def current_session(token: HTTPAuthorizationCredentials | None = Depends(read_token)) -> auth.Session:
    """Find out who is asking from the login token. A role sent in the request is never used."""
    session = auth.get_session(token.credentials) if token else None
    if session is None:
        raise HTTPException(401, "Please log in again.")
    return session


def answer(question: str, role: str) -> generate.Answer:
    """Search as this role, then ask the gateway. Kept separate so that tests can replace it."""
    index = ingest.open_index()
    chunks = retrieve.search(question, index, ingest.get_embedder(), role)
    return gateway.answer(question, chunks, role, ingest.index_version(index))


def add_line(file_name: str, line: dict) -> None:
    config.LOGS_DIR.mkdir(exist_ok=True)
    with open(config.LOGS_DIR / file_name, "a", encoding="utf-8") as file:
        file.write(json.dumps(line) + "\n")


def write_log(role: str, result: generate.Answer, seconds: float) -> dict:
    """Save one line per question. The question, the answer and document text are never saved."""
    line = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "role": role,
        "doc_ids": result.sources,
        "model": result.model,
        "seconds": seconds,
        "tokens_in": result.tokens_in,
        "tokens_out": result.tokens_out,
        "cost": result.cost,
        "reason": result.reason,
        "cached": result.cached,
        "fallback": result.fallback,
        "attempts": result.attempts,
    }
    add_line("questions.jsonl", line)
    return line


@app.post("/login")
def login(request: LoginRequest) -> dict:
    token = auth.log_in(request.username.strip().lower(), request.password)
    if token is None:
        raise HTTPException(401, "Wrong user name or password.")
    return {"token": token, "role": auth.get_session(token).role}


@app.post("/ask")
def ask(request: AskRequest, session: auth.Session = Depends(current_session)) -> dict:
    question = request.question.strip()
    if not question:
        raise HTTPException(400, "Please type a question.")
    if len(question) > config.MAX_QUESTION_LENGTH:
        raise HTTPException(400, f"Please keep your question under {config.MAX_QUESTION_LENGTH} characters.")

    start = time.perf_counter()
    try:
        result = answer(question, session.role)
    except ModelsUnavailable:
        logger.error("No model could answer.")
        raise HTTPException(503, "The language model is not available right now. Please try again later.") from None
    seconds = round(time.perf_counter() - start, 2)
    line = write_log(session.role, result, seconds)
    answer_id = secrets.token_urlsafe(12)
    waiting_for_feedback[answer_id] = (session, line)
    while len(waiting_for_feedback) > config.FEEDBACK_WAITING:
        waiting_for_feedback.pop(next(iter(waiting_for_feedback)))  # the oldest

    titles = {chunk.doc_id: f"{chunk.title} (version {chunk.version})" for chunk in result.chunks}
    return {
        "answer": result.text,
        "sources": [{"doc_id": doc_id, "title": titles[doc_id]} for doc_id in result.sources],
        "model": result.model,
        "cached": result.cached,
        "seconds": seconds,
        "answer_id": answer_id,
    }


@app.post("/feedback")
def feedback(request: FeedbackRequest, session: auth.Session = Depends(current_session)) -> dict:
    """Save a thumbs up or down, once per answer, only from the user who asked. No text is saved.

    The project has no real users, so every line is marked as demo data.
    """
    asked_by, line = waiting_for_feedback.get(request.answer_id, (None, {}))
    if asked_by is not session:
        raise HTTPException(404, "This answer cannot be rated any more.")
    del waiting_for_feedback[request.answer_id]
    kept = {name: line[name] for name in ("role", "doc_ids", "model", "reason", "cached")}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    add_line("feedback.jsonl", {"time": now, "helpful": request.helpful, **kept, "data": "demo"})
    return {"saved": True}


@app.get("/usage")
def usage(session: auth.Session = Depends(current_session)) -> dict:
    """Totals only: cost, speed, cache hits and share of each model."""
    return costs.usage(config.LOGS_DIR / "questions.jsonl")


@app.get("/health")
def health() -> dict:
    """Show whether the index and the local model are ready."""
    try:
        models = httpx.get(f"{config.OLLAMA_URL}/api/tags", timeout=3).json()["models"]
        model_ready = any(model["name"] == config.LOCAL_MODEL for model in models)
    except (httpx.HTTPError, KeyError, ValueError):
        model_ready = False
    index_ready = ingest.open_index().count() > 0
    return {"ok": model_ready and index_ready, "model_ready": model_ready, "index_ready": index_ready}
