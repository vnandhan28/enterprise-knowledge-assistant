"""Checks the settings and that secrets stay out of git. No models or internet needed."""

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
