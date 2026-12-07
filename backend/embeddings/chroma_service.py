from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings


class ChromaService:
    """Persist repository chunks for semantic retrieval."""

    def __init__(self, persist_directory: str) -> None:
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(self.persist_directory),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(name="repository_chunks")

    def upsert_chunks(
        self,
        ids: list[str],
        documents: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict[str, Any]],
    ) -> None:
        self._collection.upsert(ids=ids, documents=documents, embeddings=embeddings, metadatas=metadatas)

    def search(
        self,
        query_embedding: list[float],
        repository_id: str | None = None,
        top_k: int = 5,
        chunk_type: str | None = None,
        allowed_repository_ids: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        if allowed_repository_ids is not None:
            if not allowed_repository_ids:
                return []
            if repository_id:
                if repository_id not in allowed_repository_ids:
                    return []
                repo_filter: dict[str, Any] = {"repository_id": repository_id}
            else:
                repo_filter = {"repository_id": {"$in": allowed_repository_ids}}
        elif repository_id:
            repo_filter = {"repository_id": repository_id}
        else:
            repo_filter = {}

        if chunk_type and repo_filter:
            where_filter: dict[str, Any] | None = {"$and": [repo_filter, {"chunk_type": chunk_type}]}
        elif chunk_type:
            where_filter = {"chunk_type": chunk_type}
        else:
            where_filter = repo_filter or None

        query_kwargs: dict[str, Any] = {
            "query_embeddings": [query_embedding],
            "n_results": top_k,
            "include": ["documents", "metadatas", "distances"],
        }
        if where_filter is not None:
            query_kwargs["where"] = where_filter

        result = self._collection.query(**query_kwargs)
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]
        hits: list[dict[str, Any]] = []
        for index, document in enumerate(documents):
            hits.append(
                {
                    "id": result.get("ids", [[]])[0][index],
                    "content": document,
                    "metadata": metadatas[index] if index < len(metadatas) else {},
                    "score": 1.0 - float(distances[index]) if index < len(distances) else 0.0,
                }
            )
        return hits

    def delete_chunks(self, ids: list[str]) -> None:
        if not ids:
            return
        self._collection.delete(ids=ids)
