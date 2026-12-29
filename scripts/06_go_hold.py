"""Go or hold while the pass travels: the whole analysis in analysis_plan.md, league by league.

Usage: .venv/bin/python scripts/06_go_hold.py             (after 01 with --tracking, and 02)
       .venv/bin/python scripts/06_go_hold.py --rebuild   measure every match again
Measures every pass first and saves the result, which is reused until the measuring code changes.
Stops if any of the report's 255 matches is missing, and never uses another one.
Writes data/processed/passes.parquet (single passes, git-ignored) and outputs/tables/go_*.csv.
"""

import argparse
import json
import sys

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

import _path  # noqa: F401

from csas import measure
from csas.config import PROCESSED, RAW, TABLES, WORKERS
from csas.decisions import (
    NWSL_TEST,
    PLANNING,
    REACH,
    WSL_TEST,
    decisions,
    far_group,
    in_reach,
    test_matches,
)
from csas.effects import (
    aipw,
    describe,
    difference,
    effect,
    planned_controls,
    raw_effect,
    with_fixed_effects,
)
from csas.matches import covers_report, require_report_matches

COLUMNS = [
    "match_id", "event_id", "period", "frame_start", "frame_end", "team_id", "def_team_id",
    "player_id", "start_type", "end_type", "pass_outcome", "player_targeted_id", "attacking_side",
    "x_start", "x_end", "y_start", "y_end", "high_pass", "minute_start",
    "player_targeted_xpass_completion", "team_score", "opponent_team_score",
    "team_in_possession_phase_type", "competition",
]  # fmt: skip
SPLITS = {
    PLANNING: [PLANNING],
    NWSL_TEST: [NWSL_TEST],
    WSL_TEST: [WSL_TEST],
    "All held out": [NWSL_TEST, WSL_TEST],
}
OWN_THIRD_X = 17.5  # the attack goes towards +x, so the defending team's third starts here


def measured_passes(rebuild: bool, made_up: bool) -> pd.DataFrame:
    """Every completed pass of the report's matches, measured now or read from the saved table."""
    saved = None if rebuild else measure.load(measure.PASSES, needed=False)
    if saved is not None and (made_up or covers_report(saved["match_id"].unique())):
        return saved
    table = PROCESSED / "pp.parquet"
    if not table.exists():
        sys.exit("There is no table of possessions yet. Run scripts/02_build_tables.py first.")
    possessions = pd.read_parquet(table, columns=COLUMNS)
    match_ids = list(possessions["match_id"].unique())
    if made_up:
        planning = json.loads((RAW / "tracking_sample.json").read_text(encoding="utf-8"))
    else:
        planning, test = require_report_matches(match_ids)
        match_ids = planning + test
    passes = measure.measure_passes(possessions, match_ids)
    if not made_up and not covers_report(passes["match_id"].unique()):
        sys.exit("Some of the report's matches have no measurable passes. Nothing was analyzed.")
    league = np.where(passes["competition"].str.contains("NWSL"), NWSL_TEST, WSL_TEST)
    passes["split"] = np.where(passes["match_id"].isin(planning), PLANNING, league)
    measure.save(passes, measure.PASSES)
    print(f"measured {len(passes)} completed passes in {len(match_ids)} matches")
    return passes


def planned_tests(chosen: pd.DataFrame, far: pd.DataFrame) -> pd.DataFrame:
    """The hypotheses and falsification checks: raw, adjusted and doubly robust, for each split."""
    reach, beyond = in_reach(chosen), chosen[chosen["short"] > REACH]
    questions = {
        "H1 in reach: played through": (reach, "through"),
        "H2 out of reach: played through": (beyond, "through"),
        "H3 own third, in reach: shot against": (
            reach[reach["aim_x"] > OWN_THIRD_X],
            "shot_against",
        ),
        "Falsification 1: ground gained before the pass": (
            reach[reach["gained_before"].notna()],
            "gained_before",
        ),
        "The same, first version": (reach[reach["gained_before_old"].notna()], "gained_before_old"),
        "Falsification 2: too far away, played through": (far, "through"),
        "Reported only, in reach: ball won": (reach, "won"),
    }
    jobs = [
        (split, test, passes[passes["split"].isin(parts)], outcome)
        for split, parts in SPLITS.items()
        for test, (passes, outcome) in questions.items()
    ]
    jobs = [job for job in jobs if job[2]["match_id"].nunique() >= 10]
    robust = Parallel(n_jobs=WORKERS)(
        delayed(aipw)(passes, outcome) for *_, passes, outcome in jobs
    )
    rows = []
    for (split, test, passes, outcome), (dr_effect, dr_se, extreme) in zip(jobs, robust):
        raw, raw_se = raw_effect(passes, outcome)
        adjusted, se = effect(passes, outcome)
        rows.append(
            {
                "split": split,
                "test": test,
                "matches": passes["match_id"].nunique(),
                "n": len(passes),
                "go_share": passes["go"].mean(),
                "hold_rate": 100 * passes.loc[~passes["go"], outcome].mean(),
                "raw": raw,
                "raw_se": raw_se,
                "effect": adjusted,
                "se": se,
                "doubly_robust": dr_effect,
                "dr_se": dr_se,
                "extreme": extreme,
            }
        )
    return pd.DataFrame(rows)


