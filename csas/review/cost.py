"""Part C. What does going cost: which way does the attack get past, and is holding ever better?"""

from math import erfc, sqrt

import numpy as np
import pandas as pd

from ..config import PROCESSED
from ..decisions import LEAGUES, test_matches
from ..effects import clustered_se, interval, planned_controls, regression
from ..routes import LANE_M, mark_gets_ball, routes
from .common import Sample, by_league, movement_controls, of_league, save, show

OTHER_LANES_M = (5, 10)
POSSESSION_COLUMNS = ["match_id", "period", "frame_start", "team_id", "player_id"]


def run(sample: Sample) -> None:
    possessions = pd.read_parquet(PROCESSED / "pp.parquet", columns=POSSESSION_COLUMNS)
    reach = sample.reach.assign(mark_ball=mark_gets_ball(sample.reach, possessions))
    _routes(reach)
    _ground(reach)
    _when(reach)


def _routes(reach: pd.DataFrame) -> None:
    """Where the attack got past, for three widths of lane, and who had the ball."""
    rows = []
    for lane_m in (LANE_M, *OTHER_LANES_M):
        planned = lane_m == LANE_M
        passes = reach if planned else routes(reach, lane_m)
        choices = [("planned", planned_controls), ("movement", movement_controls)]
        for place, outcome in (("her lane", "lane"), ("elsewhere", "elsewhere")):
            for label, controls in choices if planned else choices[:1]:
                check = f"through {place}, {lane_m:g} m lane, {label}"
                labels = {"lane_m": lane_m, "controls": label}
                rows += by_league(check, passes, outcome, controls, labels)
    for check, outcome in (
        ("receiver takes it past", "by_receiver"),
        ("the attacker she left takes it past", "by_mark"),
        ("anyone else takes it past", "by_other"),
        ("the attacker she left gets the ball in 5 s", "mark_ball"),
    ):
        rows += by_league(check, reach, outcome)
    held = test_matches(reach[~reach["go"]])
    kinds = ["through", "lane", "elsewhere", "by_receiver", "by_mark", "by_other", "mark_ball"]
    rates = (100 * held[kinds].mean()).round(1).to_dict()
    print("   when she held (both leagues, %):", rates)
    table = pd.DataFrame(rows)
    save(table, "routes")
    show(table)


def _ground(reach: pd.DataFrame) -> None:
    """How far up the pitch the ball is five seconds after the touch."""
    seen = reach[reach["ball_a5"].notna()]
    # effect() multiplies by 100 to get percentage points, so divide to stay in meters
    seen = seen.assign(ground=(seen["ball_a5"] - seen["aim_x"]) / 100)
    planned = by_league("ball position 5 s later, meters towards goal", seen, "ground")
    movement = by_league("the same, movement controls", seen, "ground", movement_controls)
    table = pd.DataFrame(planned + movement)
    save(table, "ground")
    show(table)


def _inside_and_outside(
    passes: pd.DataFrame, inside: pd.Series, controls: pd.DataFrame
) -> tuple[float, float, float, float]:
    """The effect inside a situation, the effect outside it, their difference and its standard
    error."""
    if passes.groupby([inside, "go"]).ngroups < 4:
        # Without goes and holds on both sides the regression would still return a number.
        return (np.nan,) * 4
    applies, went = inside.to_numpy(float), passes["go"].to_numpy(float)
    treatments = np.column_stack([went * applies, went * (1 - applies), applies])
    points = 100 * passes["through"].to_numpy(float)
    estimates, pulls = regression(treatments, points, controls, passes["match_id"])
    gap, se = estimates[0] - estimates[1], clustered_se(pulls[0] - pulls[1])
    return estimates[0], estimates[1], gap, se


def _holm(p_values: pd.Series) -> pd.Series:
    """Holm's correction for asking several questions. One without a p value was never tested, so
    it isn't counted and stays missing."""
    tested = p_values.dropna().sort_values()
    times_left = np.arange(len(tested), 0, -1)
    return (tested * times_left).clip(upper=1).cummax()


def _when(reach: pd.DataFrame) -> None:
    """When is holding defensible? Five situations, from positions and movement at release and
    where the receiver was heading, corrected for asking about each."""
    situations = {
        "covered: a teammate goal-side within 10 m": reach["cover10"] > 0,
        "another attacker within 5 m of her": reach["mark_dist"] <= 5,
        "she starts goal-side": reach["goal_side"],
        "central receiver": reach["aim_y"].abs() <= 17,
        "receiver moving towards goal": reach["receiver_vx"] > 1,
    }
    leagues = {league: of_league(reach, league) for league in LEAGUES}
    controls = {league: planned_controls(passes) for league, passes in leagues.items()}
    rows = []
    for check, applies in situations.items():
        for league, passes in leagues.items():
            inside = applies[passes.index]
            within, without, gap, se = _inside_and_outside(passes, inside, controls[league])
            row = {"check": check, "league": league, "n": len(passes), "share": inside.mean()}
            row |= {"with": within, "without": without} | interval(gap, se)
            rows.append(row | {"p": erfc(abs(gap) / se / sqrt(2))})
    table = pd.DataFrame(rows)
    table["holm_p"] = _holm(table.loc[table["league"] == "Both", "p"])
    save(table, "when")
    show(table)
    columns = ["check", "share", "with", "without", "p", "holm_p"]
    both = table.loc[table["league"] == "Both", columns]
    print(both.round(3).to_string(index=False, na_rep="N/A"))
