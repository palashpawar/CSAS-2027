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


def _when(reach: pd.DataFrame) -> None:
    """When is holding defensible? Five things known at release, corrected for asking five times."""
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
            inside, went = applies[passes.index].to_numpy(float), passes["go"].to_numpy(float)
            treatments = np.column_stack([went * inside, went * (1 - inside), inside])
            points = 100 * passes["through"].to_numpy(float)
            estimates, pulls = regression(treatments, points, controls[league], passes["match_id"])
            gap, se = estimates[0] - estimates[1], clustered_se(pulls[0] - pulls[1])
            row = {"check": check, "league": league, "n": len(passes), "share": inside.mean()}
            row |= {"with": estimates[0], "without": estimates[1]} | interval(gap, se)
            rows.append(row | {"p": erfc(abs(gap) / se / sqrt(2))})
    table = pd.DataFrame(rows)
    both = table[table["league"] == "Both"].sort_values("p")
    times_left = np.arange(len(both), 0, -1)
    holm = np.maximum.accumulate(np.minimum(1, both["p"].to_numpy() * times_left))
    table.loc[both.index, "holm_p"] = holm
    save(table, "when")
    show(table)
    columns = ["check", "share", "with", "without", "p", "holm_p"]
    print(table[table["league"] == "Both"][columns].round(3).to_string(index=False))
