"""Part F. Who the defender is, what happens before she could arrive, and every combination of my
own choices (the third addendum in review_plan.md)."""

from itertools import product

import numpy as np
import pandas as pd

from ..decisions import CLOSE, LEAGUES, decisions, in_reach, seconds_to_arrive, test_matches
from ..effects import (
    clustered_se,
    interval,
    planned_controls,
    regression,
    with_fixed_effects,
)
from ..tracking import match_players
from .common import (
    Sample,
    by_league,
    danger_controls,
    movement_controls,
    of_league,
    save,
    show,
)

CROSSING = {5: "cross5_s", 10: "cross_s", 15: "cross15_s"}  # meters past the aim -> column


def run(sample: Sample) -> None:
    _players(test_matches(sample.reach), test_matches(sample.far))
    _choices(test_matches(sample.passes))


def _positions(passes: pd.DataFrame) -> pd.Series:
    """The defender's position group, from the match sheet."""
    groups = []
    for match_id, defenders in passes.groupby("match_id")["defender_id"]:
        roles = {p["id"]: p.get("player_role") or {} for p in match_players(match_id)}
        position = {
            player: role.get("position_group") or role.get("acronym")
            for player, role in roles.items()
        }
        groups.append(defenders.map(position).fillna("unknown"))
    return pd.concat(groups)


def _players(reach: pd.DataFrame, far: pd.DataFrame) -> None:
    """Position and player fixed effects, then only the times the attack got through before a far
    defender could have arrived."""
    reach, far = (passes.assign(position=_positions(passes)) for passes in (reach, far))
    by_position = (100 * reach.groupby("position")["go"].mean()).round(0).to_dict()
    print("   share who go, by position:", by_position)

    def position(passes: pd.DataFrame) -> pd.DataFrame:
        return with_fixed_effects(passes, "position")

    def same_players(passes: pd.DataFrame) -> pd.DataFrame:
        return with_fixed_effects(passes, "defender_id", "receiver_id")

    rows = []
    groups = {
        "main result": reach,
        "3 m or less": reach[reach["short"] <= CLOSE],
        "too far away": far,
    }
    for check, passes in groups.items():
        rows += by_league(f"{check}: planned", passes)
        rows += by_league(f"{check}: position", passes, controls=position)
        if passes is not far:  # the far group is too small to compare players with themselves
            rows += by_league(
                f"{check}: same defender, same receiver", passes, controls=same_players
            )
    for speed in (5, 3):
        early = far.assign(early=far["cross_s"] < seconds_to_arrive(far, speed))
        check = f"too far away: through before she could arrive at {speed} m/s"
        for row in by_league(check, early, "early"):
            held = of_league(early[~early["go"]], row["league"])
            rows.append(row | {"hold_rate": 100 * held["early"].mean()})
    table = pd.DataFrame(rows)
    save(table, "players")
    show(table)
    early = table[table["hold_rate"].notna()]
    print(early[["check", "league", "hold_rate"]].round(1).to_string(index=False))


def _choices(passes: pd.DataFrame) -> None:
    """The 3-meter result for every combination of my choices: 1,458 versions for each league."""
    all_controls = {
        "planned": planned_controls,
        "movement": movement_controls,
        "movement and danger": danger_controls,
    }
    outcomes = list(product(CROSSING, (4, 5, 6)))
    rows = []
    for go, hold, run_speed in product((1.5, 2, 2.5), (0.5, 1), (4, 5, 6)):
        chosen = decisions(passes, go=go, hold=hold, run=run_speed)
        for close in (2, 3, 4):
            within = in_reach(chosen, close)
            groups = {league: of_league(within, league) for league in LEAGUES}
            points = {
                league: 100.0 * np.column_stack([group[CROSSING[m]] <= s for m, s in outcomes])
                for league, group in groups.items()
            }
            for (label, controls), (league, group) in product(all_controls.items(), groups.items()):
                estimates, pulls = regression(
                    group["go"], points[league], controls(group), group["match_id"]
                )
                version = {"league": league, "go": go, "hold": hold, "run": run_speed}
                version |= {"close": close, "controls": label}
                for (meters, seconds), estimate, se in zip(
                    outcomes, estimates, clustered_se(pulls)
                ):
                    question = {"meters": meters, "seconds": seconds, "n": len(group)}
                    rows.append(version | question | interval(estimate, se))
    table = pd.DataFrame(rows)
    save(table, "choices")
    summary = table.groupby("league", sort=False).agg(
        versions=("effect", "size"),
        below_zero=("effect", lambda effects: (effects < 0).sum()),
        interval_below=("high", lambda highs: (highs < 0).sum()),
        smallest=("effect", "max"),
        median=("effect", "median"),
        largest=("effect", "min"),
        fewest_passes=("n", "min"),
        most_passes=("n", "max"),
    )
    print(summary.round(1).to_string())
