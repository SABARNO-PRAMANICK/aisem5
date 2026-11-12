#!/usr/bin/env python3
"""Download and verify knowledge-base sources listed in data/sources.json.

Design notes:
  * verified, not crawling: only the URLs in the manifest are requested
  * polite: one request at a time with a delay, project User-Agent
  * idempotent: existing files are kept unless --force
  * resilient: a moved or blocked page never aborts the run; it is reported

Usage:
    python scripts/fetch_sources.py
    python scripts/fetch_sources.py --verify
    python scripts/fetch_sources.py --category laws --force
    python scripts/fetch_sources.py --id dpdp-act-2023
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx

from backend.config import get_settings
from backend.ingestion.manifest import load_sources

USER_AGENT = "PrivacyPal-KB/1.0 (academic project; contact via repository)"
DELAY_SECONDS = 0.5


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def existing_stem_file(directory: Path, document_id: str) -> Path | None:
    if not directory.exists():
        return None
    for path in sorted(directory.iterdir()):
        if path.is_file() and path.stem == document_id:
            return path
    return None


def choose_extension(entry: dict, content_type: str) -> str:
    if "pdf" in content_type:
        return ".pdf"
    if "html" in content_type or "xml" in content_type:
        return ".html"
    if "text/plain" in content_type:
        return ".txt"
    return {"pdf": ".pdf", "html": ".html", "txt": ".txt"}.get(entry.get("type", ""), ".html")


async def fetch_one(client: httpx.AsyncClient, entry: dict, *, force: bool, verify_only: bool) -> dict:
    settings = get_settings()
    document_id = entry["id"]
    result: dict = {
        "id": document_id,
        "title": entry.get("title"),
        "category": entry.get("category"),
        "url": entry.get("url"),
        "status": "skipped",
        "detail": None,
        "path": None,
        "bytes": None,
        "checked_at": utc_now(),
    }

    if entry.get("type") in {"curated", "manual"}:
        detail = (
            "curated document, no download needed"
            if entry.get("type") == "curated"
            else "manual source, no automated fetch"
        )
        result.update(status="local", detail=detail)
        return result

    url = entry.get("url")
    if not url:
        result.update(status="manual", detail="no URL; place the file in data/raw manually")
        return result

    category_dir = settings.raw_dir / entry.get("category", "misc")
    category_dir.mkdir(parents=True, exist_ok=True)

    existing = existing_stem_file(category_dir, document_id)
    if existing and not force:
        result.update(status="exists", path=str(existing.relative_to(settings.data_dir)), bytes=existing.stat().st_size)
        return result

    if verify_only:
        try:
            response = await client.head(url)
            if response.status_code >= 400:
                response = await client.get(url)
            ok = response.status_code < 400
            result.update(
                status="reachable" if ok else "failed",
                detail=f"HTTP {response.status_code}",
            )
        except httpx.HTTPError as exc:
            result.update(status="failed", detail=f"{exc.__class__.__name__}: {exc}")
        return result

    try:
        async with client.stream("GET", url) as response:
            if response.status_code >= 400:
                result.update(status="failed", detail=f"HTTP {response.status_code}")
                return result
            content_type = response.headers.get("content-type", "").lower()
            extension = choose_extension(entry, content_type)
            target = category_dir / f"{document_id}{extension}"
            temporary = target.with_suffix(target.suffix + ".part")
            total = 0
            with temporary.open("wb") as handle:
                async for chunk in response.aiter_bytes(65536):
                    handle.write(chunk)
                    total += len(chunk)
            temporary.replace(target)

            # a re-download can change extension; drop stale variants
            for path in category_dir.iterdir():
                if path.is_file() and path.stem == document_id and path != target:
                    path.unlink()

            result.update(
                status="downloaded",
                path=str(target.relative_to(settings.data_dir)),
                bytes=total,
                detail=f"{content_type or 'unknown type'}",
            )
            if entry.get("type") == "pdf" and "pdf" not in content_type:
                result["detail"] += " — warning: expected a PDF"
    except httpx.HTTPError as exc:
        result.update(status="failed", detail=f"{exc.__class__.__name__}: {exc}")
    return result


async def run(args: argparse.Namespace) -> int:
    settings = get_settings()
    sources = load_sources(settings.sources_file)

    if args.category:
        sources = [s for s in sources if s.get("category") == args.category]
    if args.id:
        sources = [s for s in sources if s.get("id") == args.id]

    if not sources:
        print("No sources matched the filter.")
        return 1

    print(f"\n{'DOCUMENT':<38} {'STATUS':<12} DETAIL")
    print("-" * 92)

    results: list[dict] = []
    async with httpx.AsyncClient(
        follow_redirects=True,
        timeout=httpx.Timeout(90.0, connect=20.0),
        headers={"User-Agent": USER_AGENT},
    ) as client:
        for index, entry in enumerate(sources):
            if index and entry.get("type") != "curated" and entry.get("url"):
                await asyncio.sleep(DELAY_SECONDS)
            result = await fetch_one(client, entry, force=args.force, verify_only=args.verify)
            results.append(result)
            detail = (result.get("detail") or "")[:44]
            print(f"{result['id']:<38} {result['status']:<12} {detail}")

    settings.manifests_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "generated_at": utc_now(),
        "verify_only": args.verify,
        "results": results,
    }
    settings.fetch_report_file.write_text(json.dumps(report, indent=2), encoding="utf-8")

    counts: dict[str, int] = {}
    for result in results:
        counts[result["status"]] = counts.get(result["status"], 0) + 1
    print("-" * 92)
    print("Summary: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))
    failed = [r for r in results if r["status"] in {"failed"}]
    if failed:
        print("\nNeeds attention (download manually into data/raw/<category>/):")
        for item in failed:
            print(f"  - {item['id']}: {item.get('detail')}  {item.get('url')}")
    print(f"\nReport: {settings.fetch_report_file.relative_to(settings.data_dir.parent)}\n")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch knowledge-base sources.")
    parser.add_argument("--category", help="only this category")
    parser.add_argument("--id", help="only this document id")
    parser.add_argument("--force", action="store_true", help="re-download even if present")
    parser.add_argument("--verify", action="store_true", help="check reachability only, do not save")
    args = parser.parse_args()
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
