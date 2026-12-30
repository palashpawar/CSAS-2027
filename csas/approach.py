"""The decision studied in the report: a pass is on its way to an opponent. Does the nearest
defender close them down while the ball travels, or hold?

One row per completed open-play pass. The clock has two ticks, both from the event data: `release`
(the passer's possession ends) and `touch` (the receiver's begins). Context is measured at release
or in the half-second before it, except the flight time, which is only known at the touch. The aim
uses it too, and so does every distance to the aim. The decision is what the defender does between
the two ticks. Outcomes (csas/outcomes.py) count only from the touch. Coordinates are flipped so the
attack goes towards +x."""

from typing import Any

import numpy as np
import pandas as pd

from .config import FPS
from .tracking import (
    attack_sign,
    distance,
    goalkeepers,
    outfield_defenders,
    player_teams,
    positions,
)

BEFORE_S = 0.5  # speeds at release are measured over this long
BEFORE_FRAMES = int(BEFORE_S * FPS)
CLOSE_TEAMMATE_M = 10


def completed_passes(possessions: pd.DataFrame) -> pd.DataFrame:
    """Open-play passes that the intended receiver controls next, 0.5 to 3 s after release."""
    half = ["match_id", "period"]
    plays = possessions.sort_values([*half, "frame_start"])
    following = plays.groupby(half)[["frame_start", "player_id"]].shift(-1)
    plays = plays.assign(
        release=plays["frame_end"],
        touch=following["frame_start"],
        receiver_id=following["player_id"],
    )
    plays["flight"] = (plays["touch"] - plays["release"]) / FPS
    won_ball = plays["team_id"].ne(plays.groupby(half)["team_id"].shift())
    spell = won_ball.cumsum()  # an unbroken run of possessions by one team
    spell_start = plays.groupby(spell)["frame_start"].transform("first")
    plays["since_regain"] = (plays["release"] - spell_start) / FPS
    plays["lead"] = plays["team_score"] - plays["opponent_team_score"]
    plays = _add_first_gained_before(plays, spell)
    keep = (
        plays["end_type"].eq("pass")
        & plays["pass_outcome"].eq("successful")
        & (plays["receiver_id"] == plays["player_targeted_id"])
        & plays["flight"].between(0.5, 3)
        & plays["team_in_possession_phase_type"].ne("set_play")
    )
    return plays[keep].astype({"touch": int, "release": int})


def _add_first_gained_before(plays: pd.DataFrame, spell: pd.Series) -> pd.DataFrame:
    """The first version of ground gained before the pass, kept for comparison (corrections.md, 2).

    x0 is where the possession running 5 s before release had started, which can be well before
    that. outcomes.gained_before replaces it.
    """
    same = ["match_id", "period", "spell"]
    earlier = plays.assign(moment=plays["release"] - 5 * FPS, spell=spell)
    started = plays.assign(moment=plays["frame_start"], spell=spell, x0=plays["x_start"])
    matched = pd.merge_asof(
        earlier.sort_values("moment"),
        started[["moment", *same, "x0"]].sort_values("moment"),
        on="moment",
        by=same,
    )
    key = ["match_id", "event_id"]
    plays = plays.merge(matched[[*key, "x0"]], on=key, how="left")
    gained = plays["x_end"] - plays["x0"] >= 10
    return plays.assign(gained_before_old=np.where(plays["x0"].isna(), np.nan, gained))


