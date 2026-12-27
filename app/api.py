"""The API: log in, ask a question, check health.

The login is for a demo only and is not production security. See app/auth.py.
"""

import json
import logging
import time
from datetime import datetime, timezone

import httpx
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app import auth, config
from rag import generate, ingest, retrieve

app = FastAPI(title="Enterprise Knowledge Assistant")
read_token = HTTPBearer(auto_error=False)
logger = logging.getLogger("uvicorn.error")


class LoginRequest(BaseModel):
    username: str
    password: str


class AskRequest(BaseModel):
    question: str


def current_session(token: HTTPAuthorizationCredentials | None = Depends(read_token)) -> auth.Session:
    """Find out who is asking from the login token. A role sent in the request is never used."""
    session = auth.get_session(token.credentials) if token else None
    if session is None:
        raise HTTPException(401, "Please log in again.")
    return session


def answer(question: str, role: str) -> generate.Answer:
    """Search as this role, then generate. Kept separate so that tests can replace it."""
    chunks = retrieve.search(question, ingest.open_index(), ingest.get_embedder(), role)
    return generate.answer_question(question, chunks)


def write_log(role: str, result: generate.Answer, seconds: float) -> None:
    """Save one line per question. The question, the answer and document text are never saved."""
    line = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "role": role,
        "doc_ids": result.sources,
        "model": result.model,
        "seconds": seconds,
        "tokens_in": result.tokens_in,
        "tokens_out": result.tokens_out,
    }
    config.LOGS_DIR.mkdir(exist_ok=True)
    with open(config.LOGS_DIR / "questions.jsonl", "a", encoding="utf-8") as file:
        file.write(json.dumps(line) + "\n")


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
    except httpx.HTTPError as error:
        logger.error("The model did not answer: %s", type(error).__name__)
        raise HTTPException(503, "The language model is not available right now. Please try again later.")
    seconds = round(time.perf_counter() - start, 2)
    write_log(session.role, result, seconds)

    titles = {chunk.doc_id: f"{chunk.title} (version {chunk.version})" for chunk in result.chunks}
    return {
        "answer": result.text,
        "sources": [{"doc_id": doc_id, "title": titles[doc_id]} for doc_id in result.sources],
        "model": result.model,
        "seconds": seconds,
    }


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
