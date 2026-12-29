"""How the attack got past: on which side of the receiver, through which lane, and with whom on the
ball? (added in the December 22 review)"""

import numpy as np
import pandas as pd

from .config import FPS
from .outcomes import WINDOW_S

LANE_M = 7.5  # her lane: this far either side of where she stood at release


def routes(passes: pd.DataFrame, lane_m: float = LANE_M) -> pd.DataFrame:
    """Splits every played-through pass by where and by whom, from the same crossing that made it
    count (outcomes.crossings). Each group below adds up to `through`.

    lane, elsewhere         within lane_m of where the nearest defender stood at release, or not
    her_side, other_side    the side of the receiver she was on at release, or the other one
    by_receiver, by_mark, by_other   on the ball there: the receiver, the attacker the defender was
                            nearest to, or anyone else
    """
    through, carrier = passes["through"], passes["cross_by"]
    from_her = (passes["cross_y"] - passes["dy"]).abs()
    side = np.sign(passes["dy"] - passes["aim_y"]) * np.sign(passes["cross_y"] - passes["aim_y"])
    lane = through & (from_her <= lane_m)
    by_receiver = through & (carrier == passes["receiver_id"])
    by_mark = through & (carrier == passes["mark_id"]) & ~by_receiver
    return passes.assign(
        lane=lane,
        elsewhere=through & ~lane,
        her_side=through & (side > 0),
        other_side=through & (side <= 0),
        by_receiver=by_receiver,
        by_mark=by_mark,
        by_other=through & ~by_receiver & ~by_mark,
    )


def mark_gets_ball(passes: pd.DataFrame, possessions: pd.DataFrame) -> pd.Series:
    """Whether the attacker the defender was nearest to gets the ball within WINDOW_S of the touch,
    before it is lost."""
    half = ["match_id", "period"]
    runs = dict(list(possessions.sort_values("frame_start").groupby(half)))
    gets_ball = pd.Series(False, index=passes.index)
    for key, group in passes.groupby(half):
        start, team, player = (
            runs[key][column].to_numpy() for column in ("frame_start", "team_id", "player_id")
        )
        plays = zip(group.index, group["touch"], group["team_id"], group["mark_id"])
        for index, touch, own, mark in plays:
            first = np.searchsorted(start, touch)
            stop = np.searchsorted(start, touch + WINDOW_S * FPS, side="right")
            lost = np.flatnonzero(team[first:stop] != own)
            if len(lost):
                stop = first + lost[0]
            gets_ball[index] = mark in player[first:stop]
    return gets_ball
