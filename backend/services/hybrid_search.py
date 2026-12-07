from __future__ import annotations

import re
from typing import Any

from rank_bm25 import BM25Okapi
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import ChunkRecord, FileRecord

RRF_K = 60.0


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


def reciprocal_rank_fusion(ranked_lists: list[list[tuple[str, float, dict[str, Any]]]], k: float = RRF_K) -> list[dict[str, Any]]:
    """Fuse multiple ranked result lists using Reciprocal Rank Fusion.

    Each entry in a ranked list is ``(id, score, metadata)``. Returns a single
    deduplicated list sorted by fused score, annotated with the per-list scores.
    """
    fused: dict[str, dict[str, Any]] = {}
    for list_index, ranked in enumerate(ranked_lists):
        for rank, (chunk_id, score, metadata) in enumerate(ranked):
            entry = fused.setdefault(
                chunk_id,
                {"id": chunk_id, "content": metadata.get("_content", ""), "metadata": {m: v for m, v in metadata.items() if not m.startswith("_")}, "score": 0.0},
            )
            entry.setdefault("_scores", {})[list_index] = round(float(score), 6)
            entry["score"] += 1.0 / (k + rank + 1)

    merged = sorted(fused.values(), key=lambda e: e["score"], reverse=True)
    for entry in merged:
        entry["metadata"] = {**entry["metadata"], "fusion": entry.pop("_scores")}
    return merged


class HybridSearch:
    """Combine lexical BM25 over persisted chunks with vector search, fused by RRF."""

    def __init__(self, session: AsyncSession, retriever: Any) -> None:
        self.session = session
        self.retriever = retriever

    async def _load_chunks(
        self,
        repository_id: str | None,
        allowed_repository_ids: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        if allowed_repository_ids is not None:
            if not allowed_repository_ids:
                return []
            if repository_id and repository_id not in allowed_repository_ids:
                return []

        query = select(ChunkRecord.id, ChunkRecord.content, ChunkRecord.metadata_json, FileRecord.path).join(
            FileRecord, FileRecord.id == ChunkRecord.file_id
        )
        if repository_id:
            query = query.where(FileRecord.repository_id == repository_id)
        elif allowed_repository_ids is not None:
            query = query.where(FileRecord.repository_id.in_(allowed_repository_ids))
        query = query.order_by(ChunkRecord.chunk_index)
        rows = (await self.session.execute(query)).all()
        return [
            {
                "id": row[0],
                "content": row[1] or "",
                "metadata": dict(row[2] or {}),
                "path": row[3],
            }
            for row in rows
        ]

    def _bm25_rank(self, query: str, chunks: list[dict[str, Any]], top_k: int) -> list[tuple[str, float, dict[str, Any]]]:
        if not chunks:
            return []
        corpus = [_tokenize(c["content"]) for c in chunks]
        bm25 = BM25Okapi(corpus)
        scores = bm25.get_scores(_tokenize(query))
        ranked = sorted(range(len(chunks)), key=lambda i: scores[i], reverse=True)[: top_k * 2]
        out: list[tuple[str, float, dict[str, Any]]] = []
        for i in ranked:
            chunk = chunks[i]
            meta = {
                **chunk["metadata"],
                "path": chunk.get("path"),
                "repository_id": chunk["metadata"].get("repository_id"),
                "chunk_type": chunk["metadata"].get("chunk_type", "other"),
                "source": "lexical",
                "_content": chunk["content"],
            }
            out.append((chunk["id"], float(scores[i]), meta))
        return out

    async def hybrid_search(
        self,
        query: str,
        repository_id: str | None = None,
        top_k: int = 8,
        chunk_type: str | None = None,
        allowed_repository_ids: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        chunks = (
            await self._load_chunks(repository_id, allowed_repository_ids=allowed_repository_ids)
            if allowed_repository_ids is not None
            else await self._load_chunks(repository_id)
        )
        ranked_lists: list[list[tuple[str, float, dict[str, Any]]]] = []

        bm25_hits = self._bm25_rank(query, chunks, top_k)
        if bm25_hits:
            ranked_lists.append(bm25_hits)

        if self.retriever is not None:
            try:
                vector_hits = await self.retriever.retrieve(
                    query,
                    repository_id=repository_id,
                    top_k=top_k,
                    chunk_type=chunk_type,
                    allowed_repository_ids=allowed_repository_ids,
                )
                vector_ranked = [
                    (
                        hit.get("id") or hit.get("content", "")[:64],
                        float(hit.get("score", 0.0)),
                        {**hit.get("metadata", {}), "content": hit.get("content", ""), "source": "vector", "_content": hit.get("content", "")},
                    )
                    for hit in vector_hits
                ]
                ranked_lists.append(vector_ranked)
            except Exception:
                # Vector retrieval may be unavailable (no embeddings); lexical only is fine.
                ranked_lists.append([])

        if not ranked_lists:
            return []

        fused = reciprocal_rank_fusion(ranked_lists, k=RRF_K)
        for entry in fused:
            entry["metadata"]["source"] = "hybrid"
        return fused[:top_k]

    async def lexical_search(
        self,
        query: str,
        repository_id: str | None = None,
        top_k: int = 8,
        allowed_repository_ids: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        chunks = (
            await self._load_chunks(repository_id, allowed_repository_ids=allowed_repository_ids)
            if allowed_repository_ids is not None
            else await self._load_chunks(repository_id)
        )
        ranked = self._bm25_rank(query, chunks, top_k)
        results: list[dict[str, Any]] = []
        for chunk_id, score, meta in ranked[:top_k]:
            results.append(
                {
                    "id": chunk_id,
                    "content": meta.pop("_content"),
                    "metadata": {k: v for k, v in meta.items() if not k.startswith("_")},
                    "score": round(score, 6),
                }
            )
        return results
