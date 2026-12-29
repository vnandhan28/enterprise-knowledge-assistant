"""Applies to every test: no internet, and no real keys."""

import socket

import pytest

REAL_LOOKUP = socket.getaddrinfo


@pytest.fixture(autouse=True)
def no_internet(monkeypatch):
    def lookup(host, *args, **kwargs):
        if host not in ("127.0.0.1", "localhost", "::1", None):
            raise AssertionError(f"a test tried to reach {host}")
        return REAL_LOOKUP(host, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    monkeypatch.setenv("BIG_MODEL_API_KEY", "fake-key-for-tests")
