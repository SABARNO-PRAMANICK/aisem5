#!/usr/bin/env python3
"""Retrieval-only inspection. No LLM calls, so it is free and fast.

Usage:
    python scripts/query_cli.py "can Instagram track my location with permission off"
    python scripts/query_cli.py --top-k 10 --final-k 3 "..."
    python scripts/query_cli.py --json "..."
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.core.retrieval import retrieve
from backend.core.vectorstore import index_stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect hybrid retrieval results.")
    parser.add_argument("query", nargs="+", help="the question")
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument("--final-k", type=int, default=None)
    parser.add_argument("--min-score", type=float, default=None)
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    stats = index_stats()
    if not stats["ready"]:
        print("Vector store is empty. Run `make ingest` first.")
        return 1

    query = " ".join(args.query)
    started = time.perf_counter()
    result = retrieve(
        query, top_k=args.top_k, final_k=args.final_k, min_score=args.min_score
    )
    elapsed = int((time.perf_counter() - started) * 1000)

    if args.json:
        print(
            json.dumps(
                {
                    "query": result.query,
                    "has_evidence": result.has_evidence,
                    "top_relevance": result.top_relevance,
                    "candidates": result.candidates,
                    "ms": elapsed,
                    "chunks": [
                        {
                            "n": index,
                            "id": chunk.id,
                            "title": chunk.title,
                            "section": chunk.metadata.get("section"),
                            "page": chunk.metadata.get("page"),
                            "url": chunk.metadata.get("url"),
                            "vector_similarity": round(chunk.vector_similarity or 0, 4),
                            "bm25": round(chunk.bm25_score or 0, 3),
                            "lexical": round(chunk.lexical_coverage, 3),
                            "rrf": round(chunk.rrf_score, 5),
                            "relevance": round(chunk.relevance, 4),
                            "preview": chunk.text[:220],
                        }
                        for index, chunk in enumerate(result.chunks, start=1)
                    ],
                },
                indent=2,
            )
        )
        return 0

    print(f"\nQuery: {result.query}")
    print(
        f"Evidence: {'yes' if result.has_evidence else 'NO'} · "
        f"top relevance {result.top_relevance:.3f} · "
        f"{result.candidates} candidates · {elapsed} ms · "
        f"{stats['docs']} docs / {stats['chunks']} chunks"
    )
    print("=" * 100)

    if not result.chunks:
        print("No chunks selected. The index may be empty or the query too short.")
        return 0

    for index, chunk in enumerate(result.chunks, start=1):
        meta = chunk.metadata
        locator = ", ".join(
            str(value)
            for value in (meta.get("category"), meta.get("section"), meta.get("page"))
            if value
        )
        print(f"\n[{index}] {meta.get('title')} — {meta.get('publisher')}  ({locator})")
        print(f"    {meta.get('url') or '(curated, no URL)'}")
        print(
            f"    vec={chunk.vector_similarity or 0:.3f}  bm25={chunk.bm25_score or 0:.2f}  "
            f"lex={chunk.lexical_coverage:.2f}  rrf={chunk.rrf_score:.4f}  rel={chunk.relevance:.3f}"
        )
        preview = " ".join(chunk.text.split())
        print(f"    {preview[:300]}{'…' if len(preview) > 300 else ''}")

    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
