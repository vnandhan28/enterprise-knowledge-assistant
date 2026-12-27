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

# API, page and demo login
API_HOST = "127.0.0.1"  # only reachable from this computer
API_PORT = 8000
UI_PORT = 7860
SESSION_MINUTES = 60
MAX_QUESTION_LENGTH = 500  # characters
DEMO_USERS = {"hr": "hr", "it": "it", "support": "support", "finance": "finance"}  # user name: role


def demo_password(username: str) -> str:
    """Read the password of a demo user from .env. Empty means the user cannot log in."""
    return os.getenv(f"DEMO_PASSWORD_{username.upper()}", "")


# Search
EMBED_MODEL = "BAAI/bge-small-en-v1.5"  # small English model, runs on the CPU
CHUNK_SIZE = 1000  # largest chunk, in characters
JOIN_SECTIONS = False  # True: short neighbouring sections share a chunk, up to CHUNK_SIZE
TABLE_SENTENCES = False  # True: each table row becomes a sentence with its column names
SEARCH_MODE = "vector"  # "vector" (meaning), "keyword" (BM25) or "hybrid" (both)
CURRENT_ONLY = True  # leave out old policy versions, unless the question asks for them (step 5)
RERANK = False  # True: a small model sorts the best chunks again
RERANK_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"  # 80 MB, Apache 2.0, runs on the CPU
RERANK_FROM = 15  # how many chunks the reranker looks at
TOP_K = 4  # how many chunks are given to the model
MIN_SCORE = 0.55  # below this similarity, a chunk is ignored. Kept in step 5: other values were not better.

# Local model, served by Ollama on this machine
OLLAMA_URL = os.getenv("OLLAMA_URL") or "http://127.0.0.1:11434"
# Put a larger model in .env or the environment to run the same app on a stronger machine.
LOCAL_MODEL = os.getenv("LOCAL_MODEL") or "qwen2.5:1.5b"

# Bigger model and judge, on Groq's free tier. The key is BIG_MODEL_API_KEY in .env.
# Never add a card or upgrade. Use the same judge for every run: if it is removed, stop and ask.
BIG_MODEL_URL = "https://api.groq.com/openai/v1"
BIG_MODEL = "openai/gpt-oss-120b"
JUDGE_MODEL = "qwen/qwen3.8-27b"
JUDGE_MAX_TOKENS = 400  # Groq allows 1,000 output tokens a minute for this model
JUDGE_PAUSE = 30  # seconds between calls, to stay under that limit

MODEL_TIMEOUT = 180  # seconds
CONTEXT_TOKENS = 4096  # how much text the model can hold
MAX_ANSWER_TOKENS = 300

# The one reply used both when nothing is found and when access is denied,
# so a user cannot tell that a hidden document exists.
NOT_FOUND_REPLY = "I couldn't find that in the documents you can access."
