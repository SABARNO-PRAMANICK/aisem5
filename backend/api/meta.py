"""Health, public config, source inventory, and feedback endpoints."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Request

from backend.config import get_settings
from backend.core import prompts
from backend.core.llm import probe_provider
from backend.core.vectorstore import index_stats
from backend.schemas import FeedbackRequest

router = APIRouter(prefix="/api", tags=["meta"])

_PROBE_TTL_SECONDS = 60.0
_probe_cache: dict[str, Any] = {"at": 0.0, "value": None}


async def _cached_probe() -> dict[str, Any]:
    now = time.time()
    cached = _probe_cache["value"]
    if cached is not None and (now - _probe_cache["at"]) < _PROBE_TTL_SECONDS:
        return cached
    result = await probe_provider()
    value = result.as_dict()
    _probe_cache.update(at=now, value=value)
    return value


@router.get("/health")
async def health() -> dict[str, Any]:
    settings = get_settings()
    provider = await _cached_probe()
    index = index_stats()
    return {
        "status": "ok" if (provider["ok"] and index["ready"]) else "degraded",
        "provider": provider,
        "index": index,
        "model": settings.llm_model,
        "embedding_model": settings.embedding_model,
        "provider_configured": settings.provider_configured,
        "llm_mode": settings.llm_mode,
        "zdr": settings.llm_zdr,
    }


@router.get("/config")
async def public_config() -> dict[str, Any]:
    settings = get_settings()
    return {
        "assistant_name": "PrivacyPal",
        "scope": prompts.SCOPE_STATEMENT,
        "suggested_questions": prompts.SUGGESTED_QUESTIONS,
        "disclaimer": prompts.DISCLAIMER,
        "retention_notice": prompts.RETENTION_NOTICE,
        "max_message_chars": settings.max_message_chars,
        "rate_limit_per_minute": settings.rate_limit_per_minute,
        "model": settings.llm_model,
    }


@router.get("/sources")
async def sources() -> dict[str, Any]:
    settings = get_settings()
    if not settings.ingestion_manifest_file.exists():
        return {"documents": [], "generated_at": None}
    try:
        manifest = json.loads(settings.ingestion_manifest_file.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {"documents": [], "generated_at": None}

    documents = []
    for doc_id, doc in sorted(manifest.get("documents", {}).items()):
        documents.append(
            {
                "id": doc_id,
                "title": doc.get("title", doc_id),
                "publisher": doc.get("publisher"),
                "url": doc.get("url"),
                "category": doc.get("category"),
                "trust_level": doc.get("trust_level"),
                "published_date": doc.get("published_date"),
                "chunks": doc.get("chunks", 0),
                "ingested_at": doc.get("ingested_at"),
            }
        )
    return {"documents": documents, "generated_at": manifest.get("generated_at")}


@router.post("/feedback")
async def feedback(payload: FeedbackRequest, request: Request) -> dict[str, Any]:
    """Record an anonymous rating. Free-text reasons are deliberately not stored."""
    settings = get_settings()
    path = settings.reports_dir / "feedback.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "session": payload.session_id[:8],
        "message": payload.message_id[:8],
        "rating": payload.rating,
        "had_reason": bool(payload.reason),
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
    return {"ok": True}
