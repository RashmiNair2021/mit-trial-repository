"""Hybrid retrieval: metadata filters + BM25 + dense vectors + RRF + reranking.

Retrieval modes (used by the evaluation harness to compare approaches):
    keyword        – BM25 only
    vector         – dense only (conventional vector RAG)
    hybrid         – BM25 + dense fused with Reciprocal Rank Fusion
    hybrid_rerank  – hybrid + reranker
    full           – hybrid_rerank + rule-based eligibility gating (done in search service)
"""
from __future__ import annotations

import math
import threading
from dataclasses import dataclass, field

from rank_bm25 import BM25Okapi
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import is_postgres
from app.models import DocumentChunk, Scheme
from app.services.llm.provider import get_embedder
from app.services.retrieval.rerank import get_reranker
from app.services.retrieval.text import expand_query, tokenize

RRF_K = 60


@dataclass
class ChunkHit:
    chunk_id: int
    scheme_id: int
    text: str
    section: str | None
    source_url: str | None
    scheme_version_id: int | None
    document_id: int | None
    scores: dict = field(default_factory=dict)


class _BM25Cache:
    def __init__(self):
        self.lock = threading.Lock()
        self.key = None
        self.bm25: BM25Okapi | None = None
        self.rows: list[tuple] = []

    def get(self, db: Session):
        key = db.execute(select(func.count(DocumentChunk.id), func.max(DocumentChunk.id))).one()
        with self.lock:
            if key != self.key or self.bm25 is None:
                self.rows = db.execute(select(DocumentChunk.id, DocumentChunk.scheme_id, DocumentChunk.text,
                                              DocumentChunk.section, Scheme.name)
                                       .join(Scheme, Scheme.id == DocumentChunk.scheme_id)).all()
                corpus = [tokenize(f"{r[4]} {r[3] or ''} {r[2]}") or ["_"] for r in self.rows]
                self.bm25 = BM25Okapi(corpus) if corpus else None
                self.key = key
            return self.bm25, self.rows


_cache = _BM25Cache()


def invalidate_cache():
    _cache.key = None


def bm25_search(db: Session, query: str, allowed: set[int] | None, k: int = 50) -> list[tuple[int, float]]:
    bm25, rows = _cache.get(db)
    if not bm25:
        return []
    q = tokenize(expand_query(query))
    if not q:
        return []
    scores = bm25.get_scores(q)
    hits = [(rows[i][0], float(sc)) for i, sc in enumerate(scores)
            if sc > 0 and (allowed is None or rows[i][1] in allowed)]
    hits.sort(key=lambda x: -x[1])
    return hits[:k]


def dense_search(db: Session, query: str, allowed: set[int] | None, k: int = 50) -> list[tuple[int, float]]:
    emb = get_embedder()
    try:
        qv = emb.embed([query])[0]
    except Exception:  # noqa: BLE001
        return []
    if is_postgres():
        dist = DocumentChunk.embedding.cosine_distance(qv)
        stmt = (select(DocumentChunk.id, dist.label("d")).where(DocumentChunk.embedding_model == emb.name)
                .order_by(dist).limit(k))
        if allowed is not None:
            stmt = stmt.where(DocumentChunk.scheme_id.in_(allowed or {-1}))
        return [(cid, 1.0 - float(d)) for cid, d in db.execute(stmt)]
    stmt = select(DocumentChunk.id, DocumentChunk.scheme_id, DocumentChunk.embedding).where(
        DocumentChunk.embedding_model == emb.name)
    out = []
    for cid, sid, vec in db.execute(stmt):
        if allowed is not None and sid not in allowed or not vec:
            continue
        dot = sum(a * b for a, b in zip(qv, vec))
        n = math.sqrt(sum(a * a for a in qv)) * math.sqrt(sum(b * b for b in vec)) or 1.0
        out.append((cid, dot / n))
    out.sort(key=lambda x: -x[1])
    return out[:k]


def rrf(*ranked_lists: list[tuple[int, float]], k: int = RRF_K) -> dict[int, float]:
    fused: dict[int, float] = {}
    for lst in ranked_lists:
        for rank, (cid, _) in enumerate(lst):
            fused[cid] = fused.get(cid, 0.0) + 1.0 / (k + rank + 1)
    return fused


def retrieve_chunks(db: Session, query: str, allowed_scheme_ids: set[int] | None, mode: str = "hybrid_rerank",
                    k: int = 40, parsed: dict | None = None) -> list[ChunkHit]:
    sparse = bm25_search(db, query, allowed_scheme_ids) if mode in ("keyword", "hybrid", "hybrid_rerank",
                                                                     "full") else []
    dense = dense_search(db, query, allowed_scheme_ids) if mode in ("vector", "hybrid", "hybrid_rerank",
                                                                     "full") else []
    if mode == "keyword":
        fused = {cid: s for cid, s in sparse}
    elif mode == "vector":
        fused = {cid: s for cid, s in dense}
    else:
        fused = rrf(sparse, dense)
    if not fused:
        return []
    top_ids = sorted(fused, key=lambda c: -fused[c])[: max(k, 60)]
    rows = {c.id: c for c in db.scalars(select(DocumentChunk).where(DocumentChunk.id.in_(top_ids)))}
    sp, dn = dict(sparse), dict(dense)
    hits = [ChunkHit(chunk_id=c.id, scheme_id=c.scheme_id, text=c.text, section=c.section, source_url=c.source_url,
                     scheme_version_id=c.scheme_version_id, document_id=c.document_id,
                     scores={"fused": fused[c.id], "bm25": sp.get(c.id), "dense": dn.get(c.id)})
            for cid in top_ids if (c := rows.get(cid))]
    if mode in ("hybrid_rerank", "full") and hits:
        names = dict(db.execute(select(Scheme.id, Scheme.name).where(
            Scheme.id.in_({h.scheme_id for h in hits}))).all())
        hits = get_reranker().rerank(query, hits, names, parsed or {})
    return hits[:k]


def aggregate_by_scheme(hits: list[ChunkHit], mode: str) -> list[tuple[int, float, list[ChunkHit]]]:
    """Scheme score = best chunk + small bonus for additional supporting chunks."""
    per: dict[int, list[ChunkHit]] = {}
    for h in hits:
        per.setdefault(h.scheme_id, []).append(h)
    key = "rerank" if mode in ("hybrid_rerank", "full") else "fused"
    out = []
    for sid, hs in per.items():
        vals = sorted((h.scores.get(key) or h.scores.get("fused") or 0.0 for h in hs), reverse=True)
        score = vals[0] + 0.1 * sum(vals[1:3])
        out.append((sid, score, hs))
    out.sort(key=lambda x: -x[1])
    return out
