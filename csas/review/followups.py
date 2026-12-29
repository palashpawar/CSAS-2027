"""Parts D and E. Which side of the receiver, late arrivals, and danger in her own lane. Written
after parts A to C, before running them (the addenda in review_plan.md)."""

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from ..config import WORKERS
from ..decisions import CLOSE, LEAGUES, test_matches
from ..effects import aipw, interval, planned_controls
from .common import (
    Sample,
    backed_off,
    by_league,
    clear_choices,
    danger_controls,
    movement_controls,
    of_league,
    save,
    show,
)
from .resampling import MatchProducts, independent_columns, match_draws

CLEAR_SIDE_M = 2  # closer to the receiver's line than this, she isn't on either side


def _on_a_side(reach: pd.DataFrame) -> pd.DataFrame:
    return reach[(reach["dy"] - reach["aim_y"]).abs() >= CLEAR_SIDE_M]


def run_followups(sample: Sample) -> None:
    """Part D."""
    reach, far = sample.reach, sample.far
    on_a_side = _on_a_side(reach)
    _side_rates(on_a_side)
    timed = reach.assign(by3=reach["cross_s"] <= 3)
    close, late = timed[timed["short"] <= CLOSE], timed[timed["short"] > CLOSE]

    rows = []
    for check, passes, outcome in (
        ("D1 through on her side", on_a_side, "her_side"),
        ("D1 through on the other side", on_a_side, "other_side"),
        ("D3 3 to 6 m short, through within 3 s", late, "by3"),
        ("D3 3 m or less, through within 3 s", close, "by3"),
        ("D4 3 m or less, through within 5 s", close, "through"),
        ("D4 3 m or less, through her lane", close, "lane"),
        ("D4 3 to 6 m, through her lane", late, "lane"),
        ("D4 3 to 6 m, through elsewhere", late, "elsewhere"),
        ("D2 far group, her lane", far, "lane"),
        ("D2 far group, elsewhere", far, "elsewhere"),
    ):
        rows += by_league(f"{check}: planned", passes, outcome)
        rows += by_league(f"{check}: movement", passes, outcome, movement_controls)
        if check.startswith(("D3", "D4")):
            rows += by_league(f"{check}: strict", clear_choices(passes), outcome, movement_controls)
    far_set = far[far["go"] | ~backed_off(far)]
    for seconds in (1, 3, 5):
        by_then = far_set.assign(by=far_set["cross_s"] <= seconds)
        rows += by_league(f"D6 far, set only, within {seconds} s: planned", by_then, "by")
    rows += _boosted_trees(
        [
            ("D2 her lane", reach, "lane"),
            ("D2 elsewhere", reach, "elsewhere"),
            ("D1 her side", on_a_side, "her_side"),
            ("D1 other side", on_a_side, "other_side"),
            ("D3 3 to 6 m short, within 3 s", late, "by3"),
            ("D4 3 m or less, within 5 s", close, "through"),
        ]
    )
    table = pd.DataFrame(rows)
    save(table, "followups")
    show(table)
    _relative_change(test_matches(reach))


def _side_rates(on_a_side: pd.DataFrame) -> None:
    """How often the attack got through on each side when she held, for figure 4."""
    held = test_matches(on_a_side[~on_a_side["go"]])
    rates = {side: 100 * held[f"{side}_side"].mean() for side in ("her", "other")}
    save(pd.DataFrame({"side": rates.keys(), "held": rates.values()}), "side_rates")


def _boosted_trees(questions: list[tuple[str, pd.DataFrame, str]]) -> list[dict]:
    """The doubly robust estimate for each question and league."""
    jobs = [
        (check, league, of_league(passes, league), outcome)
        for check, passes, outcome in questions
        for league in LEAGUES
    ]
    results = Parallel(n_jobs=WORKERS)(
        delayed(aipw)(passes, outcome) for *_, passes, outcome in jobs
    )
    rows = []
    for (check, league, passes, _), (estimate, se, _) in zip(jobs, results):
        row = {"check": f"{check}: boosted trees", "league": league, "n": len(passes)}
        row["go_share"] = passes["go"].mean()
        rows.append(row | {"effect": estimate, "se": se} | interval(estimate, se))
    return rows


def _relative_change(reach: pd.DataFrame, n_boot: int = 1000) -> None:
    """The drop through her lane against the drop elsewhere, each relative to how often it happened
    when she held. Whole matches are resampled."""
    held = ~reach["go"].to_numpy()
    points = 100 * reach[["lane", "elsewhere"]].to_numpy(float)
    match_ids = np.sort(reach["match_id"].unique())
    design = np.column_stack([reach["go"], independent_columns(planned_controls(reach))])
    products = MatchProducts(design, points, reach["match_id"], match_ids)
    totals = pd.DataFrame(points[held]).groupby(reach["match_id"].to_numpy()[held])
    totals = totals.agg(["sum", "size"]).reindex(match_ids, fill_value=0)

    draws = match_draws(len(match_ids), n_boot, np.random.default_rng(0))
    changes = products.solve(draws)[0][:, 0]
    held_points = draws @ totals.xs("sum", axis=1, level=1).to_numpy()
    held_passes = draws @ totals.xs("size", axis=1, level=1).to_numpy()
    relative = 100 * changes / (held_points / held_passes)
    relative = np.column_stack([relative, relative[:, 0] - relative[:, 1]])
    low, high = np.quantile(relative[1:], [0.025, 0.975], axis=0)
    checks = ["relative change, her lane, %", "relative change, elsewhere, %", "difference"]
    table = pd.DataFrame({"check": checks, "effect": relative[0], "low": low, "high": high})
    save(table, "relative")
    print(table.round(1).to_string(index=False))


def run_danger(sample: Sample) -> None:
    """Part E: does she hold because danger is coming down her lane?"""
    reach, far = sample.reach, sample.far
    on_a_side = _on_a_side(reach)
    tested = test_matches(reach)
    attacker_ahead = tested["lane_att"] > 0
    go_rates = (100 * tested.groupby(attacker_ahead)["go"].mean()).round(0).to_dict()
    held = tested[~tested["go"]]
    through_lane = (100 * held.groupby(attacker_ahead)["lane"].mean()).round(0).to_dict()
    held_side = test_matches(on_a_side[~on_a_side["go"]])[["her_side", "other_side"]]
    print(f"   goes when an attacker is ahead in her lane, and when not: {go_rates}")
    print(f"   through her lane when she held: {through_lane}")
    print("   by side when she held:", (100 * held_side.mean()).round(1).to_dict())

    known = reach[reach["gained_before"].notna()]
    rows = []
    for check, passes, outcome in (
        ("main result", reach, "through"),
        ("her side", on_a_side, "her_side"),
        ("other side", on_a_side, "other_side"),
        ("her lane", reach, "lane"),
        ("elsewhere", reach, "elsewhere"),
        ("3 m or less", reach[reach["short"] <= CLOSE], "through"),
        ("ground gained before", known, "gained_before"),
        ("too far away", far, "through"),
        ("too far away, her lane", far, "lane"),
    ):
        rows += by_league(f"{check}: planned", passes, outcome)
        rows += by_league(f"{check}: movement", passes, outcome, movement_controls)
        rows += by_league(
            f"{check}: movement and danger in her lane", passes, outcome, danger_controls
        )
    table = pd.DataFrame(rows)
    save(table, "danger")
    show(table)
