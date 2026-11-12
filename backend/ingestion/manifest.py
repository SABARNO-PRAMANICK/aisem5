"""Ingestion manifest: provenance, content hashes, and idempotency."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

MANIFEST_VERSION = 1


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def content_hash(text: str) -> str:
    normalised = " ".join(text.split()).encode("utf-8")
    return hashlib.sha256(normalised).hexdigest()


def chunk_id(document_id: str, order: int, text: str) -> str:
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    return f"{document_id}:{order:04d}:{digest}"


def load_manifest(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"version": MANIFEST_VERSION, "generated_at": None, "documents": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {"version": MANIFEST_VERSION, "generated_at": None, "documents": {}}
    data.setdefault("version", MANIFEST_VERSION)
    data.setdefault("documents", {})
    return data


def save_manifest(path: Path, manifest: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    manifest["generated_at"] = utc_now()
    manifest["version"] = MANIFEST_VERSION
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")


def load_sources(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return data.get("sources", [])
    if isinstance(data, list):
        return data
    raise ValueError(f"Unrecognised sources file format: {path}")
