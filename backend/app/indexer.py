"""Small BM25 index over manual pages. Tokens keep alphanumerics so codes like P0301 match exactly."""

import math
import re
from collections import Counter
from typing import Any

from . import store

_TOKEN = re.compile(r"[a-z0-9]+")
CHUNK, OVERLAP = 1500, 200


# Filler words that carry no topic. Left in, they let a page full of "what should you do if the..." outrank
# the page that actually covers the brake warning light. Codes and part names (p0301, brake) are never filler.
STOPWORDS = frozenset(
    "a an and are as at be been by can could did do does for from had has have how i if in into is it its "
    "me my of on or our should so than that the their them then there these they this to was we were what "
    "when where which who why will with would you your".split()
)


def tokenize(text: str) -> list[str]:
    tokens = _TOKEN.findall(text.lower())
    kept = [t for t in tokens if t not in STOPWORDS]
    return kept or tokens  # all-filler text falls back to the raw tokens so it still matches something


def make_chunks(pages: list[str]) -> list[tuple[int, str]]:
    chunks = []
    for i, text in enumerate(pages, start=1):
        if not text:
            continue
        if len(text) <= CHUNK + OVERLAP:
            chunks.append((i, text))
            continue
        start = 0
        while start < len(text):
            chunks.append((i, text[start : start + CHUNK]))
            start += CHUNK - OVERLAP
    return chunks


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(d) for d in docs]
        self.len = [len(d) for d in docs]
        self.avg = (sum(self.len) / len(docs)) if docs else 0
        df: Counter[str] = Counter()
        for t in self.tf:
            df.update(t.keys())
        n = len(docs)
        self.idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}

    def score(self, query: list[str], i: int) -> float:
        s, tf = 0.0, self.tf[i]
        for w in set(query):
            f = tf.get(w)
            if f:
                s += (
                    self.idf[w]
                    * f
                    * (self.k1 + 1)
                    / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
                )
        return s


class VehicleIndex:
    def __init__(self, manuals: list[dict[str, Any]]):
        self.entries: list[dict[str, Any]] = []  # manual ref number (1-based), id, title, page, text
        for n, m in enumerate(manuals, start=1):
            for page, text in make_chunks(store.get_manual_pages(m["id"])):
                self.entries.append(
                    {"ref": n, "manual_id": m["id"], "title": m["title"], "page": page, "text": text}
                )
        self.bm25 = BM25([tokenize(e["text"]) for e in self.entries])

    def search(self, query: str, k: int = 6) -> list[dict[str, Any]]:
        q = tokenize(query)
        if not q or not self.entries:
            return []
        scored = sorted(((self.bm25.score(q, i), i) for i in range(len(self.entries))), reverse=True)
        return [{**self.entries[i], "score": round(s, 2)} for s, i in scored[:k] if s > 0]


_cache: dict[str, tuple[tuple[str, ...], VehicleIndex]] = {}


def get_index(vehicle_id: str) -> VehicleIndex:
    manuals = store.list_manuals(vehicle_id)
    sig = tuple(m["id"] for m in manuals)
    hit = _cache.get(vehicle_id)
    if hit and hit[0] == sig:
        return hit[1]
    idx = VehicleIndex(manuals)
    _cache[vehicle_id] = (sig, idx)
    return idx


def forget(vehicle_id: str) -> None:
    _cache.pop(vehicle_id, None)
