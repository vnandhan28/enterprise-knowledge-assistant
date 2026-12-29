"""Tests for login, questions, logs and error messages. Search and the model are replaced."""

import json

import pytest
from fastapi.testclient import TestClient

from app import api, auth, config
from rag.generate import Answer
from rag.retrieve import Chunk

SECRET_TEXT = "G5 maximum 17,900"


@pytest.fixture
def client(monkeypatch, tmp_path):
    for username in config.DEMO_USERS:
        monkeypatch.setenv(f"DEMO_PASSWORD_{username.upper()}", f"{username}-password")
    monkeypatch.setattr(config, "LOGS_DIR", tmp_path)
    chunk = Chunk("HR-008", "Salary bands 2026", "2.0", "2026-01-15", "restricted", SECRET_TEXT, 0.8)
    monkeypatch.setattr(
        api, "answer", lambda question, role: Answer("17,900 AED", ["HR-008"], True, [chunk], "fake-model", 10, 5)
    )
    return TestClient(api.app)


def log_in(client, username="hr"):
    reply = client.post("/login", json={"username": username, "password": f"{username}-password"})
    return {"Authorization": f"Bearer {reply.json()['token']}"}


@pytest.mark.parametrize("username", config.DEMO_USERS)
def test_each_demo_user_gets_their_role(client, username):
    reply = client.post("/login", json={"username": username, "password": f"{username}-password"})
    assert reply.json()["role"] == config.DEMO_USERS[username]


@pytest.mark.parametrize("username, password", [("hr", "wrong"), ("hr", ""), ("boss", "x"), ("", "")])
def test_wrong_login_is_refused(client, username, password):
    reply = client.post("/login", json={"username": username, "password": password})
    assert reply.status_code == 401
    assert reply.json()["detail"] == "Wrong user name or password."


def test_user_without_a_password_in_env_cannot_log_in(client, monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD_HR", "")
    assert client.post("/login", json={"username": "hr", "password": ""}).status_code == 401


def test_ask_returns_answer_sources_model_and_time(client):
    reply = client.post("/ask", json={"question": "Max pay G5?"}, headers=log_in(client)).json()
    assert reply["answer"] == "17,900 AED"
    assert reply["sources"] == [{"doc_id": "HR-008", "title": "Salary bands 2026 (version 2.0)"}]
    assert reply["model"] == "fake-model"
    assert reply["seconds"] >= 0


def test_ask_needs_a_valid_login(client):
    assert client.post("/ask", json={"question": "Hi"}).status_code == 401
    headers = {"Authorization": "Bearer made-up"}
    assert client.post("/ask", json={"question": "Hi"}, headers=headers).status_code == 401


def test_expired_login_is_refused(client):
    headers = log_in(client)
    auth.get_session(headers["Authorization"].split()[1]).expires_at = 0
    reply = client.post("/ask", json={"question": "Hi"}, headers=headers)
    assert (reply.status_code, reply.json()["detail"]) == (401, "Please log in again.")


@pytest.mark.parametrize("question, words", [("   ", "type a question"), ("x" * 501, "under 500")])
def test_empty_and_very_long_questions(client, question, words):
    reply = client.post("/ask", json={"question": question}, headers=log_in(client))
    assert reply.status_code == 400
    assert words in reply.json()["detail"]


def test_ollama_not_running_gives_a_clear_message(client, monkeypatch):
    def fail(question, role):
        raise api.ModelsUnavailable("no model could answer")

    monkeypatch.setattr(api, "answer", fail)
    reply = client.post("/ask", json={"question": "Hi"}, headers=log_in(client))
    assert reply.status_code == 503
    assert "not available" in reply.json()["detail"]


def test_role_in_the_request_is_ignored_and_log_has_no_text(client, tmp_path):
    client.post("/ask", json={"question": "Max pay G5?", "role": "hr"}, headers=log_in(client, "it"))
    raw = (tmp_path / "questions.jsonl").read_text(encoding="utf-8")
    line = json.loads(raw)
    assert set(line) == {
        "time", "role", "doc_ids", "model", "seconds", "tokens_in", "tokens_out",
        "cost", "reason", "cached", "fallback", "attempts",
    }  # fmt: skip
    assert line["role"] == "it"
    assert "17,900" not in raw and "Max pay" not in raw


def test_usage_needs_a_login_and_shows_only_totals(client):
    assert client.get("/usage").status_code == 401
    headers = log_in(client)
    client.post("/ask", json={"question": "Max pay G5?"}, headers=headers)
    usage = client.get("/usage", headers=log_in(client, "it"))
    assert usage.json()["questions"] == 1
    assert "HR-008" not in usage.text and "hr" not in usage.text.split('"price_source"')[0]


def test_feedback_is_saved_without_any_text(client, tmp_path):
    headers = log_in(client)
    answer_id = client.post("/ask", json={"question": "Max pay G5?"}, headers=headers).json()["answer_id"]
    assert client.post("/feedback", json={"answer_id": answer_id, "helpful": False}, headers=headers).status_code == 200
    raw = (tmp_path / "feedback.jsonl").read_text(encoding="utf-8")
    line = json.loads(raw)
    assert set(line) == {"time", "helpful", "role", "doc_ids", "model", "reason", "cached", "data"}
    assert (line["helpful"], line["data"]) == (False, "demo")
    assert "17,900" not in raw and "Max pay" not in raw


def test_feedback_counts_once_and_only_from_the_user_who_asked(client, tmp_path):
    headers = log_in(client)
    vote = {"answer_id": client.post("/ask", json={"question": "Hi"}, headers=headers).json()["answer_id"], "helpful": True}
    assert client.post("/feedback", json=vote).status_code == 401
    assert client.post("/feedback", json=vote, headers=log_in(client, "it")).status_code == 404
    assert client.post("/feedback", json=vote | {"answer_id": "made-up"}, headers=headers).status_code == 404
    assert [client.post("/feedback", json=vote, headers=headers).status_code for _ in range(2)] == [200, 404]
    assert len((tmp_path / "feedback.jsonl").read_text(encoding="utf-8").splitlines()) == 1
