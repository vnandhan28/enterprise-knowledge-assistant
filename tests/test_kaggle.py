"""Tests for the Kaggle scripts and notebooks. No GPU, Ollama or internet is used."""

import json
import re

import pytest

from app import config
from kaggle import compare_sizes
from rag.generate import ModelReply

NOTEBOOKS = sorted((config.ROOT / "kaggle").glob("*.ipynb"))
CHUNK = {
    "doc_id": "CO-005", "title": "T", "version": "1.0", "updated_at": "", "sensitivity": "internal",
    "text": "The limit is 8 km/h.", "score": 0.9,
}  # fmt: skip


def lines_of(file):
    text = (config.ROOT / file).read_text(encoding="utf-8")
    return {line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")}


def test_kaggle_uses_the_same_versions_and_no_pytorch():
    assert lines_of("kaggle/requirements-kaggle.txt") == lines_of("requirements.txt")
    assert not any("torch" in line for line in lines_of("kaggle/requirements-kaggle.txt"))


@pytest.mark.parametrize("file", NOTEBOOKS, ids=lambda file: file.name)
def test_notebook_is_valid_and_has_no_outputs_keys_or_public_links(file):
    notebook = json.loads(file.read_text(encoding="utf-8"))
    text = ""
    for cell in (cell for cell in notebook["cells"] if cell["cell_type"] == "code"):
        source = "".join(cell["source"])
        compile(source, file.name, "exec")
        assert cell["outputs"] == [] and cell["execution_count"] is None
        text += source
    assert not re.search(r"gsk_\w|ghp_\w|github_pat_\w|share=True|cloudflared|ngrok|print\(token", text)


@pytest.fixture
def few_questions(monkeypatch, tmp_path):
    questions = [q for q in compare_sizes.load_questions("dev") if q["id"] in ("Q001", "Q083")]
    monkeypatch.setattr(compare_sizes, "FOLDER", tmp_path)
    monkeypatch.setattr(compare_sizes, "load_questions", lambda split: questions)
    monkeypatch.setattr(compare_sizes, "source_rows", lambda: {q["id"]: {"chunks": [CHUNK]} for q in questions})
    return questions


SETTINGS = {
    "gpu": ["Test GPU"], "details": {"quantization_level": "Q4_K_M"},
}  # fmt: skip
MACHINE = {"driver": "1", "python": "3.12", "memory_gb": 1.0, "share_on_gpu": 1.0}


def ask_all(model, questions, *answers):
    """answers: what the model says, in order. An error in the list stops the run, as a stopped session would."""
    queue = list(answers)

    def call(messages, schema):
        answer = queue.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return ModelReply(json.dumps({"answer": answer, "sources": ["CO-005"]}), model, 10, 5)

    folder = compare_sizes.FOLDER / model.replace(":", "-")
    compare_sizes.ask_all(model, folder, SETTINGS, MACHINE, questions, compare_sizes.source_rows(), call)
    assert not queue


def test_a_stopped_run_continues_where_it_left_off(few_questions, monkeypatch):
    with pytest.raises(ConnectionError):
        ask_all("qwen2.5:7b", few_questions, "8 km/h", "NOT FOUND", ConnectionError())
    assert "Not finished: qwen2.5:7b (2 of 6 answers)" in compare_sizes.report(None)
    monkeypatch.setitem(MACHINE, "driver", "2")  # another driver is fine
    ask_all("qwen2.5:7b", few_questions, "8 km/h", "NOT FOUND", "8 km/h", "NOT FOUND")
    assert "Not finished" not in compare_sizes.report(None)


def test_other_settings_cannot_be_mixed(few_questions, monkeypatch):
    ask_all("qwen2.5:7b", few_questions, *["8 km/h", "NOT FOUND"] * 3)
    monkeypatch.setitem(SETTINGS, "gpu", ["Another GPU"])
    with pytest.raises(SystemExit, match="another GPU"):
        ask_all("qwen2.5:7b", few_questions)


def test_most_of_the_three_answers_decide(few_questions):
    ask_all("qwen2.5:1.5b", few_questions, "8 km/h", "8 km/h", "NOT FOUND", "8 km/h", "NOT FOUND", "NOT FOUND")
    ask_all("qwen2.5:7b", few_questions, "8 km/h", "NOT FOUND", "8 km/h", "NOT FOUND", "NOT FOUND", "8 km/h")
    text = compare_sizes.report(None)
    small, large = json.loads((compare_sizes.FOLDER / "summary.json").read_text(encoding="utf-8"))["models"].values()
    assert (small["correct"]["yes"], small["correct_in_each_round"]) == (0, [1, 0, 1])
    assert (large["correct"]["yes"], large["correct_in_each_round"]) == (2, [2, 2, 0])
    assert large["better_and_worse_than_smallest"] == [2, 0]
    assert (large["wrong_refusals"]["yes"], large["correct_refusals"]["yes"]) == (0, 1)
    assert "must not be compared with the laptop" in text


def test_speed_comes_from_the_first_round(few_questions):
    rows = [
        {"round": n, "id": q["id"], "answer": "8 km/h", "sources": ["CO-005"], "seconds": 9.0 if n == 1 else 1.0}
        for n in (1, 2, 3) for q in few_questions
    ]  # fmt: skip
    result = compare_sizes.summarise(few_questions, rows, compare_sizes.source_rows(), compare_sizes.load_docs(), None)
    assert result["seconds_median"] == 9.0


def test_the_search_results_were_made_with_the_current_settings(monkeypatch):
    assert len(compare_sizes.source_rows()) == 40
    monkeypatch.setattr(config, "CHUNK_SIZE", 500)
    with pytest.raises(SystemExit, match="other search settings"):
        compare_sizes.source_rows()
