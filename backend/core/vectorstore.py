"""ChromaDB wrapper. Vectors are supplied by us, so no default embedding function is used."""

from __future__ import annotations

import json
from collections.abc import Sequence
from functools import lru_cache
from typing import Any

from backend.config import get_settings


@lru_cache(maxsize=1)
def _client():
    import chromadb

    settings = get_settings()
    settings.chroma_path.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(settings.chroma_path))


@lru_cache(maxsize=1)
def get_collection():
    settings = get_settings()
    return _client().get_or_create_collection(
        name=settings.collection_name,
        embedding_function=None,
        metadata={"hnsw:space": "cosine"},
    )


def reset_collection() -> None:
    settings = get_settings()
    try:
        _client().delete_collection(settings.collection_name)
    except Exception:
        pass
    get_collection.cache_clear()
    get_collection()


def count() -> int:
    try:
        return int(get_collection().count())
    except Exception:
        return 0


def upsert(
    ids: Sequence[str],
    documents: Sequence[str],
    embeddings: Sequence[Sequence[float]],
    metadatas: Sequence[dict[str, Any]],
    batch_size: int = 64,
) -> int:
    collection = get_collection()
    total = 0
    for start in range(0, len(ids), batch_size):
        end = start + batch_size
        collection.upsert(
            ids=list(ids[start:end]),
            documents=list(documents[start:end]),
            embeddings=[list(e) for e in embeddings[start:end]],
            metadatas=list(metadatas[start:end]),
        )
        total += len(ids[start:end])
    return total


def query(
    embedding: Sequence[float],
    n_results: int,
    where: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    collection = get_collection()
    result = collection.query(
        query_embeddings=[list(embedding)],
        n_results=n_results,
        where=where or None,
        include=["documents", "metadatas", "distances"],
    )
    hits: list[dict[str, Any]] = []
    documents = result.get("documents") or [[]]
    metadatas = result.get("metadatas") or [[]]
    distances = result.get("distances") or [[]]
    ids = result.get("ids") or [[]]
    for doc_id, doc, meta, distance in zip(ids[0], documents[0], metadatas[0], distances[0], strict=False):
        similarity = 1.0 - float(distance)
        hits.append(
            {
                "id": doc_id,
                "text": doc,
                "metadata": meta or {},
                "distance": float(distance),
                "similarity": similarity,
            }
        )
    return hits


def all_documents() -> list[dict[str, Any]]:
    """Fetch every stored chunk (used to build the BM25 index)."""
    collection = get_collection()
    result = collection.get(include=["documents", "metadatas"])
    rows: list[dict[str, Any]] = []
    ids = result.get("ids") or []
    documents = result.get("documents") or []
    metadatas = result.get("metadatas") or []
    for doc_id, doc, meta in zip(ids, documents, metadatas, strict=False):
        rows.append({"id": doc_id, "text": doc or "", "metadata": meta or {}})
    return rows


def ids_for_document(document_id: str) -> list[str]:
    collection = get_collection()
    result = collection.get(where={"document_id": document_id}, include=[])
    return list(result.get("ids") or [])


def get_where(where: dict[str, Any]) -> list[dict[str, Any]]:
    """Fetch chunks by metadata filter, used for explicit structural lookups."""
    collection = get_collection()
    result = collection.get(where=where, include=["documents", "metadatas"])
    rows: list[dict[str, Any]] = []
    for doc_id, doc, meta in zip(
        result.get("ids") or [],
        result.get("documents") or [],
        result.get("metadatas") or [],
        strict=False,
    ):
        rows.append({"id": doc_id, "text": doc or "", "metadata": meta or {}})
    return rows


def delete_ids(ids: Sequence[str], batch_size: int = 128) -> int:
    if not ids:
        return 0
    collection = get_collection()
    for start in range(0, len(ids), batch_size):
        end = start + batch_size
        collection.delete(ids=list(ids[start:end]))
    return len(ids)


def index_stats() -> dict[str, Any]:
    settings = get_settings()
    if not settings.chroma_path.exists():
        return {"ready": False, "chunks": 0, "docs": 0, "reason": "vector store not built"}

    docs = 0
    ingested_at = None
    if settings.ingestion_manifest_file.exists():
        try:
            manifest = json.loads(settings.ingestion_manifest_file.read_text(encoding="utf-8"))
            docs = len(manifest.get("documents", {}))
            ingested_at = manifest.get("generated_at")
        except (ValueError, OSError):
            pass

    chunks = count()
    return {
        "ready": chunks > 0,
        "chunks": chunks,
        "docs": docs,
        "ingested_at": ingested_at,
        "embedding_model": settings.embedding_model,
        "reason": None if chunks else "collection is empty",
    }