def approaches(passes: pd.DataFrame, match_id: int, frames: dict[int, dict]) -> pd.DataFrame:
    """Context and decision of the defender nearest to the receiver at release, for one match.

    Passes are skipped when a frame, the passer, the receiver or enough defenders aren't tracked.

    aim          where the receiver is heading: their position at release carried on at their speed
                 for the real flight time. It ignores how they move after release, so unlike the
                 actual receiving point it doesn't follow their response to the defender. aim_x,
                 aim_y are its coordinates
    gap          meters from the defender to the aim; gap2: from the second-nearest to the receiver
    pass_len     meters from the passer to the aim
    rate         the decision: meters per second made up towards the aim while the ball travels
    spot_*       the same measured to the actual receiving point, for a sensitivity check only
    momentum     m/s the defender was already moving towards the receiver before release
    team_push    the same, averaged over the other outfield defenders: is the team already pressing?
    others_rate  m/s the next two defenders make up during the flight (co-movement, not context)
    block_x      average position of the outfield defenders; cover: how many others are goal-side
    goal_side    the defender starts between the receiver and their own goal line
    mark_dist    meters from the defender to the nearest other attacker: who is left if they go
    mates10      attackers within 10 m of the receiver; receiver_vx: the receiver's speed to goal
    on_camera    defender and receiver were both seen on the broadcast at release and at the touch,
                 not filled in by the tracker
    """
    teams, keepers = player_teams(match_id), goalkeepers(match_id)
    rows = []
    for play in passes.itertuples(index=False):
        moments = (play.release - BEFORE_FRAMES, play.release, play.touch)
        records = [frames.get(frame) for frame in moments]
        if any(record is None for record in records):
            continue
        tracked = [record["players"] for record in records]
        if any(play.receiver_id not in moment for moment in tracked):
            continue
        if play.player_id not in tracked[1]:
            continue
        defenders = outfield_defenders(tracked, play.def_team_id, teams, keepers)
        if len(defenders) < 3:
            continue
        row = {"match_id": match_id, "event_id": play.event_id}
        row |= _approach(play, tracked, defenders, teams)
        pair = {row["defender_id"], play.receiver_id}
        row["on_camera"] = all(pair <= record["on_camera"] for record in records[1:])
        rows.append(row)
    if not rows:
        raise ValueError(
            f"match {match_id}: none of its passes could be found in the tracking file"
        )
    return pd.DataFrame(rows)


def _approach(play: Any, tracked: list[dict], defenders: list[int], teams: dict[int, int]) -> dict:
    """The measurements of one pass that approaches() lists."""
    sign = attack_sign(play.attacking_side)
    before, release, touch = (positions(moment, defenders, sign) for moment in tracked)
    receiver_before, receiver, spot = (np.array(m[play.receiver_id]) * sign for m in tracked)
    nearest, second, third = np.argsort(distance(release, receiver))[:3]
    others = np.delete(np.arange(len(defenders)), nearest)

    velocity = (receiver - receiver_before) / BEFORE_S
    aim = receiver + velocity * play.flight
    to_receiver = np.maximum(distance(receiver, release), 1e-6)[:, None]
    direction = (receiver - release) / to_receiver
    push = ((release - before) * direction).sum(axis=1) / BEFORE_S
    gap, spot_gap = distance(release, aim), distance(release, spot)
    rate = (gap - distance(touch, aim)) / play.flight
    spot_rate = (spot_gap - distance(touch, spot)) / play.flight

    attackers = [
        player
        for player in tracked[1]
        if teams.get(player) == play.team_id and player != play.receiver_id
    ]
    mates = positions(tracked[1], attackers, sign)
    passer = np.array(tracked[1][play.player_id]) * sign
    return {
        "defender_id": defenders[nearest],
        "gap": gap[nearest],
        "spot_gap": spot_gap[nearest],
        "spot_rate": spot_rate[nearest],
        "rate": rate[nearest],
        "others_rate": rate[[second, third]].mean(),
        "gap2": distance(release[second], receiver),
        "momentum": push[nearest],
        "team_push": push[others].mean(),
        "block_x": release[:, 0].mean(),
        "cover": int((release[others, 0] > receiver[0]).sum()),
        "goal_side": bool(release[nearest, 0] > receiver[0]),
        "mark_dist": distance(mates, release[nearest]).min() if attackers else np.nan,
        "mates10": int((distance(mates, receiver) <= CLOSE_TEAMMATE_M).sum()) if attackers else 0,
        "receiver_vx": velocity[0],
        "aim_x": aim[0],
        "aim_y": aim[1],
        "spot_x": spot[0],
        "spot_y": spot[1],
        "recv_x": receiver[0],
        "recv_y": receiver[1],
        "pass_len": distance(passer, aim),
    }