def reach_against_beyond(chosen: pd.DataFrame) -> pd.DataFrame:
    """H2: is the effect in reach larger than the effect out of reach?"""
    reach, beyond = in_reach(chosen), chosen[chosen["short"] > REACH]
    rows = []
    for split, parts in SPLITS.items():
        groups = (group[group["split"].isin(parts)] for group in (reach, beyond))
        gap, se = difference(*groups, "through")
        rows.append({"split": split, "difference": gap, "se": se})
    return pd.DataFrame(rows)


def distance_bands(chosen: pd.DataFrame) -> pd.DataFrame:
    """The effect in bands of meters short, where at least 100 went and 100 held."""
    bands = pd.cut(chosen["short"], [-15, 0, 3, 6, 9, 16])
    rows = []
    for split, parts in SPLITS.items():
        for band, passes in chosen[chosen["split"].isin(parts)].groupby(bands, observed=True):
            went = passes["go"].sum()
            if min(went, len(passes) - went) >= 100:
                estimate, se = effect(passes, "through")
                row = {"split": split, "from": band.left, "to": band.right, "n": len(passes)}
                rows.append(row | {"effect": estimate, "se": se})
    return pd.DataFrame(rows)


def sensitivity(passes: pd.DataFrame) -> pd.DataFrame:
    """The main result on every test match, changing one choice from the plan at a time."""
    planned = in_reach(decisions(passes))
    real_spot = passes.assign(
        gap=passes["spot_gap"],
        rate=passes["spot_rate"],
        aim_x=passes["spot_x"],
        aim_y=passes["spot_y"],
    )
    variants = {
        "As planned": planned,
        "Go at least 3 m/s": in_reach(decisions(passes, go=3)),
        "Every pass: go at 1.5 m/s or more": in_reach(decisions(passes, go=1.5, hold=1.5)),
        "Running speed 4 m/s": in_reach(decisions(passes, run=4)),
        "Running speed 6 m/s": in_reach(decisions(passes, run=6)),
        "In reach means 3 m or less short": in_reach(planned, 3),
        "Already moving, up to 2 m/s": in_reach(decisions(passes, still=2)),
        "Off-camera players included": in_reach(decisions(passes, on_camera=False)),
        "Real receiving point, not the aim": in_reach(decisions(real_spot)),
    }
    rows = [(name, len(group), *effect(group, "through")) for name, group in variants.items()]
    teams = with_fixed_effects(planned, "team_id", "def_team_id")
    others = planned_controls(planned).join(planned["others_rate"])
    for name, controls in (
        ("Team and opponent fixed effects", teams),
        ("Controlling for the next two defenders", others),
    ):
        rows.append((name, len(planned), *effect(planned, "through", controls)))
    for seconds, meters, column in (
        (3, 10, "cross_s"),
        (8, 10, "cross_s"),
        (5, 5, "cross5_s"),
        (5, 15, "cross15_s"),
    ):
        by_then = planned.assign(by=planned[column] <= seconds)
        name = f"Played through: {meters} m within {seconds} s"
        rows.append((name, len(planned), *effect(by_then, "by")))
    return pd.DataFrame(rows, columns=["variant", "n", "effect", "se"])


def with_text(table: pd.DataFrame, estimate: str, se: str) -> list[str]:
    return [describe(*pair) for pair in zip(table[estimate], table[se])]


def show(tests: pd.DataFrame, contrast: pd.DataFrame, variants: pd.DataFrame) -> None:
    pd.set_option("display.width", 250, "display.max_colwidth", 60)
    tests = tests.assign(
        main=with_text(tests, "effect", "se"), check=with_text(tests, "doubly_robust", "dr_se")
    )
    columns = ["test", "matches", "n", "go_share", "hold_rate", "raw", "main", "check", "extreme"]
    for split, table in tests.groupby("split", sort=False):
        print(f"\n{split}\n{table[columns].round(2).to_string(index=False)}")
    print("\nH2, in reach minus out of reach")
    contrast = contrast.assign(difference=with_text(contrast, "difference", "se"))
    print(contrast[["split", "difference"]].to_string(index=False))
    variants = variants.assign(effect=with_text(variants, "effect", "se"))
    print("\nSensitivity, all held-out matches")
    print(variants[["variant", "n", "effect"]].to_string(index=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--rebuild", action="store_true", help="measure every match again")
    parser.add_argument(
        "--made-up",
        action="store_true",
        help="for tests/test_go_hold.py only: use whatever matches are there, not the report's 255",
    )
    arguments = parser.parse_args()
    passes = measured_passes(arguments.rebuild, arguments.made_up)

    chosen = decisions(passes)
    tests = planned_tests(chosen, far_group(passes))
    contrast = reach_against_beyond(chosen)
    variants = sensitivity(test_matches(passes))
    for name, table in {
        "tests": tests,
        "h2": contrast,
        "curve": distance_bands(chosen),
        "sensitivity": variants,
    }.items():
        table.to_csv(TABLES / f"go_{name}.csv", index=False)
    show(tests, contrast, variants)


if __name__ == "__main__":
    main()
