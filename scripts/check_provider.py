#!/usr/bin/env python3
"""Validate the LLM provider setup: key, plan, endpoint, model, and optional ZDR.

Usage:
    python scripts/check_provider.py            # probe + one tiny completion
    python scripts/check_provider.py --no-generate
    python scripts/check_provider.py --zdr      # also test zero-data-retention routing
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx

from backend.config import ROOT_DIR, get_settings
from backend.core.llm import ProviderError, probe_completion, probe_provider
from backend.core.vectorstore import index_stats


def mask(key: str) -> str:
    if not key:
        return "<not set>"
    if len(key) <= 8:
        return "*" * len(key)
    return f"{key[:4]}...{key[-4:]} (len {len(key)})"


def line(label: str, value: object) -> None:
    print(f"  {label:<22} {value}")


async def test_zdr() -> None:
    settings = get_settings()
    url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    body = {
        "model": settings.llm_model,
        "messages": [{"role": "user", "content": "ok"}],
        "max_tokens": 5,
    }
    headers = {"Authorization": f"Bearer {settings.api_key}", "x-cmd-zdr": "1"}
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(url, headers=headers, json=body)
    except httpx.HTTPError as exc:
        print(f"  ZDR test               network error: {exc.__class__.__name__}")
        return
    if response.status_code == 200:
        print("  ZDR test               supported (200), zero data retention active")
    elif response.status_code == 422 and "cmd_zdr_no_providers" in response.text:
        print("  ZDR test               NOT supported for this model (422 cmd_zdr_no_providers)")
    else:
        print(f"  ZDR test               status {response.status_code}: {response.text[:160]}")


async def main() -> int:
    parser = argparse.ArgumentParser(description="Check the LLM provider configuration.")
    parser.add_argument("--no-generate", action="store_true", help="skip the tiny completion call")
    parser.add_argument("--zdr", action="store_true", help="test zero-data-retention routing")
    args = parser.parse_args()

    settings = get_settings()
    env_path = ROOT_DIR / ".env"

    print("\nPrivacyPal provider check")
    print("=" * 52)
    line(".env file", "found" if env_path.exists() else "MISSING (copy .env.example)")
    line("API key", mask(settings.api_key))
    line("Base URL", settings.llm_base_url)
    line("Model", settings.llm_model)
    line("ZDR enabled", settings.llm_zdr)
    line("Embeddings", f"{settings.embedding_provider} / {settings.embedding_model}")
    print("-" * 52)

    probe = await probe_provider()
    line("Endpoint reachable", probe.reachable)
    line("HTTP status", probe.status_code)
    line("Latency", f"{probe.latency_ms} ms")
    line("Model listed", probe.model_present)
    line("Models available", probe.models_count)
    line("Result", "OK" if probe.ok else "FAILED")
    print(f"  detail: {probe.detail}")

    generation_ok = False
    if probe.ok and not args.no_generate:
        print("-" * 52)
        try:
            result = await probe_completion()
            generation_ok = True
            line("Generation test", "OK")
            line("Reply", repr(result.text.strip()[:40]))
            if result.usage:
                line("Usage", result.usage)
        except ProviderError as exc:
            line("Generation test", f"FAILED ({exc.status_code or 'no status'})")
            print(f"  detail: {exc}")

    if probe.ok and args.zdr:
        print("-" * 52)
        await test_zdr()

    print("-" * 52)
    index = index_stats()
    line("Vector store", "ready" if index["ready"] else "not built")
    line("Chunks", index["chunks"])
    line("Documents", index["docs"])
    print("=" * 52)

    if not probe.ok:
        print("Next: fix the key/plan above, then re-run `make check`.\n")
        return 1
    if not args.no_generate and not generation_ok:
        print("Endpoint works but generation failed. Check model access and credits.\n")
        return 1
    print("Provider is ready.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
