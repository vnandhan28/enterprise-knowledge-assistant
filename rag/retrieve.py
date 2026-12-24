"""Finds the chunks that best match a question.

Permission filtering is added in step 6. Until then, every document can be found.
"""

from dataclasses import dataclass

from app import config


@dataclass
class Chunk:
    doc_id: str
    title: str
    version: str
    updated_at: str
    sensitivity: str
    text: str
    score: float  # 1.0 means the same meaning, 0 means unrelated


def search(question: str, index, embedder, top_k: int | None = None) -> list[Chunk]:
    """Return the closest chunks, best first."""
    found = index.query(
        query_embeddings=[embedder.embed_question(question)],
        n_results=top_k or config.TOP_K,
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
        )
        for text, meta, distance in zip(
            found["documents"][0], found["metadatas"][0], found["distances"][0]
        )
    ]
