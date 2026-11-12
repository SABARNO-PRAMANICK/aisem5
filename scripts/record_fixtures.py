#!/usr/bin/env python3
"""Record real model answers into the cache used by LLM_MODE=cache.

Each snapshot is keyed on the question plus the retrieved evidence, so an answer
stays bound to the evidence it was written from. Re-run this after changing the
knowledge base or the prompt.

Usage:
    python scripts/record_fixtures.py                 # demo set
    python scripts/record_fixtures.py --only q1 q2
    python scripts/record_fixtures.py --force         # overwrite existing slots
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import get_settings
from backend.core import llm
from backend.core.chat_service import prepare

DEMO_QUESTIONS: list[str] = [
    "Can Instagram track my location if I turn off location permission?",
    "How do I turn on multi-factor authentication and what kind should I use?",
    "What should I do if I accidentally shared an OTP with someone?",
    "What is the DPDP Act, 2023 and what rights does it give me?",
    "Are cookies the only way websites track me?",
    "Does private browsing make me anonymous?",
    "How do I disable microphone access for an app on Android?",
    "What are the warning signs of a SIM swap?",
    "What should I do if I clicked a phishing link and entered my password?",
    "Can an app see my contacts if I deny the contacts permission?",
    "What does the DPDP Act say about children's data?",
    "How do I ask a company to delete my personal data?",
]


async def main() -> int:
    parser = argparse.ArgumentParser(description="Record LLM answers for offline mode.")
    parser.add_argument("--only", nargs="*", help="record only these questions (exact text or 1-based index)")
    parser.add_argument("--force", action="store_true", help="overwrite existing cache entries")
    args = parser.parse_args()

    settings = get_settings()
    if settings.cache_mode:
        print("Set LLM_MODE=live to record; it is currently 'cache'.")
        return 1
    if not settings.api_key:
        print("No API key configured. Set COMMAND_CODE_API_KEY in .env first.")
        return 1

    questions = DEMO_QUESTIONS
    if args.only:
        selected = []
        for item in args.only:
            if item.isdigit() and 1 <= int(item) <= len(DEMO_QUESTIONS):
                selected.append(DEMO_QUESTIONS[int(item) - 1])
            elif item in DEMO_QUESTIONS:
                selected.append(item)
            else:
                print(f"  ! no such question: {item}")
        questions = selected

    settings.cache_path.mkdir(parents=True, exist_ok=True)
    index_path = settings.cache_path / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else {}

    print(f"\nRecording {len(questions)} answer(s) into {settings.cache_path}\n")
    recorded = 0

    for number, question in enumerate(questions, start=1):
        prepared = prepare(None, question)
        if prepared.early_reply is not None:
            print(f"{number:2d}. skipped (handled without the model: {question[:56]})")
            continue

        key = llm.cache_key(prepared.messages)
        target = settings.cache_path / f"{key}.json"
        if target.exists() and not args.force:
            print(f"{number:2d}. exists   {question[:66]}")
            continue

        try:
            result = await llm.complete(prepared.messages)
        except llm.ProviderError as exc:
            print(f"{number:2d}. FAILED   {question[:56]} — {exc}")
            continue

        target.write_text(
            json.dumps(
                {"question": question, "text": result.text, "model": result.model, "usage": result.usage},
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        index[key] = {"question": question}
        recorded += 1
        print(f"{number:2d}. recorded {question[:66]}  ({len(result.text.split())} words)")

    index_path.write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n{recorded} new answer(s); {len(index)} total in the index.\n")
    return 0


if __name__ == "__main__":
    import asyncio

    raise SystemExit(asyncio.run(main()))
