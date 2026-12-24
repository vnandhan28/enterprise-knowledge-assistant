"""Small stand-ins for the real models, so tests need no Ollama, GPU or internet."""

import json
import re
import zlib

from rag.generate import ModelReply


class FakeEmbedder:
    """Texts that share words get similar vectors."""

    def __init__(self):
        self.texts_embedded = 0

    def embed_question(self, text):
        vector = [0.0] * 256
        for word in re.findall(r"[a-z]+", text.lower()):
            vector[zlib.crc32(word.encode()) % 256] += 1.0
        return vector

    def embed_chunks(self, texts):
        self.texts_embedded += len(texts)
        return [self.embed_question(text) for text in texts]


class FakeModel:
    """Returns a fixed reply and remembers what it was sent."""

    def __init__(self, **reply):
        self.reply = {"answer": "25 days.", "sources": ["HR-002"], **reply}
        self.calls = []

    def __call__(self, messages, schema):
        self.calls.append(messages)
        return ModelReply(json.dumps(self.reply), "fake-model", 10, 5)
