"""The 3-meter test locked in next_test.md, on matches released after the main analysis.

Usage: .venv/bin/python scripts/10_new_matches.py
Needs the new matches first, from 01 with --tracking and then 02. Runs once, on at least 50 matches
that are not in data/processed/passes.parquet.
Writes outputs/tables/next_test.csv.
"""

import sys

import numpy as np
import pandas as pd

import _path  # noqa: F401

from csas import measure
from csas.config import PROCESSED, TABLES
from csas.decisions import CLOSE, decisions, in_reach
from csas.effects import describe, difference, effect, interval, planned_controls
from csas.matches import report_matches
from csas.tracking import tracking_file

NEEDED_MATCHES = 50
RESULT = TABLES / "next_test.csv"


def new_match_ids(possessions: pd.DataFrame) -> list[int]:
    """Matches with events and tracking that no earlier analysis used."""
    match_ids = list(possessions["match_id"].unique())
    measured = pd.read_parquet(measure.PASSES, columns=["match_id"])["match_id"]
    used = set(measured).union(*report_matches(match_ids))
    return [match_id for match_id in match_ids if match_id not in used and tracking_file(match_id)]


def control_sets(passes: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """The planned controls, and the same with ground gained before the pass."""
    planned, gained = planned_controls(passes), passes["gained_before"]
    with_gained = planned.assign(
        gained=gained.astype(float).fillna(0), gained_known=gained.notna().astype(float)
    )
    return {"as planned": planned, "plus ground gained before": with_gained}


def main() -> None:
    if RESULT.exists():
        sys.exit(f"Already run: {RESULT}. The plan allows one run.")
    possessions = pd.read_parquet(PROCESSED / "pp.parquet")
    match_ids = new_match_ids(possessions)
    if len(match_ids) < NEEDED_MATCHES:
        sys.exit(
            f"{len(match_ids)} new matches with events and tracking. "
            f"The plan needs {NEEDED_MATCHES}, "
            "so nothing was analyzed."
        )
    chosen = decisions(measure.measure_passes(possessions, match_ids))
    league = np.where(chosen["competition"].str.contains("NWSL"), "NWSL", "WSL")

    rows, both = [], {}
    for name, passes in [("Both", chosen), *chosen.groupby(league)]:
        if passes["match_id"].nunique() < 10:
            continue
        reach = in_reach(passes)
        bands = {"close": in_reach(reach, CLOSE), "3 to 6 m": reach[reach["short"] > CLOSE]}
        for band, group in bands.items():
            for label, controls in control_sets(group).items():
                estimate, se = effect(group, "through", controls)
                row = {"league": name, "band": band, "controls": label}
                row |= {"matches": group["match_id"].nunique(), "n": len(group)}
                rows.append(row | interval(estimate, se) | {"se": se})
                if name == "Both":
                    both[band, label] = group, controls
    table = pd.DataFrame(rows)
    table.to_csv(RESULT, index=False)
    print(table.round(1).to_string(index=False))

    is_close = (table["league"] == "Both") & (table["band"] == "close")
    helps = (table.loc[is_close, "high"] < 0).all()
    divides = True
    print()
    for label in table["controls"].unique():
        (close, close_controls), (middle, middle_controls) = (
            both["close", label],
            both["3 to 6 m", label],
        )
        gap, se = difference(close, middle, "through", close_controls, middle_controls)
        divides &= interval(gap, se)["high"] < 0
        print(f"close minus 3 to 6 m, {label}: {describe(gap, se)}")
    print("1. Going helps when close:", "CONFIRMED" if helps else "NOT CONFIRMED")
    print("2. 3 meters is the dividing line:", "CONFIRMED" if divides else "NOT CONFIRMED")


if __name__ == "__main__":
    main()
