"""Which matches the report uses, and a check that all of them are here before anything is
analyzed."""

import hashlib
import json
import sys
from collections import Counter
from collections.abc import Collection

import numpy as np

from .config import RAW, ROOT
from .tracking import tracking_file

# Hashed match ids: 50 under "planning" and 205 under "test".
REPORT = json.loads((ROOT / "matches_used.json").read_text(encoding="utf-8"))


def hashed(match_id: int) -> str:
    """The form in which matches_used.json lists a match."""
    return hashlib.sha256(str(match_id).encode()).hexdigest()[:12]


def report_matches(match_ids: list[int]) -> tuple[list[int], list[int]]:
    """The report's matches among these ids: (used for planning, used for the test)."""
    planning, test = (set(REPORT[part]) for part in ("planning", "test"))
    return (
        [match_id for match_id in match_ids if hashed(match_id) in planning],
        [match_id for match_id in match_ids if hashed(match_id) in test],
    )


def covers_report(match_ids: Collection[int]) -> bool:
    """Whether these are exactly the report's matches: all of them, and no other."""
    return {hashed(match_id) for match_id in match_ids} == {*REPORT["planning"], *REPORT["test"]}


def require_report_matches(match_ids: list[int]) -> tuple[list[int], list[int]]:
    """Like report_matches, but stops unless every match is there with its tracking and team
    sheet."""
    planning, test = report_matches(match_ids)
    found, needed = planning + test, len(REPORT["planning"]) + len(REPORT["test"])
    missing = {
        "event data": needed - len(found),
        "tracking": sum(tracking_file(match_id) is None for match_id in found),
        "match.json": sum(not (RAW / str(match_id) / "match.json").exists() for match_id in found),
    }
    if any(missing.values()):
        listed = ", ".join(f"{count} without {what}" for what, count in missing.items() if count)
        sys.exit(
            f"The report needs all {needed} of its matches: {listed}. Nothing was analyzed.\n"
            "Run scripts/01_download.py with --tracking --report, then scripts/02_build_tables.py."
        )
    return planning, test


def balanced_sample(match_ids: list[int], size: int, seed: int = 0, parts: int = 5) -> list[int]:
    """Pick matches so that every team appears about equally often and the season is covered evenly.

    Uses only the teams and kickoff times in match.json. Repeatedly takes the match whose teams and
    part of the season are least covered so far, with ties broken in a seeded random order.
    """
    candidates = []
    for match_id in match_ids:
        folder = RAW / str(match_id)
        if (folder / "dynamic_events.csv").exists() and (folder / "match.json").exists():
            sheet = json.loads((folder / "match.json").read_text(encoding="utf-8"))
            home, away = ((sheet.get(side) or {}).get("id") for side in ("home_team", "away_team"))
            candidates.append((match_id, home, away, sheet.get("date_time") or ""))
    if size >= len(candidates):
        return [candidate[0] for candidate in candidates]

    shuffled = np.random.default_rng(seed).permutation(len(candidates))
    candidates = [candidates[position] for position in shuffled]
    by_date = sorted(range(len(candidates)), key=lambda index: candidates[index][3])
    season_part = {index: rank * parts // len(candidates) for rank, index in enumerate(by_date)}
    team_count = len({team for candidate in candidates for team in candidate[1:3]})
    per_team, per_part = 2 * size / team_count, size / parts

    team_picks, part_picks, picked = Counter(), Counter(), []
    remaining = list(range(len(candidates)))
    for _ in range(size):
        best = min(  # min keeps the first, so ties follow the random order
            remaining,
            key=lambda index: (
                sum(team_picks[team] for team in candidates[index][1:3]) / per_team
                + part_picks[season_part[index]] / per_part
            ),
        )
        remaining.remove(best)
        match_id, home, away, _ = candidates[best]
        team_picks[home] += 1
        team_picks[away] += 1
        part_picks[season_part[best]] += 1
        picked.append(match_id)
    return picked
