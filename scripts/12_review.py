"""The review in review_plan.md: does the main result survive its own definitions, is it one
defender or the whole team, and what does going cost? Everything here was added after the main
results were seen, so it is exploratory. The code for each part is in csas/review.

Usage: .venv/bin/python scripts/12_review.py        every part (after 06 and 11)
       .venv/bin/python scripts/12_review.py A B1   only these parts
Writes outputs/tables/review_*.csv (league summaries only).
"""

import argparse

import pandas as pd

import _path  # noqa: F401

from csas.review import cost, definitions, distance, followups, players, team
from csas.review.common import load_sample

PARTS = {
    "A": ("Definitions and falsification checks", definitions.run),
    "B1": ("Fade with distance", distance.run_curve),
    "B2": ("When the gap opens", distance.run_time),
    "B3": ("Teammates too far away to matter", team.run_teammates),
    "B4": ("Balance and influence", team.run_balance),
    "C": ("What going costs", cost.run),
    "D": ("Follow-ups, written after A to C", followups.run_followups),
    "E": ("Danger in her lane", followups.run_danger),
    "F": ("Who she is, before she could arrive, every combination of choices", players.run),
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the review, or only some parts of it.")
    parser.add_argument("parts", nargs="*", metavar="PART", help=" ".join(PARTS))
    chosen = parser.parse_args().parts or list(PARTS)
    unknown = sorted(set(chosen) - set(PARTS))
    if unknown:
        parser.error(f"no such part: {', '.join(unknown)}. Choose from {', '.join(PARTS)}.")

    pd.set_option("display.width", 250, "display.max_colwidth", 70)
    sample = load_sample()
    for part, (title, run) in PARTS.items():
        if part in chosen:
            print(f"\n{part}. {title}")
            run(sample)


if __name__ == "__main__":
    main()
