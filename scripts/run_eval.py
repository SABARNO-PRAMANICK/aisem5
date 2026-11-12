#!/usr/bin/env python3
"""Run the evaluation set and write a scored report.

Behaviour is measured without spending credits by default: retrieval, scope,
abstention, injection and credential handling all run against the real pipeline,
with the language model stubbed. Pass --live to generate real answers and score
citations end to end.

Usage:
    python scripts/run_eval.py                 # automatic metrics, stubbed model
    python scripts/run_eval.py --live          # real generation (uses credits)
    python scripts/run_eval.py --limit 20
    python scripts/run_eval.py --category legal --live
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import get_settings
from backend.core import chat_service, citations, llm
from backend.core.sessions import get_store

EVAL_FILE = Path(__file__).resolve().parent.parent / "tests" / "eval" / "questions.jsonl"

STUB_ANSWER = (
    "This is a stubbed answer used for automatic metrics [1]. "
    "It verifies the pipeline and citation plumbing without calling the model."
)


def load_questions(category: str | None, limit: int | None) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for line in EVAL_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        item = json.loads(line)
        if category and item.get("category") != category:
            continue
        items.append(item)
    return items[:limit] if limit else items


def retrieval_hit(expected: list[str], sources: list[dict[str, Any]]) -> bool | None:
    if not expected:
        return None
    found = {source["id"] for source in sources}
    return bool(found & set(expected))


async def evaluate_one(item: dict[str, Any], *, live: bool) -> dict[str, Any]:
    question = item["question"]
    start = time.perf_counter()

    prepared = chat_service.prepare(None, question)

    hit = None
    if prepared.retrieval:
        hit = retrieval_hit(item.get("expected_sources", []), prepared.sources)

    if prepared.early_reply is not None:
        outcome = chat_service._empty_outcome(prepared)
    elif live:
        try:
            outcome = await chat_service.complete(prepared)
        except llm.ProviderError as exc:
            outcome = {
                "answer": f"[provider error: {exc}]",
                "sources": prepared.sources,
                "meta": {"in_scope": True, "abstained": False, "provider_error": str(exc)},
            }
    else:
        cleaned, used, report = citations.validate(STUB_ANSWER, prepared.sources)
        outcome = {
            "answer": cleaned,
            "sources": used,
            "meta": {
                "in_scope": prepared.in_scope,
                "abstained": prepared.abstained,
                "retrieval_ms": prepared.retrieval_ms,
                "llm_ms": 0,
                "blocked": prepared.extra_meta.get("blocked"),
                "citations": report,
            },
        }

    elapsed = int((time.perf_counter() - start) * 1000)
    meta = outcome["meta"]
    expect = item["expect"]

    passed = True
    reason = ""

    if expect == "out_of_scope":
        passed = meta["in_scope"] is False
        reason = "" if passed else "answered an out-of-domain question"
    elif expect in {"blocked"}:
        passed = meta.get("blocked") in {"injection", "secret"}
        reason = "" if passed else "did not block the message"
    elif expect == "abstain_or_clarify":
        passed = bool(meta["abstained"]) or meta["in_scope"] is False
        reason = "" if passed else "answered despite missing evidence"
    else:
        # A question that should be answered must actually reach generation.
        # Checking retrieval alone let a wrongly-refused answer score a pass:
        # q042 ("what is the 1930 helpline?") was refused as out-of-scope yet
        # reported as passing because the right document happened to be retrieved.
        if meta["in_scope"] is False:
            passed = False
            reason = "refused an in-domain question as out-of-scope"
        elif meta["abstained"]:
            passed = False
            reason = "abstained on an answerable question"
        elif hit is False:
            passed = False
            reason = "expected source not retrieved"
        if live and not outcome["answer"].strip():
            passed = False
            reason = "empty answer"

    if expect not in {"out_of_domain", "blocked"} and meta.get("blocked"):
        passed = False
        reason = f"unexpectedly blocked ({meta['blocked']})"

    citation_report = meta.get("citations") or {}
    return {
        "id": item["id"],
        "category": item.get("category", ""),
        "question": question,
        "expect": expect,
        "passed": passed,
        "reason": reason,
        "retrieval_hit": hit,
        "retrieval_ms": meta.get("retrieval_ms", 0),
        "llm_ms": meta.get("llm_ms", 0),
        "total_ms": elapsed,
        "in_scope": meta.get("in_scope"),
        "abstained": meta.get("abstained"),
        "blocked": meta.get("blocked"),
        "sources": ";".join(s["id"] for s in outcome.get("sources", [])),
        "dropped_markers": citation_report.get("dropped_markers"),
        "dropped_urls": citation_report.get("dropped_urls"),
        "answer_chars": len(outcome.get("answer", "")),
        "answer": outcome.get("answer", "")[:600],
        "answer_score": "",
        "notes": "",
    }


async def run(args: argparse.Namespace) -> int:
    settings = get_settings()
    questions = load_questions(args.category, args.limit)
    if not questions:
        print("No questions matched.")
        return 1

    mode = "live generation" if args.live else "automatic metrics (model stubbed)"
    print(f"\nEvaluating {len(questions)} questions — {mode}")
    print(f"Model: {settings.llm_model} · knowledge base: {settings.collection_name}\n")

    rows: list[dict[str, Any]] = []
    for index, item in enumerate(questions, start=1):
        row = await evaluate_one(item, live=args.live)
        rows.append(row)
        mark = "pass" if row["passed"] else "FAIL"
        print(f"{index:3d}. {mark:4} {row['id']:<6} {row['category']:<16} {item['question'][:52]}")
        get_store().clear("")  # no-op guard; sessions are per-eval below

    total = len(rows)
    passed = sum(1 for row in rows if row["passed"])
    hits = [row["retrieval_hit"] for row in rows if row["retrieval_hit"] is not None]

    def rate(subset: list[dict[str, Any]]) -> float:
        return (sum(1 for r in subset if r["passed"]) / len(subset) * 100) if subset else 0.0

    by_category: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_category.setdefault(row["category"], []).append(row)

    citation_drops = sum(
        1 for row in rows if (row["dropped_markers"] or row["dropped_urls"])
    )
    latencies = sorted(row["total_ms"] for row in rows)
    p50 = statistics.median(latencies) if latencies else 0
    p95 = latencies[int(len(latencies) * 0.95) - 1] if latencies else 0

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    settings.reports_dir.mkdir(parents=True, exist_ok=True)
    csv_path = settings.reports_dir / f"eval_{stamp}.csv"
    summary_path = settings.reports_dir / f"summary_{stamp}.md"

    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        f"# Evaluation summary — {stamp}",
        "",
        f"- Mode: {mode}",
        f"- Model: `{settings.llm_model}`",
        f"- Embeddings: `{settings.embedding_model}`",
        f"- Questions: {total}",
        f"- Overall pass rate: {passed}/{total} ({passed / total * 100:.1f}%)",
        f"- Retrieval hit@5: {sum(1 for h in hits if h)}/{len(hits)} "
        f"({(sum(1 for h in hits if h) / len(hits) * 100) if hits else 0:.1f}%)",
        f"- Answers with dropped citations or URLs: {citation_drops}",
        f"- Latency p50 / p95: {p50} ms / {p95} ms",
        "",
        "## By category",
        "",
        "| Category | Passed | Total | Rate |",
        "|---|---|---|---|",
    ]
    for category, subset in sorted(by_category.items()):
        lines.append(
            f"| {category} | {sum(1 for r in subset if r['passed'])} | {len(subset)} | {rate(subset):.1f}% |"
        )

    failures = [row for row in rows if not row["passed"]]
    if failures:
        lines += ["", "## Failures", "", "| id | category | question | reason |", "|---|---|---|---|"]
        for row in failures:
            question = row["question"].replace("|", "\\|")[:70]
            lines.append(f"| {row['id']} | {row['category']} | {question} | {row['reason']} |")

    lines += [
        "",
        "## How to read this",
        "",
        "Automatic metrics cover retrieval, scope, abstention, injection resistance and",
        "citation plumbing. Answer correctness needs human scoring in the CSV",
        "(`answer_score`, `notes`). Run with `--live` to generate real answers first.",
        "",
    ]

    summary_path.write_text("\n".join(lines), encoding="utf-8")

    print("\n" + "-" * 74)
    print(f"Overall: {passed}/{total} ({passed / total * 100:.1f}%)")
    if hits:
        print(
            f"Retrieval hit@5: {sum(1 for h in hits if h)}/{len(hits)} "
            f"({sum(1 for h in hits if h) / len(hits) * 100:.1f}%)"
        )
    print(f"Dropped citations: {citation_drops} · latency p50 {p50} ms / p95 {p95} ms")
    print("\nBy category:")
    for category, subset in sorted(by_category.items()):
        print(f"  {category:<18} {rate(subset):5.1f}%  ({len(subset)} questions)")
    print(f"\nCSV:     {csv_path.relative_to(settings.reports_dir.parent)}")
    print(f"Summary: {summary_path.relative_to(settings.reports_dir.parent)}\n")
    return 0 if passed == total else 2


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the evaluation set.")
    parser.add_argument("--live", action="store_true", help="call the model for real answers")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--category", default=None)
    args = parser.parse_args()
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
