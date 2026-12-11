"""Measure triage accuracy on the hand-labeled test set.

Usage (from the repo root):
    python -m scripts.evaluate                 # uses ANTHROPIC_API_KEY from .env if set, else rules
    python -m scripts.evaluate --rules         # force the keyword baseline

Writes docs/EVAL.md with per-field accuracy and every mismatch, so the
number in the README is reproducible.

WHY measure per field: "accuracy" for 4 labels is ambiguous. We report
each field separately, plus "all 4 correct" (the strictest measure).
Priority and sentiment are partly subjective, so we expect them to be lower
than category and team.
"""
import argparse
import csv
import time
from datetime import date
from pathlib import Path

from app.config import get_settings
from app.services.triage import make_claude_caller, triage

ROOT = Path(__file__).resolve().parents[1]
TEST_FILE = ROOT / "data" / "labeled_test.csv"
OUT_FILE = ROOT / "docs" / "EVAL.md"
FIELDS = ["category", "priority", "sentiment", "team"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rules", action="store_true", help="evaluate the keyword fallback only")
    args = parser.parse_args()

    settings = get_settings()
    llm = None if args.rules else make_claude_caller(settings)
    mode = f"Claude ({settings.anthropic_model})" if llm else "keyword rules fallback (no API key)"

    rows = list(csv.DictReader(TEST_FILE.open(encoding="utf-8")))
    correct = dict.fromkeys(FIELDS, 0)
    all_correct = 0
    priority_within_one = 0
    mismatches, retries, fallbacks = [], 0, 0
    start = time.time()

    for row in rows:
        out = triage(row["subject"] or None, row["body"], llm)
        pred = out.result.model_dump()
        retries += max(out.attempts - 1, 0)
        fallbacks += llm is not None and out.source == "rules"
        wrong = [f for f in FIELDS if pred[f] != row[f]]
        for f in FIELDS:
            correct[f] += f not in wrong
        all_correct += not wrong
        priority_within_one += abs(int(pred["priority"][1]) - int(row["priority"][1])) <= 1
        if wrong:
            mismatches.append((row["id"], row["body"][:70], {f: (row[f], pred[f]) for f in wrong}))
        print(f"{row['id']}: {'OK' if not wrong else 'WRONG ' + ', '.join(wrong)}")

    n = len(rows)
    pct = lambda k: f"{100 * k / n:.0f}%"  # noqa: E731
    lines = [
        "# Accuracy evaluation",
        "",
        f"- Date: {date.today()}  ·  Model: **{mode}**  ·  Test set: `data/labeled_test.csv` ({n} hand-labeled tickets,"
        " not used in the prompt or samples)",
        f"- Time: {time.time() - start:.1f}s  ·  Retries triggered: {retries}  ·  Fell back to rules: {fallbacks}",
        *([
            "",
            "> ⚠️ This is the keyword fallback, and its keyword list was written while looking at this test set,"
            " so this number is optimistic (overfit). Use it only as a sanity check;"
            " the Claude run is the real result.",
        ] if llm is None else []),
        "",
        "| Field | Accuracy |",
        "|---|---|",
        *[f"| {f.capitalize()} | {pct(correct[f])} ({correct[f]}/{n}) |" for f in FIELDS],
        f"| Priority within ±1 level | {pct(priority_within_one)} |",
        f"| **All 4 fields correct** | **{pct(all_correct)}** ({all_correct}/{n}) |",
        "",
        "## Mismatches (expected → predicted)",
        "",
        "| ID | Ticket | Differences |",
        "|---|---|---|",
        *[f"| {i} | {t.replace('|', '/')}… | " + "; ".join(f"{f}: {e} → {p}" for f, (e, p) in d.items()) + " |"
          for i, t, d in mismatches],
    ]
    OUT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n" + "\n".join(line for line in lines if line.startswith("|")))
    print(f"\nWrote {OUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
