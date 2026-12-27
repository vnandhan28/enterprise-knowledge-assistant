"""Finds the chunks that best match a question, only in documents that the user's role may read.

The permission filter is part of the index query. Everything after it (keyword search, choosing the
version, ranking, the model) only gets chunks that the role may read. No tag means no access.
"""

import re
from dataclasses import dataclass
from functools import lru_cache

from rank_bm25 import BM25Okapi

from app import config
from rag.versions import right_version

# Very common words say nothing about the topic, so keyword search skips them.
COMMON_WORDS = set(
    "a an and any are as at be by can do does for from get have how i if in is it may me my of on or our "
    "should that the their there this to was we what when where which who will with you your".split()
)


@dataclass
class Chunk:
    doc_id: str
    title: str
    version: str
    updated_at: str
    sensitivity: str
    text: str
    score: float  # closeness in meaning: 1.0 is the same, 0 is unrelated. The cut-off always uses this.
    status: str = "current"  # or "outdated"
    from_year: int = 0
    until_year: int = 9999


def may_read(role: str, meta: dict) -> bool:
    """Check the permission tags of one chunk. A missing or unclear tag means no."""
    allowed = str(meta.get("allowed_roles") or "").split(",")
    return role in config.ROLES and role in allowed and meta.get(f"role_{role}") is True


def vector_search(question: str, index, embedder, role: str) -> list[Chunk]:
    """Return every chunk that the role may read, closest in meaning first."""
    if role not in config.ROLES or index.count() == 0:
        return []
    found = index.query(
        query_embeddings=[embedder.embed_question(question)],
        # Every permitted chunk is ranked. That is fine for a few hundred chunks, not for millions.
        n_results=index.count(),
        where={f"role_{role}": True},
        include=["documents", "metadatas", "distances"],
    )
    return [
        Chunk(
            doc_id=meta["doc_id"],
            title=meta["title"],
            version=meta["version"],
            updated_at=meta["updated_at"],
            sensitivity=meta["sensitivity"],
            text=text,
            score=round(1 - distance, 3),  # Chroma returns a distance, where 0 is closest
            status=meta["status"],
            from_year=meta["from_year"],
            until_year=meta["until_year"],
        )
        for text, meta, distance in zip(
            found["documents"][0], found["metadatas"][0], found["distances"][0]
        )
        if may_read(role, meta)  # checked again, in case the filter above ever breaks
    ]


def words(text: str) -> list[str]:
    found = re.findall(r"[a-z]+|\d+(?:[.,:]\d+)*", text.lower())
    return [word for word in found if word not in COMMON_WORDS]


def keyword_order(question: str, chunks: list[Chunk]) -> list[Chunk]:
    """Sort chunks by shared words (BM25). Chunks that share no word are left out."""
    if not chunks:
        return []
    scores = BM25Okapi([words(chunk.text) for chunk in chunks]).get_scores(words(question))
    ranked = sorted(zip(scores, chunks), key=lambda pair: -pair[0])
    return [chunk for score, chunk in ranked if score > 0]


def combine(*rankings: list[Chunk]) -> list[Chunk]:
    """Merge rankings by position (reciprocal rank fusion): high places in both lists win."""
    points, chunks = {}, {}
    for ranking in rankings:
        for place, chunk in enumerate(ranking, 1):
            key = (chunk.doc_id, chunk.text)
            points[key] = points.get(key, 0) + 1 / (60 + place)
            chunks[key] = chunk
    return [chunks[key] for key in sorted(points, key=lambda key: -points[key])]


@lru_cache
def get_reranker():
    """Load the reranker once, only if it is used."""
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    return TextCrossEncoder(config.RERANK_MODEL, cache_dir=str(config.STORAGE_DIR / "models"))


def rerank(question: str, chunks: list[Chunk], reranker=None) -> list[Chunk]:
    """Read the question and each chunk together, and sort by how well they fit."""
    if not chunks:
        return []
    scores = list((reranker or get_reranker()).rerank(question, [chunk.text for chunk in chunks]))
    return [chunk for _, chunk in sorted(zip(scores, chunks), key=lambda pair: -pair[0])]


def search(question: str, index, embedder, role: str, top_k: int | None = None) -> list[Chunk]:
    """Return the best chunks that this role may read, best first, using the search settings in config."""
    top_k = top_k or config.TOP_K
    chunks = vector_search(question, index, embedder, role)
    if config.CURRENT_ONLY:
        chunks = right_version(question, chunks)
    if config.SEARCH_MODE == "keyword":
        chunks = keyword_order(question, chunks)
    elif config.SEARCH_MODE == "hybrid":
        chunks = combine(chunks, keyword_order(question, chunks))
    if config.RERANK:
        chunks = rerank(question, chunks[: config.RERANK_FROM])
    return chunks[:top_k]
