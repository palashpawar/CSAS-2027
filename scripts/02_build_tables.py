"""Combine the per-match event files into tables in data/processed.

Usage: .venv/bin/python scripts/02_build_tables.py   (after 01)
Prints row counts only.
"""

import json
import sys

import _path  # noqa: F401

from csas import load
from csas.config import RAW


def main() -> None:
    listed = RAW / "match_ids.json"
    if not listed.exists():
        sys.exit("No matches here yet. Run scripts/01_download.py first.")
    match_ids = json.loads(listed.read_text(encoding="utf-8"))
    possessions, engagements, matches = load.build_tables(match_ids)
    print(
        f"matches={matches['match_id'].nunique()} player_possessions={len(possessions)} "
        f"engagements={len(engagements)}"
    )


if __name__ == "__main__":
    main()
