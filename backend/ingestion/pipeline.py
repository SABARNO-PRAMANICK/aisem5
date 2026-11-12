"""Document ingestion pipeline: load → chunk → embed → store → manifest."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.config import get_settings
from backend.core import vectorstore
from backend.core.embeddings import get_embedding_provider
from backend.ingestion import manifest as manifest_io
from backend.ingestion.chunker import chunk_document
from backend.ingestion.loaders import load_path


@dataclass
class IngestResult:
    document_id: str
    title: str
    chunks: int = 0
    status: str = "ok"  # ok | skipped | error
    detail: str | None = None


def resolve_source_file(entry: dict[str, Any]) -> Path | None:
    settings = get_settings()
    document_id = entry["id"]

    curated = settings.curated_dir / f"{document_id}.md"
    if curated.exists():
        return curated

    if entry.get("file"):
        explicit = settings.data_dir / entry["file"]
        if explicit.exists():
            return explicit

    category = entry.get("category", "misc")
    category_dir = settings.raw_dir / category
    if category_dir.exists():
        for path in sorted(category_dir.iterdir()):
            if path.is_file() and (path.stem == document_id or path.stem.startswith(f"{document_id}-")):
                return path

    if settings.raw_dir.exists():
        for path in settings.raw_dir.rglob("*"):
            if path.is_file() and path.stem == document_id:
                return path
    return None


def _metadata(entry: dict[str, Any], chunk, document_id: str) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "document_id": document_id,
        "title": entry.get("title", document_id),
        "category": entry.get("category", "misc"),
        "trust_level": entry.get("trust_level", "unknown"),
        "chunk_order": chunk.order,
    }
    for key in ("publisher", "url", "published_date", "last_verified", "jurisdiction"):
        value = entry.get(key)
        if value:
            metadata[key] = str(value)
    if chunk.section:
        metadata["section"] = str(chunk.section)[:200]
    if chunk.page:
        metadata["page"] = int(chunk.page)
    return metadata


def ingest_source(
    entry: dict[str, Any],
    *,
    force: bool = False,
    progress: Callable[[str], None] | None = None,
) -> IngestResult:
    settings = get_settings()
    document_id = entry["id"]
    title = entry.get("title", document_id)

    path = resolve_source_file(entry)
    if path is None:
        return IngestResult(
            document_id,
            title,
            status="skipped",
            detail="source file not found (run `make fetch` or add it to data/raw manually)",
        )

    try:
        document = load_path(path, title=title)
    except Exception as exc:  # malformed file should not abort the run
        return IngestResult(document_id, title, status="error", detail=f"load failed: {exc}")

    if document.char_count < 200:
        return IngestResult(
            document_id,
            title,
            status="error",
            detail=f"extracted only {document.char_count} characters (scanned PDF or blocked page?)",
        )

    chunks = chunk_document(
        document,
        max_tokens=settings.chunk_tokens,
        overlap_tokens=settings.chunk_overlap,
    )
    if not chunks:
        return IngestResult(document_id, title, status="error", detail="no chunks produced")

    digest = manifest_io.content_hash(document.text)
    manifest = manifest_io.load_manifest(settings.ingestion_manifest_file)
    existing = manifest["documents"].get(document_id, {})

    if (
        not force
        and existing.get("content_hash") == digest
        and existing.get("chunks") == len(chunks)
        and vectorstore.ids_for_document(document_id)
    ):
        return IngestResult(
            document_id,
            title,
            chunks=len(chunks),
            status="skipped",
            detail="unchanged since last ingestion",
        )

    if progress:
        progress(f"embedding {len(chunks)} chunks from {document_id}")

    provider = get_embedding_provider()
    vectors = provider.embed_documents([chunk.text for chunk in chunks])

    ids = [manifest_io.chunk_id(document_id, chunk.order, chunk.text) for chunk in chunks]
    metadatas = [_metadata(entry, chunk, document_id) for chunk in chunks]

    vectorstore.upsert(ids, [chunk.text for chunk in chunks], vectors, metadatas)

    stale = set(vectorstore.ids_for_document(document_id)) - set(ids)
    if stale:
        vectorstore.delete_ids(sorted(stale))

    manifest["documents"][document_id] = {
        "title": title,
        "publisher": entry.get("publisher"),
        "url": entry.get("url"),
        "category": entry.get("category"),
        "trust_level": entry.get("trust_level"),
        "published_date": entry.get("published_date"),
        "last_verified": entry.get("last_verified"),
        "source_path": str(path.relative_to(settings.data_dir)),
        "source_type": document.source_type,
        "chunks": len(chunks),
        "characters": document.char_count,
        "content_hash": digest,
        "ingested_at": manifest_io.utc_now(),
        "embedding_model": provider.name,
    }
    manifest["embedding_model"] = provider.name
    manifest["chunk_tokens"] = settings.chunk_tokens
    manifest["chunk_overlap"] = settings.chunk_overlap
    manifest_io.save_manifest(settings.ingestion_manifest_file, manifest)

    return IngestResult(document_id, title, chunks=len(chunks), status="ok", detail=str(path.name))


def ingest_all(
    entries: list[dict[str, Any]],
    *,
    force: bool = False,
    rebuild: bool = False,
    progress: Callable[[str], None] | None = None,
) -> list[IngestResult]:
    settings = get_settings()
    if rebuild:
        vectorstore.reset_collection()
        manifest_io.save_manifest(
            settings.ingestion_manifest_file,
            {"version": manifest_io.MANIFEST_VERSION, "documents": {}},
        )
    return [ingest_source(entry, force=force, progress=progress) for entry in entries]
