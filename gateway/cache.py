"""Remembers recent answers, in memory only. The gateway never puts restricted answers in here."""

import hashlib
import json
import time
from collections import OrderedDict
from dataclasses import replace

from app import config


def cache_key(question: str, role: str, index_version: str, settings: list) -> str:
    """Two users share an answer only with the same role, documents and settings. The question is not readable."""
    normal = " ".join(question.lower().split())
    return hashlib.sha256(json.dumps([normal, role, index_version, settings]).encode()).hexdigest()


class Cache:
    def __init__(self, clock=time.time):
        self.items, self.clock = OrderedDict(), clock

    def get(self, key: str):
        saved = self.items.get(key)
        if not saved or self.clock() - saved[0] > config.CACHE_MINUTES * 60:
            self.items.pop(key, None)
            return None
        self.items.move_to_end(key)
        return saved[1]

    def put(self, key: str, answer) -> None:
        """Keep the answer and the titles of its sources, but not the document text."""
        chunks = [replace(chunk, text="") for chunk in answer.chunks if chunk.doc_id in answer.sources]
        self.items[key] = (self.clock(), replace(answer, chunks=chunks))
        while len(self.items) > config.CACHE_SIZE:
            self.items.popitem(last=False)
