"""Splits the documents into chunks and saves them in the Chroma search index.

Run:  python -m rag.ingest

Only new and changed files are processed. Chunks of deleted files are removed.
"""

import hashlib
import re
import time
from functools import lru_cache
from pathlib import Path

import chromadb
from chromadb.config import Settings

from app import config
from rag.documents import Document, document_paths, load_document
from rag.versions import mark_versions


class Embedder:
    """Turns text into lists of numbers. Texts with similar meaning get similar numbers."""

    def __init__(self):
        from fastembed import TextEmbedding  # imported here because it is slow to load

        self.model = TextEmbedding(config.EMBED_MODEL, cache_dir=str(config.STORAGE_DIR / "models"))

    def embed_chunks(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self.model.embed(texts, batch_size=16)]

    def embed_question(self, question: str) -> list[float]:
        return next(iter(self.model.query_embed(question))).tolist()


@lru_cache
def get_embedder() -> Embedder:
    """Load the embedding model once and reuse it."""
    return Embedder()


def open_index(folder: Path | None = None):
    """Open the search index, or create it if it does not exist."""
    client = chromadb.PersistentClient(
        path=str(folder or config.STORAGE_DIR / "chroma"),
        settings=Settings(anonymized_telemetry=False),
    )
    return client.get_or_create_collection(
        "documents", configuration={"hnsw": {"space": "cosine"}}, embedding_function=None
    )


def split_by_heading(text: str) -> list[tuple[str, str]]:
    """Return (heading, text) for each section. The '#' title line is left out."""
    sections = []
    heading, lines = "", []
    for line in text.splitlines() + ["## "]:  # the extra heading closes the last section
        if line.startswith("## "):
            body = "\n".join(lines).strip()
            if body:
                sections.append((heading, body))
            heading, lines = line[3:].strip(), []
        elif not line.startswith("# "):
            lines.append(line)
    return sections


def split_by_size(text: str, limit: int) -> list[str]:
    """Split text that is too long, at line ends. Table headers are repeated in each part."""
    if len(text) <= limit:
        return [text]
    parts, current, table_header = [], "", ""
    previous = ""
    for line in text.splitlines():
        if re.match(r"\|[-| :]+\|$", line):
            table_header = previous + "\n" + line + "\n"
        elif not line.startswith("|"):
            table_header = ""
        if current and len(current) + len(line) > limit:
            parts.append(current.strip())
            current = table_header if line.startswith("|") else ""
        current += line + "\n"
        previous = line
    parts.append(current.strip())
    return parts


def tables_to_sentences(text: str) -> str:
    """Turn each table row into a sentence: 'Grade G4: Minimum is 8,000; Maximum is 11,200.'"""
    result, header, previous = [], None, ""
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if re.match(r"\|[-| :]+\|$", line):
            header = previous
            result.pop()  # the header row is now part of every sentence
        elif line.startswith("|") and header:
            facts = "; ".join(f"{name} is {cell}" for name, cell in zip(header[1:], cells[1:]))
            result.append(f"{header[0]} {cells[0]}: {facts}.")
        else:
            header = None
            result.append(line)
        previous = cells
    return "\n".join(result)


def join_sections(sections: list[tuple[str, str]], limit: int) -> list[tuple[str, str]]:
    """Put short neighbouring sections together, up to the limit. Headings stay in the text."""
    joined = []
    for heading, body in sections:
        text = f"{heading}\n{body}" if heading else body
        if joined and len(joined[-1]) + len(text) <= limit:
            joined[-1] += "\n\n" + text
        else:
            joined.append(text)
    return [("", text) for text in joined]


def make_chunks(doc: Document, limit: int | None = None) -> list[dict]:
    """Split one document. Every chunk carries all the permission fields of its document."""
    limit = limit or config.CHUNK_SIZE
    sections = split_by_heading(doc.text)
    if config.TABLE_SENTENCES:
        sections = [(heading, tables_to_sentences(body)) for heading, body in sections]
    if config.JOIN_SECTIONS:
        sections = join_sections(sections, limit)
    chunks = []
    for heading, section in sections:
        for part in split_by_size(section, limit):
            label = f"{doc.title} - {heading}" if heading else doc.title
            chunks.append(
                {
                    "id": f"{doc.doc_id}#{len(chunks)}",
                    "text": f"{label}\n\n{part}",
                    "metadata": {
                        "doc_id": doc.doc_id,
                        "title": doc.title,
                        "heading": heading,
                        "department": doc.department,
                        "allowed_roles": ",".join(doc.allowed_roles),
                        # One yes/no tag per role, because the index can filter on these.
                        **{f"role_{role}": role in doc.allowed_roles for role in config.ROLES},
                        "sensitivity": doc.sensitivity,
                        "version": doc.version,
                        "updated_at": doc.updated_at,
                    },
                }
            )
    return chunks


def fingerprint(path: Path, version_mark: dict) -> str:
    """Changes when the file, its version status, the way of splitting or the embedding model changes."""
    settings = f"{config.ROLES}|{config.CHUNK_SIZE}|{config.JOIN_SECTIONS}|{config.TABLE_SENTENCES}|{config.EMBED_MODEL}|{version_mark}|"
    return hashlib.sha256(settings.encode() + path.read_bytes()).hexdigest()


def update_index(index, embedder, folder: Path = config.DOCS_DIR) -> dict[str, int]:
    """Make the index match the files. Returns how many files were added, changed and so on."""
    documents = {}
    for path in document_paths(folder):
        doc = load_document(path)
        if doc.doc_id in documents:
            raise ValueError(f"doc_id used twice: {doc.doc_id}")
        documents[doc.doc_id] = doc

    indexed = {m["doc_id"]: m["fingerprint"] for m in index.get(include=["metadatas"])["metadatas"]}
    versions = mark_versions(list(documents.values()))
    counts = {"added": 0, "changed": 0, "unchanged": 0, "deleted": 0}

    for doc_id in indexed.keys() - documents.keys():
        index.delete(where={"doc_id": doc_id})
        counts["deleted"] += 1

    for doc_id, doc in documents.items():
        mark = fingerprint(doc.path, versions[doc_id])
        if indexed.get(doc_id) == mark:
            counts["unchanged"] += 1
            continue
        chunks = make_chunks(doc)
        vectors = embedder.embed_chunks([chunk["text"] for chunk in chunks])
        if doc_id in indexed:
            index.delete(where={"doc_id": doc_id})
        index.add(
            ids=[chunk["id"] for chunk in chunks],
            documents=[chunk["text"] for chunk in chunks],
            metadatas=[{**chunk["metadata"], **versions[doc_id], "fingerprint": mark} for chunk in chunks],
            embeddings=vectors,
        )
        counts["changed" if doc_id in indexed else "added"] += 1
    return counts


def index_version(index) -> str:
    """Changes when any indexed document, permission or splitting setting changes."""
    marks = sorted({f"{meta['doc_id']} {meta['fingerprint']}" for meta in index.get(include=["metadatas"])["metadatas"]})
    return hashlib.sha256("\n".join(marks).encode()).hexdigest()[:12]


if __name__ == "__main__":
    start = time.perf_counter()
    index = open_index()
    print(update_index(index, get_embedder()))
    print(f"{index.count()} chunks in the index, {time.perf_counter() - start:.1f} s")
