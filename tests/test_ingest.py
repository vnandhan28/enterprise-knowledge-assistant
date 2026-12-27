"""Tests for splitting documents and keeping the index up to date."""

import pytest

from rag import ingest
from rag.documents import document_paths, load_document
from rag.retrieve import search
from tests.fakes import FakeEmbedder
from tests.test_documents import write_doc


@pytest.fixture
def index(tmp_path):
    return ingest.open_index(tmp_path / "index")


@pytest.fixture
def docs(tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    write_doc(folder, text="# Test policy\n\nIntro.\n\n## Parking\n\nPark in zone blue.")
    write_doc(folder, "hr-901-b.md", "Bring lunch money.", doc_id="HR-901", title="Lunch")
    return folder


def test_splits_by_heading():
    sections = ingest.split_by_heading("# Title\n\nIntro.\n\n## One\n\nA\n\n## Two\n\nB")
    assert sections == [("", "Intro."), ("One", "A"), ("Two", "B")]


def test_long_table_is_split_and_repeats_its_header():
    table = "| Grade | Pay |\n|---|---|\n" + "\n".join(f"| G{i} | {i}00 |" for i in range(30))
    parts = ingest.split_by_size(table, 150)
    assert len(parts) > 1
    assert all(part.startswith("| Grade | Pay |\n|---|---|") for part in parts)
    assert all(len(part) <= 200 for part in parts)
    assert all(sum(f"| G{i} |" in part for part in parts) == 1 for i in range(30))


def test_every_real_chunk_keeps_its_permission_fields_and_all_text():
    for path in document_paths():
        doc = load_document(path)
        chunks = ingest.make_chunks(doc)
        assert chunks
        for chunk in chunks:
            assert chunk["metadata"]["allowed_roles"] == ",".join(doc.allowed_roles)
            assert chunk["metadata"]["sensitivity"] == doc.sensitivity
            assert chunk["metadata"]["doc_id"] == doc.doc_id
        joined = "\n".join(chunk["text"] for chunk in chunks)
        for line in doc.text.splitlines():
            assert line.lstrip("# ").strip() in joined


def test_rerun_processes_only_changed_files(index, docs):
    embedder = FakeEmbedder()
    assert ingest.update_index(index, embedder, docs)["added"] == 2
    embedder.texts_embedded = 0
    assert ingest.update_index(index, embedder, docs)["unchanged"] == 2
    assert embedder.texts_embedded == 0

    write_doc(docs, "hr-901-b.md", "Bring a sandwich.", doc_id="HR-901", title="Lunch")
    counts = ingest.update_index(index, embedder, docs)
    assert (counts["changed"], counts["unchanged"]) == (1, 1)
    texts = index.get(where={"doc_id": "HR-901"})["documents"]
    assert len(texts) == 1 and "sandwich" in texts[0]


def test_permission_change_updates_the_index(index, docs):
    ingest.update_index(index, FakeEmbedder(), docs)
    write_doc(docs, "hr-901-b.md", "Bring lunch money.", doc_id="HR-901", title="Lunch", allowed_roles="hr")
    ingest.update_index(index, FakeEmbedder(), docs)
    assert index.get(where={"doc_id": "HR-901"})["metadatas"][0]["allowed_roles"] == "hr"


def test_chunks_of_deleted_files_are_removed(index, docs):
    ingest.update_index(index, FakeEmbedder(), docs)
    (docs / "hr-901-b.md").unlink()
    assert ingest.update_index(index, FakeEmbedder(), docs)["deleted"] == 1
    assert index.get(where={"doc_id": "HR-901"})["ids"] == []


def test_search_returns_best_match_first(index, docs):
    embedder = FakeEmbedder()
    ingest.update_index(index, embedder, docs)
    chunks = search("parking zone", index, embedder, "hr", top_k=3)
    assert "zone blue" in chunks[0].text
    assert chunks[0].score >= chunks[-1].score


def test_a_new_version_marks_the_old_one_as_outdated(index, docs):
    ingest.update_index(index, FakeEmbedder(), docs)
    write_doc(docs, "hr-902-c.md", "Lunch is free.", doc_id="HR-902", title="Lunch 2026", version="2.0")
    ingest.update_index(index, FakeEmbedder(), docs)
    status = {m["doc_id"]: m["status"] for m in index.get()["metadatas"]}
    assert (status["HR-901"], status["HR-902"]) == ("outdated", "current")
