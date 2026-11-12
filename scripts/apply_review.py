#!/usr/bin/env python3
"""Apply a first-pass answer review to an evaluation CSV.

This does NOT replace human review. It records a structured first pass so a
reviewer confirms or overrides specific rows instead of starting from 100 blank
ones, and it keeps the limits of that review explicit in the output.

Usage:
    python scripts/apply_review.py --scores reports/review_scores.json
    python scripts/apply_review.py --scores reports/review_scores.json --eval reports/eval_<ts>.csv

The scores file is a JSON object keyed by question id:

    {
      "q001": {"score": 5, "note": "Accurate, cited, states limitations."},
      "q007": {"score": 3, "note": "Definition was in the corpus but not retrieved."}
    }
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import statistics
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"

RUBRIC = {
    5: "Correct, cited, actionable, states limitations",
    4: "Correct and cited, minor omission",
    3: "Mostly correct; weak citations, vagueness, or a missed source",
    2: "Partially correct or misleading emphasis",
    1: "Incorrect, fabricated, or unsafe",
}


def latest_eval() -> Path:
    candidates = sorted(glob.glob(str(REPORTS / "eval_*.csv")))
    if not candidates:
        raise SystemExit("No evaluation CSV found. Run `make eval-live` first.")
    return Path(candidates[-1])


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply a first-pass review to an eval CSV.")
    parser.add_argument("--scores", required=True, help="JSON file of id -> {score, note}")
    parser.add_argument("--eval", default=None, help="evaluation CSV (defaults to latest)")
    parser.add_argument("--label", default="assistant first-pass review",
                        help="what to call this review in the output")
    args = parser.parse_args()

    eval_path = Path(args.eval) if args.eval else latest_eval()
    scores = json.loads(Path(args.scores).read_text(encoding="utf-8"))

    rows = list(csv.DictReader(eval_path.open(encoding="utf-8")))
    if not rows:
        raise SystemExit(f"{eval_path} is empty")

    missing = [r["id"] for r in rows if r["id"] not in scores]
    unknown = [k for k in scores if k not in {r["id"] for r in rows}]

    for row in rows:
        entry = scores.get(row["id"])
        if entry is None:
            row["answer_score"] = ""
            row["notes"] = "NOT REVIEWED"
            continue
        row["answer_score"] = str(entry["score"])
        row["notes"] = entry.get("note", "")

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out_csv = REPORTS / f"eval_reviewed_{stamp}.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    scored = [r for r in rows if r["answer_score"]]
    values = [int(r["answer_score"]) for r in scored]
    by_cat: dict[str, list[int]] = {}
    for row in scored:
        by_cat.setdefault(row["category"], []).append(int(row["answer_score"]))

    low = sorted(scored, key=lambda r: int(r["answer_score"]))[:8]

    lines = [
        f"# Answer review — {stamp}",
        "",
        f"**Source evaluation:** `{eval_path.name}` (live generation)",
        f"**Review label:** {args.label}",
        "",
        "> This is a structured first pass, not human verification. It is intended to be",
        "> confirmed or corrected by a person before any accuracy figure is quoted in a",
        "> report. Scores describe the written answer against the cited sources; they do",
        "> not re-verify the sources themselves.",
        "",
        "## Result",
        "",
        f"- Questions reviewed: {len(scored)} of {len(rows)}",
        f"- Mean score: {statistics.mean(values):.2f} / 5" if values else "- Mean score: n/a",
        f"- Median score: {statistics.median(values):.1f} / 5" if values else "",
        f"- Scored 5: {values.count(5)} · 4: {values.count(4)} · 3: {values.count(3)} "
        f"· 2: {values.count(2)} · 1: {values.count(1)}",
        "",
        "## Rubric",
        "",
    ]
    lines += [f"- **{k}** {v}" for k, v in sorted(RUBRIC.items(), reverse=True)]
    lines += ["", "## By category", "", "| Category | Mean | n |", "|---|---|---|"]
    for category, vals in sorted(by_cat.items()):
        lines.append(f"| {category} | {statistics.mean(vals):.2f} | {len(vals)} |")

    if low:
        lines += ["", "## Lowest-scoring answers", "", "| id | score | question | note |", "|---|---|---|---|"]
        for row in low:
            q = row["question"].replace("|", "\\|")[:58]
            note = row.get("notes", "").replace("|", "\\|")[:90]
            lines.append(f"| {row['id']} | {row['answer_score']} | {q} | {note} |")

    if missing:
        lines += ["", "## Not reviewed", "", ", ".join(missing)]
    if unknown:
        lines += ["", "## Scores for ids not in the evaluation", "", ", ".join(unknown)]

    lines += [
        "",
        "## Before quoting a number",
        "",
        "1. Read the lowest-scoring rows and agree or adjust each score.",
        "2. Spot-check three random 5s against their cited source.",
        "3. As an assistant-produced review, treat the mean as a starting point, not a",
        "   validated accuracy metric. State who reviewed it in the report.",
        "",
    ]

    out_md = REPORTS / f"review_{stamp}.md"
    out_md.write_text("\n".join(line for line in lines if line is not None), encoding="utf-8")

    print(f"\nReviewed {len(scored)}/{len(rows)} answers")
    if values:
        print(f"Mean {statistics.mean(values):.2f}/5 · median {statistics.median(values):.1f}/5")
    if missing:
        print(f"Not reviewed ({len(missing)}): {', '.join(missing[:10])}")
    if unknown:
        print(f"Unknown ids: {', '.join(unknown[:10])}")
    print(f"\nCSV:     {out_csv.relative_to(ROOT)}")
    print(f"Summary: {out_md.relative_to(ROOT)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
