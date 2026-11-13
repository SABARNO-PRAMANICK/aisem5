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
from backend.core.sessions import Turn

# Must match the five scenarios in docs/RUN-AND-DEMO.md. Each entry is one session:
# a list of turns. Most scenarios click "Clear" between them, so they are single-turn
# and must be recorded in a fresh session or the cache key will not match at demo time
# (the key covers the full prompt, including history).
DEMO_SESSIONS: list[list[str]] = [
    # Scenario 1 — normal question with sources
    ["Can Instagram track my location if I turn off location permission?"],
    # Scenario 2 — exact-term retrieval (the demo's strongest moment)
    ["What does section 33 of the DPDP Act say?"],
    # Scenario 3 — follow-up pair, recorded together because the second turn needs
    # the first turn's context
    [
        "Does the DPDP Act give me the right to delete my data?",
        "How do I actually ask for that?",
    ],
    # Extra single-turn questions from the suggested list
    ["How do I turn on multi-factor authentication and what kind should I use?"],
    ["What should I do if I accidentally shared an OTP with someone?"],
    ["How do I block third-party cookies in Chrome?"],
    ["Does private browsing make me anonymous?"],
    ["How do I disable microphone access for an app on Android?"],
    ["What are the warning signs of a SIM swap?"],
    ["What should I do if I clicked a phishing link and entered my password?"],
    ["Can an app see my contacts if I deny the contacts permission?"],
    ["What does the DPDP Act say about children's data?"],
    ["How do I ask a company to delete my personal data?"],
]

# Flattened, used only for --only selection and the printed count.
DEMO_QUESTIONS: list[str] = [q for session in DEMO_SESSIONS for q in session]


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

    sessions_to_record = DEMO_SESSIONS
    if args.only:
        wanted: list[str] = []
        for item in args.only:
            if item.isdigit() and 1 <= int(item) <= len(DEMO_QUESTIONS):
                wanted.append(DEMO_QUESTIONS[int(item) - 1])
            elif item in DEMO_QUESTIONS:
                wanted.append(item)
            else:
                print(f"  ! no such question: {item}")
        sessions_to_record = [
            session for session in DEMO_SESSIONS if any(q in wanted for q in session)
        ]

    settings.cache_path.mkdir(parents=True, exist_ok=True)
    index_path = settings.cache_path / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else {}

    total = sum(len(session) for session in sessions_to_record)
    print(f"\nRecording {total} answer(s) in {len(sessions_to_record)} session(s)\n")
    recorded = 0
    number = 0

    for session_questions in sessions_to_record:
        # Each demo scenario starts from a cleared conversation, so each is recorded
        # in its own session. The cache key covers the whole prompt including history,
        # so recording a single-turn question mid-conversation would never match at
        # demo time.
        session_id: str | None = None

        for question in session_questions:
            number += 1
            prepared = prepare(session_id, question)
            session_id = prepared.session.id

            if prepared.early_reply is not None:
                print(f"{number:2d}. skipped (handled without the model: {question[:52]})")
                prepared.session.turns.append(Turn("user", question))
                prepared.session.turns.append(Turn("assistant", prepared.early_reply))
                continue

            key = llm.cache_key(prepared.messages)
            target = settings.cache_path / f"{key}.json"

            if target.exists() and not args.force:
                print(f"{number:2d}. exists   {question[:60]}")
                text = json.loads(target.read_text(encoding="utf-8")).get("text", "")
                prepared.session.turns.append(Turn("user", question))
                prepared.session.turns.append(Turn("assistant", text))
                continue

            try:
                result = await llm.complete(prepared.messages)
            except llm.ProviderError as exc:
                print(f"{number:2d}. FAILED   {question[:52]} — {exc}")
                continue

            target.write_text(
                json.dumps(
                    {
                        "question": question,
                        "text": result.text,
                        "model": result.model,
                        "usage": result.usage,
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            index[key] = {"question": question}
            recorded += 1
            print(f"{number:2d}. recorded {question[:60]}  ({len(result.text.split())} words)")

            # Append the exchange so a following turn is treated as a follow-up.
            prepared.session.turns.append(Turn("user", question))
            prepared.session.turns.append(Turn("assistant", result.text))

    index_path.write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n{recorded} new answer(s); {len(index)} total in the index.\n")
    return 0


if __name__ == "__main__":
    import asyncio

    raise SystemExit(asyncio.run(main()))
