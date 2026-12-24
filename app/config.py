"""All project settings live here. Secrets come from .env, never from this file."""

import os
from pathlib import Path

from dotenv import load_dotenv

# The project folder, so paths work no matter where a command is run from.
ROOT = Path(__file__).resolve().parent.parent

# Copies values from .env into environment variables, if the file exists.
load_dotenv(ROOT / ".env")

# Folders
DOCS_DIR = ROOT / "data" / "docs"
RESULTS_DIR = ROOT / "results"
STORAGE_DIR = ROOT / "storage"  # search index, git-ignored
LOGS_DIR = ROOT / "logs"  # git-ignored

# The roles a user can have. Every document lists which of these may read it.
ROLES = ["hr", "it", "support", "finance"]

# Local model, served by Ollama on this machine
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
LOCAL_MODEL = os.getenv("LOCAL_MODEL", "qwen2.5:1.5b")

# The one reply used both when nothing is found and when access is denied,
# so a user cannot tell that a hidden document exists.
NOT_FOUND_REPLY = "I couldn't find that in the documents you can access."
