"""Finds the pages most likely to answer a question.

Two searches run side by side and their rankings are merged:
  1. Keyword search (BM25): good for exact terms, names and numbers.
  2. Meaning search (multilingual embeddings): lets a Malay question find an English page.
"""
import logging
import math
import re
import threading
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np

from . import config, db

log = logging.getLogger(__name__)

STOPWORDS = set(
    "yang dan di ke dari daripada untuk dengan pada dalam adalah ialah ini itu oleh bagi atau akan "
    "the a an of and or to in on for with is are was were be by at as that this it from "
    "apa apakah siapa bila mana bagaimana what who when where which how does do".split()
)


@dataclass
class Page:
    document: str
    page: int
    text: str


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"\w+", text.lower()) if len(w) > 1 and w not in STOPWORDS]


class Embedder:
    """Runs locally. Downloads about 220 MB once, on first use."""

    def __init__(self):
        self._model = None
        self.failed = False

    def encode(self, texts: list[str]) -> np.ndarray | None:
        if self.failed:
            return None
        try:
            if self._model is None:
                from fastembed import TextEmbedding
                self._model = TextEmbedding(config.EMBEDDING_MODEL)
            vectors = np.array(list(self._model.embed(texts, batch_size=32)), dtype=np.float32)
            return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9)
        except Exception as e:
            log.warning("Embedding model unavailable, using keyword search only: %s", e)
            self.failed = True
            return None


class Search:
    def __init__(self, embedder=None):
        self.embedder = embedder or Embedder()
        self._signature = None
        self._lock = threading.Lock()

    def refresh(self):
        """Rebuild the in-memory index if documents were added or removed."""
        with self._lock:
            with db.connect() as con:
                signature = tuple(con.execute("SELECT COUNT(*), MAX(id), SUM(id) FROM chunks").fetchone())
                if signature == self._signature:
                    return
                rows = con.execute("SELECT id, document_id, page, text, embedding FROM chunks ORDER BY id").fetchall()
            self._embed_missing(rows)
            with db.connect() as con:
                rows = con.execute("SELECT id, document_id, page, text, embedding FROM chunks ORDER BY id").fetchall()

            self.keys = [(r["document_id"], r["page"]) for r in rows]
            self.counts = [Counter(words(r["text"])) for r in rows]
            self.lengths = [sum(c.values()) for c in self.counts]
            self.average = (sum(self.lengths) / len(rows)) if rows else 1
            self.seen_in = Counter(w for c in self.counts for w in c)
            ready = rows and all(r["embedding"] for r in rows)
            self.vectors = np.stack([np.frombuffer(r["embedding"], np.float32) for r in rows]) if ready else None
            self._signature = signature

    def _embed_missing(self, rows):
        missing = [r for r in rows if r["embedding"] is None]
        if not missing:
            return
        vectors = self.embedder.encode([r["text"] for r in missing])
        if vectors is not None:
            with db.connect() as con:
                con.executemany(
                    "UPDATE chunks SET embedding = ? WHERE id = ?",
                    [(v.tobytes(), r["id"]) for v, r in zip(vectors, missing)],
                )

    def _keyword_ranking(self, query: str) -> list[int]:
        k1, b, n = 1.5, 0.75, len(self.counts)
        scores = np.zeros(n)
        for word in set(words(query)):
            if word not in self.seen_in:
                continue
            rarity = math.log(1 + (n - self.seen_in[word] + 0.5) / (self.seen_in[word] + 0.5))
            for i, count in enumerate(self.counts):
                if tf := count.get(word):
                    scores[i] += rarity * tf * (k1 + 1) / (tf + k1 * (1 - b + b * self.lengths[i] / self.average))
        return [int(i) for i in np.argsort(-scores)[:30] if scores[i] > 0]

    def _meaning_ranking(self, query: str) -> list[int]:
        if self.vectors is None:
            return []
        vector = self.embedder.encode([query])
        if vector is None:
            return []
        return [int(i) for i in np.argsort(-(self.vectors @ vector[0]))[:30]]

    def find_pages(self, queries: list[str], limit: int = config.PAGES_FOR_ANSWER) -> list[Page]:
        """Reciprocal rank fusion: a page ranked high by several searches wins."""
        self.refresh()
        if not self.keys:
            return []
        scores = defaultdict(float)
        for query in queries:
            for ranking in (self._keyword_ranking(query), self._meaning_ranking(query)):
                best_rank = {}
                for rank, i in enumerate(ranking):
                    best_rank.setdefault(self.keys[i], rank)
                for key, rank in best_rank.items():
                    scores[key] += 1 / (60 + rank)
        top = sorted(scores, key=scores.get, reverse=True)[:limit]
        with db.connect() as con:
            found = [
                con.execute(
                    "SELECT d.name, p.page, p.text FROM pages p JOIN documents d ON d.id = p.document_id"
                    " WHERE p.document_id = ? AND p.page = ?", key).fetchone()
                for key in top
            ]
        return [Page(r["name"], r["page"], r["text"]) for r in found if r]

    def add_next_pages(self, pages: list[Page]) -> list[Page]:
        """Put the following page after each result, because lists often continue overleaf."""
        have = {(p.document, p.page) for p in pages}
        result = []
        with db.connect() as con:
            for p in pages:
                result.append(p)
                if (p.document, p.page + 1) in have:
                    continue
                row = con.execute(
                    "SELECT p.text FROM pages p JOIN documents d ON d.id = p.document_id"
                    " WHERE d.name = ? AND p.page = ?", (p.document, p.page + 1)).fetchone()
                if row and row["text"]:
                    have.add((p.document, p.page + 1))
                    result.append(Page(p.document, p.page + 1, row["text"]))
        return result
