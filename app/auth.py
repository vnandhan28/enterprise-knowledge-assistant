"""Demo login. This is NOT production security.

A real system would use the company's single sign-on, hashed passwords, a limit on wrong attempts and
HTTPS. Here, four demo users have passwords in .env, and sessions are kept in memory.
What does carry over to a real system: the server decides the role. The user can never send one.
"""

import secrets
import time
from dataclasses import dataclass

from app import config


@dataclass
class Session:
    username: str
    role: str
    expires_at: float


_sessions: dict[str, Session] = {}


def log_in(username: str, password: str) -> str | None:
    """Return a new session token, or None if the user name or password is wrong."""
    role = config.DEMO_USERS.get(username)
    expected = config.demo_password(username) if role else ""
    # compare_digest takes the same time for every wrong password, so timing reveals nothing.
    if not secrets.compare_digest(password.encode(), expected.encode()) or not expected:
        return None
    token = secrets.token_urlsafe(32)
    _sessions[token] = Session(username, role, time.time() + config.SESSION_MINUTES * 60)
    return token


def get_session(token: str) -> Session | None:
    """Return the session of a token, or None if it is unknown or has expired."""
    session = _sessions.get(token)
    if session and session.expires_at < time.time():
        del _sessions[token]
        return None
    return session
