"""Tests the real LiteLLM call against a small fake server on this computer."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app import config
from gateway import checkpoint

SECRET = "the salary is 11,700"
MESSAGES = [{"role": "system", "content": "Rules"}, {"role": "user", "content": SECRET}]
SCHEMA = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]}


@pytest.fixture
def server(monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        requests, status, headers_out = [], 200, {}

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            Handler.requests.append((self.path, self.headers["Authorization"], body))
            good = {
                "id": "1", "object": "chat.completion", "created": 1, "model": body["model"],
                "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "{}"}}],
                "usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10},
            }  # fmt: skip
            bad = {"error": {"message": f"Limit for org_9: tokens per day. You sent: {SECRET}", "code": "x"}}
            self.send_response(Handler.status)
            for name, value in Handler.headers_out.items():
                self.send_header(name, value)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(good if Handler.status == 200 else bad).encode())

        def log_message(self, *args):
            pass

    http = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    monkeypatch.setattr(config, "BIG_MODEL_URL", f"http://127.0.0.1:{http.server_port}/openai/v1")
    yield Handler
    http.shutdown()


@pytest.mark.parametrize("model", config.OUTSIDE_MODELS)
def test_request_has_only_what_we_put_in(server, model):
    reply = checkpoint.send(model, MESSAGES, SCHEMA, 50, 5)
    assert (reply.text, reply.tokens_in, reply.tokens_out) == ("{}", 7, 3)
    ((path, key, body),) = server.requests
    assert (path, key) == ("/openai/v1/chat/completions", "Bearer fake-key-for-tests")
    assert (body["model"], body["messages"], body["temperature"]) == (model, MESSAGES, 0)
    assert body["response_format"]["json_schema"]["strict"] is True
    allowed = {"model", "messages", "temperature", "max_completion_tokens", "response_format"}
    assert set(body) - {"reasoning_effort"} == allowed
    assert ("reasoning_effort" in body) == (model == config.BIG_MODEL)


@pytest.mark.parametrize(
    "status, headers, kind, wait",
    [(429, {"retry-after": "7"}, "limit", 7), (429, {}, "limit", 30), (503, {}, "service error", 1), (400, {}, "refused", 0)],
)
def test_errors_are_sent_once_and_never_repeat_the_text(server, caplog, capfd, status, headers, kind, wait):
    server.status, server.headers_out = status, headers
    with pytest.raises(checkpoint.OutsideError) as caught:
        checkpoint.send(config.BIG_MODEL, MESSAGES, SCHEMA, 50, 5)
    assert (caught.value.kind, caught.value.wait, len(server.requests)) == (kind, wait, 1)
    printed = capfd.readouterr()
    shown = f"{caught.value!r} {caught.value} {caplog.text} {printed.out} {printed.err}"
    assert "11,700" not in shown and "org_9" not in shown and "fake-key" not in shown
    assert caught.value.__suppress_context__  # the original error is not shown in a traceback


def test_no_connection(monkeypatch):
    monkeypatch.setattr(config, "BIG_MODEL_URL", "http://127.0.0.1:9/openai/v1")
    with pytest.raises(checkpoint.OutsideError) as caught:
        checkpoint.send(config.BIG_MODEL, MESSAGES, SCHEMA, 50, 5)
    assert caught.value.kind in ("no connection", "timeout")
