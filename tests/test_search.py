"""Tests for the search options. No model is used."""

import pytest

from app import config
from evals import compare_search
from rag import ingest
from rag.generate import ModelReply
from rag.retrieve import Chunk, combine, keyword_order, rerank, search
from tests.fakes import FakeEmbedder
from tests.test_documents import write_doc


def chunk(doc_id, text, score=0.8):
    return Chunk(doc_id, "T", "1.0", "", "internal", text, score)


PARKING = chunk("A", "Park in zone blue.")
LUNCH = chunk("B", "Lunch is at 12:30 in the canteen.")
CODES = chunk("C", "Error E-4021 means the scanner is offline.")


def test_keyword_search_finds_exact_words_and_skips_the_rest():
    assert keyword_order("What does error 4021 mean?", [PARKING, LUNCH, CODES]) == [CODES]
    assert keyword_order("What is the salary?", [PARKING, LUNCH, CODES]) == []
    assert keyword_order("anything", []) == []


def test_combine_prefers_chunks_that_are_high_in_both_lists():
    assert combine([PARKING, LUNCH, CODES], [LUNCH, CODES])[0] == LUNCH
    assert len(combine([PARKING, LUNCH], [LUNCH])) == 2


def test_reranker_changes_the_order_but_not_the_scores():
    class FakeReranker:
        def rerank(self, question, texts):
            return [len(text) for text in texts]

    assert rerank("q", [PARKING, CODES], FakeReranker()) == [CODES, PARKING]
    assert rerank("q", [], FakeReranker()) == []


@pytest.mark.parametrize("mode", ["vector", "keyword", "hybrid"])
def test_every_mode_finds_the_right_document(tmp_path, monkeypatch, mode):
    monkeypatch.setattr(config, "SEARCH_MODE", mode)
    folder = tmp_path / "docs"
    folder.mkdir()
    write_doc(folder, text="# Test policy\n\nPark in zone blue.")
    write_doc(folder, "hr-901-b.md", "Bring lunch money.", doc_id="HR-901", title="Lunch")
    write_doc(folder, "hr-902-c.md", "Lock your screen.", doc_id="HR-902", title="Security")
    index = ingest.open_index(tmp_path / "index")
    ingest.update_index(index, FakeEmbedder(), folder)
    assert search("lunch money", index, FakeEmbedder(), "hr")[0].doc_id == "HR-901"


def test_table_rows_become_sentences():
    table = "Pay in AED.\n\n| Grade | Min | Max |\n|---|---|---|\n| G4 | 7,800 | 11,200 |\n\nFor HR."
    text = ingest.tables_to_sentences(table)
    assert text == "Pay in AED.\n\nGrade G4: Min is 7,800; Max is 11,200.\n\nFor HR."
    assert ingest.tables_to_sentences("No table here.") == "No table here."


def test_joined_sections_respect_the_limit_and_keep_all_text():
    sections = [("", "Intro."), ("One", "A" * 50), ("Two", "B" * 50)]
    assert ingest.join_sections(sections, 1000) == [("", f"Intro.\n\nOne\n{'A' * 50}\n\nTwo\n{'B' * 50}")]
    assert len(ingest.join_sections(sections, 70)) == 2


def test_same_prompt_is_sent_once_and_keeps_its_time(tmp_path):
    calls = []

    def model(messages, schema):
        calls.append(messages)
        return ModelReply("{}", "fake", 1, 1)

    replies = compare_search.SavedReplies(tmp_path / "r.jsonl", model)
    first = replies([{"content": "a"}], {})
    replies.saved = {key: row | {"seconds": 5.0} for key, row in replies.saved.items()}
    assert replies([{"content": "a"}], {}) == first and replies.seconds_saved == 5.0
    replies([{"content": "b"}], {})
    assert len(calls) == 2 and replies.seconds_saved == 0


def test_each_setup_starts_from_the_defaults(monkeypatch):
    for name, value in compare_search.DEFAULTS.items():
        monkeypatch.setattr(config, name, value)  # puts them back after the test
    compare_search.use_setup("keyword")
    compare_search.use_setup("reranker")
    assert (config.SEARCH_MODE, config.RERANK) == (compare_search.DEFAULTS["SEARCH_MODE"], True)
