"""Hybrid search over the handbook: keyword (BM25) + concept (LSA), fused by rank.

The browser demo (frontend/src/search.ts) implements the same steps on the same
index file, so the two give identical rankings. tests/test_search.py checks both
the behaviour and that parity.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

STOPWORDS = sorted(set("""
a about above after again against all am an and any are as at be because been before being below between both
but by can could did do does doing down during each few for from further had has have having he her here hers
him his how i if in into is it its itself just me more most my no nor not now of off on once only or other our
ours out over own same she should so some such than that the their theirs them then there these they this those
through to too under until up very was we were what when where which while who whom why will with would you your
yours get got also may might must shall us via per etc
""".split()))
_STOP = set(STOPWORDS)
K1, B = 1.2, 0.75
RRF_K = 60
POOL = 50
COVER_MIN = 8.8
NAV = re.compile(r"^(refer to|see |check out|learn more|for more (information|details)|visit |read )", re.I)


def tokenize(text: str) -> list[str]:
    out = []
    for t in re.split(r"[^a-z0-9]+", text.lower()):
        if len(t) < 2 or t in _STOP:
            continue
        if len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]
        out.append(t)
    return out


def doc_text(c: dict) -> str:
    # Title and the page's own keyword tags count twice: they say what the page is about.
    meta = f"{c['title']} {c.get('keywords', '')}"
    return f"{meta} {meta} {c['heading']} {c['text']}"


@dataclass
class Hit:
    chunk: dict
    score: float
    bm25_rank: int | None
    lsa_rank: int | None


class Index:
    def __init__(self, data: dict):
        self.data = data
        self.chunks = data["chunks"]
        self.docs = [tokenize(doc_text(c)) for c in self.chunks]
        self.tf = [Counter(d) for d in self.docs]
        self.len = np.array([len(d) for d in self.docs], dtype=float)
        self.avg = float(self.len.mean())
        df = Counter(t for d in self.tf for t in d)
        n = len(self.docs)
        self.bm25_idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        lsa = data.get("lsa")
        if lsa:
            self.vocab = {t: i for i, t in enumerate(lsa["vocab"])}
            self.lsa_idf = np.array(lsa["idf"], dtype=float)
            self.components = np.array(lsa["components"], dtype=float) * lsa["components_scale"]
            self.doc_vecs = np.array(lsa["docs"], dtype=float) * lsa["docs_scale"]
            self.doc_vecs /= np.linalg.norm(self.doc_vecs, axis=1, keepdims=True) + 1e-9

    @classmethod
    def load(cls, path: str | Path) -> "Index":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    # -- keyword ---------------------------------------------------------
    def bm25(self, q: list[str]) -> np.ndarray:
        scores = np.zeros(len(self.docs))
        for t in set(q):
            idf = self.bm25_idf.get(t)
            if idf is None:
                continue
            for i, tf in enumerate(self.tf):
                f = tf.get(t)
                if f:
                    scores[i] += idf * f * (K1 + 1) / (f + K1 * (1 - B + B * self.len[i] / self.avg))
        return scores

    # -- concept ---------------------------------------------------------
    def lsa_vector(self, q: list[str]) -> np.ndarray | None:
        counts = Counter(t for t in q if t in self.vocab)
        if not counts:
            return None
        v = np.zeros(len(self.vocab))
        for t, c in counts.items():
            v[self.vocab[t]] = (1 + math.log(c)) * self.lsa_idf[self.vocab[t]]
        v /= np.linalg.norm(v) + 1e-9
        z = self.components @ v
        return z / (np.linalg.norm(z) + 1e-9)

    def lsa(self, q: list[str]) -> np.ndarray:
        z = self.lsa_vector(q)
        return np.zeros(len(self.docs)) if z is None else self.doc_vecs @ z

    # -- hybrid ----------------------------------------------------------
    def search(self, query: str, k: int = 5, mode: str = "hybrid") -> list[Hit]:
        q = tokenize(query)
        if not q:
            return []
        kw, cs = self.bm25(q), self.lsa(q)
        kw_order = [i for i in np.argsort(-kw, kind="stable") if kw[i] > 0][:POOL]
        cs_order = [i for i in np.argsort(-cs, kind="stable") if cs[i] > 0][:POOL]
        kw_rank = {int(i): r for r, i in enumerate(kw_order)}
        cs_rank = {int(i): r for r, i in enumerate(cs_order)}
        if mode == "bm25":
            fused = {i: kw[i] for i in kw_rank}
        elif mode == "lsa":
            fused = {i: cs[i] for i in cs_rank}
        else:
            fused = {}
            for i in set(kw_rank) | set(cs_rank):
                fused[i] = sum(1 / (RRF_K + r + 1) for r in (kw_rank.get(i), cs_rank.get(i)) if r is not None)
        order, pages = [], set()
        for i in sorted(fused, key=lambda i: (-fused[i], i)):
            page = self.chunks[i]["page"]
            if page in pages:
                continue  # one best section per page
            pages.add(page)
            order.append(i)
            if len(order) == k:
                break
        return [Hit(self.chunks[i], float(fused[i]), kw_rank.get(i), cs_rank.get(i)) for i in order]

    # -- extractive answer -----------------------------------------------
    def covered(self, query: str) -> bool:
        """True when the best keyword match shares at least two words with the question
        and scores at least COVER_MIN. Both cut-offs were set on data/eval-questions.json."""
        q = list(set(tokenize(query)))
        if not q:
            return False
        kw = self.bm25(q)
        best = int(kw.argmax())
        matched = sum(1 for t in q if self.tf[best].get(t))
        return matched >= 2 and float(kw[best]) >= COVER_MIN

    def extract(self, query: str, hits: list[Hit], n: int = 3) -> list[dict]:
        q = set(tokenize(query))
        cands = []
        for h_i, h in enumerate(hits[:3]):
            for s in split_sentences(h.chunk["text"]):
                if NAV.match(s) or len(s.split()) < 5:
                    continue  # skip "see the page for more" style pointers
                toks = set(tokenize(s))
                overlap = sum(self.bm25_idf.get(t, 0.0) for t in q & toks)
                if overlap <= 0:
                    continue
                cands.append((overlap * (1.0 - 0.05 * h_i), h_i, s))
        cands.sort(key=lambda c: -c[0])
        picked = cands[:n]
        picked.sort(key=lambda c: (c[1], hits[c[1]].chunk["text"].find(c[2])))
        return [{"text": s, "source": h_i + 1} for _, h_i, s in picked]


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"(])|\n+", text)
    return [p.strip(" -") for p in parts if p.strip(" -")]


def build_lsa(chunks: list[dict], vocab_size: int = 3000, dims: int = 128) -> dict:
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import TfidfVectorizer

    vec = TfidfVectorizer(tokenizer=tokenize, lowercase=False, token_pattern=None,
                          sublinear_tf=True, max_features=vocab_size, min_df=2, norm="l2")
    X = vec.fit_transform([doc_text(c) for c in chunks])
    svd = TruncatedSVD(n_components=dims, random_state=550, n_iter=8)
    D = svd.fit_transform(X)
    comps = svd.components_

    def q8(a: np.ndarray) -> tuple[list, float]:
        scale = float(np.abs(a).max()) / 127
        return np.round(a / scale).astype(int).tolist(), scale

    c8, cs = q8(comps)
    d8, ds = q8(D)
    return {"vocab": vec.get_feature_names_out().tolist(), "idf": [round(float(v), 5) for v in vec.idf_],
            "components": c8, "components_scale": cs, "docs": d8, "docs_scale": ds,
            "explained_variance": round(float(svd.explained_variance_ratio_.sum()), 4)}
