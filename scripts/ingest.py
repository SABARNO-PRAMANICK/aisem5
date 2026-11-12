#!/usr/bin/env python3
"""Ingest knowledge-base documents into the vector store.

Usage:
    python scripts/ingest.py --all
    python scripts/ingest.py --category laws
    python scripts/ingest.py --doc dpdp-act-2023
    python scripts/ingest.py --all --rebuild
    python scripts/ingest.py --all --force
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import get_settings
from backend.core import vectorstore
from backend.ingestion.manifest import load_sources
from backend.ingestion.pipeline import ingest_all


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest documents into ChromaDB.")
    selector = parser.add_mutually_exclusive_group(required=True)
    selector.add_argument("--all", action="store_true", help="every source in the manifest")
    selector.add_argument("--category", help="only this category")
    selector.add_argument("--doc", help="only this document id")
    parser.add_argument("--rebuild", action="store_true", help="drop the collection first")
    parser.add_argument("--force", action="store_true", help="re-embed even if unchanged")
    args = parser.parse_args()

    settings = get_settings()
    if not settings.sources_file.exists():
        print(f"Missing {settings.sources_file}. Create the manifest first.")
        return 1

    sources = load_sources(settings.sources_file)
    if args.category:
        sources = [s for s in sources if s.get("category") == args.category]
    elif args.doc:
        sources = [s for s in sources if s.get("id") == args.doc]

    if not sources:
        print("No sources matched the filter.")
        return 1

    print(f"\nIngesting {len(sources)} source(s) "
          f"(chunk {settings.chunk_tokens} tok / overlap {settings.chunk_overlap}, "
          f"embeddings {settings.embedding_model})")
    print("-" * 92)

    def progress(message: str) -> None:
        print(f"    · {message}")

    results = ingest_all(sources, force=args.force, rebuild=args.rebuild, progress=progress)

    print("-" * 92)
    print(f"{'DOCUMENT':<38} {'STATUS':<10} {'CHUNKS':>6}  DETAIL")
    for result in results:
        detail = (result.detail or "")[:34]
        print(f"{result.document_id:<38} {result.status:<10} {result.chunks:>6}  {detail}")

    errors = [r for r in results if r.status == "error"]
    ingested = [r for r in results if r.status == "ok"]
    skipped = [r for r in results if r.status == "skipped"]
    total_chunks = vectorstore.count()

    print("-" * 92)
    print(
        f"Summary: {len(ingested)} ingested, {len(skipped)} skipped, "
        f"{len(errors)} error(s) · {total_chunks} chunks in the collection"
    )

    if skipped:
        print("\nSkipped (no local file — run `make fetch` or add the document manually):")
        for result in skipped:
            print(f"  - {result.document_id}: {result.detail}")

    if errors:
        print("\nErrors:")
        for result in errors:
            print(f"  - {result.document_id}: {result.detail}")
        print()
        return 1

    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
