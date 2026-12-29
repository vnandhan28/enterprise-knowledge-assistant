"""Checks the settings and that secrets stay out of git. No models or internet needed."""

import os
import subprocess
import sys

import pytest

from app import config


def test_docs_folder_exists():
    assert config.DOCS_DIR.is_dir()


def test_not_found_reply_is_the_agreed_text():
    assert config.NOT_FOUND_REPLY == "I couldn't find that in the documents you can access."


def test_env_file_is_git_ignored():
    lines = (config.ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in lines


def test_env_example_has_no_values():
    lines = (config.ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    settings = [line for line in lines if line and not line.startswith("#")]
    assert settings
    assert all(line.endswith("=") for line in settings)


@pytest.mark.parametrize("value, model", [("", "qwen2.5:1.5b"), ("qwen2.5:14b", "qwen2.5:14b")])
def test_model_is_a_setting(value, model):
    """The same app runs with a larger model by changing one setting."""
    code = "from app import config; from rag.generate import call_ollama as c; print(config.LOCAL_MODEL, *c.__defaults__)"
    done = subprocess.run(
        [sys.executable, "-c", code],
        cwd=config.ROOT, env=os.environ | {"LOCAL_MODEL": value}, capture_output=True, text=True, check=True,
    )  # fmt: skip
    assert done.stdout.split() == [model, model]


@pytest.mark.parametrize("value, result", [("", "privacy"), ("difficulty", "difficulty"), ("typo", None)])
def test_routing_is_a_setting_and_a_typo_stops_the_app(value, result):
    done = subprocess.run(
        [sys.executable, "-c", "from app import config; print(config.ROUTING)"],
        cwd=config.ROOT, env=os.environ | {"ROUTING": value}, capture_output=True, text=True,
    )  # fmt: skip
    assert (done.stdout.strip() or None) == result
    assert (done.returncode == 0) == (result is not None)
