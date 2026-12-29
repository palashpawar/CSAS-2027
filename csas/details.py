"""Extra measurements for the December 22 review (review_plan.md): where the defender stood, how she
was moving, who she left, how the rest of the defense moved, and where the ball was before and
after."""

from typing import Any

import numpy as np
import pandas as pd

from .approach import BEFORE_FRAMES, BEFORE_S
from .config import FPS
from .routes import LANE_M
from .tracking import (
    attack_sign,
    distance,
    goalkeepers,
    outfield_defenders,
    player_teams,
    positions,
    read_frames,
    tracking_file,
)

BALL_BEFORE_S, BALL_AFTER_S = range(-5, 0), range(1, 11)  # when the ball is noted, whole seconds
AWAY_M = 20.0  # teammates this far from the aim can't be part of the same press
COVER_M = 10


def match_details(passes: pd.DataFrame) -> pd.DataFrame:
    """One row per pass of one match, all of them already measured by approach.py. The attack goes
    towards +x.

    dx, dy        where the nearest defender stood at release
    vx, vy        how she was moving in the half-second before release, m/s
    toward_aim    the same, straight towards the aim (`momentum` is towards where the receiver stood)
    left_m        meters from the aim at the touch; left_real: from where the receiver really was
    mark_id       the attacker nearest to her at release, not the receiver: who she leaves if she goes
    mark_x        how far up the pitch that attacker was
    cover10       other defenders goal-side of the aim and within 10 m of it
    block_vx      m/s the outfield defenders were dropping (+) or stepping up (-) before release
    spread        how spread out they were: root mean square distance from their center
    line_x        the deepest outfield defender
    away_rate     m/s towards the aim during the flight, averaged over teammates 20 m or more away
    away_n        how many of those there were
    lane_att      attackers ahead of the aim, within 7.5 m either side of her: danger she could see
    lane_run      m/s towards goal of the quickest of them (0 if none)
    any_run       the same for the quickest attacker ahead of the aim, anywhere
    lane_def      her teammates in that same lane, goal-side of the aim
    ball_*        ball x at whole seconds before release (b) and after the touch (a)
    """
    match_id = passes["match_id"].iloc[0]
    teams, keepers = player_teams(match_id), goalkeepers(match_id)
    release_offsets = (-BEFORE_FRAMES, 0, *(FPS * second for second in BALL_BEFORE_S))
    touch_offsets = (0, *(FPS * second for second in BALL_AFTER_S))
    wanted = {frame + offset for frame in passes["release"] for offset in release_offsets}
    wanted |= {frame + offset for frame in passes["touch"] for offset in touch_offsets}
    frames = read_frames(tracking_file(match_id), wanted)
    rows = []
    for play in passes.itertuples(index=False):
        moments = (play.release - BEFORE_FRAMES, play.release, play.touch)
        tracked = [frames[frame]["players"] for frame in moments]
        defenders = outfield_defenders(tracked, play.def_team_id, teams, keepers)
        row = {"match_id": match_id, "event_id": play.event_id}
        row |= _defense(play, tracked, defenders) | _attack(play, tracked, teams)
        rows.append(row | _ball(play, frames))
    return pd.DataFrame(rows)


def _defense(play: Any, tracked: list[dict], defenders: list[int]) -> dict:
    """How the nearest defender and her teammates were placed and moving."""
    sign, aim = attack_sign(play.attacking_side), np.array([play.aim_x, play.aim_y])
    before, release, touch = (positions(moment, defenders, sign) for moment in tracked)
    her = defenders.index(play.defender_id)
    others = np.arange(len(defenders)) != her
    velocity = (release - before) / BEFORE_S
    from_aim = distance(release, aim)
    closed = (from_aim - distance(touch, aim)) / play.flight
    away = others & (from_aim >= AWAY_M)
    goal_side = others & (release[:, 0] > aim[0])
    in_lane = np.abs(release[:, 1] - release[her, 1]) <= LANE_M
    receiver_spot = np.array(tracked[2][play.receiver_id]) * sign
    from_center = release - release.mean(axis=0)
    return {
        "dx": release[her, 0],
        "dy": release[her, 1],
        "vx": velocity[her, 0],
        "vy": velocity[her, 1],
        "toward_aim": velocity[her] @ (aim - release[her]) / max(from_aim[her], 1e-6),
        "left_m": distance(touch[her], aim),
        "left_real": distance(touch[her], receiver_spot),
        "cover10": int((goal_side & (from_aim <= COVER_M)).sum()),
        "block_vx": velocity[others, 0].mean(),
        "spread": np.sqrt((from_center**2).sum(axis=1).mean()),
        "lane_def": int((goal_side & in_lane).sum()),
        "line_x": release[:, 0].max(),
        "away_rate": closed[away].mean() if away.any() else np.nan,
        "away_n": int(away.sum()),
    }


def _attack(play: Any, tracked: list[dict], teams: dict[int, int]) -> dict:
    """The attackers she could leave, and those running ahead of the receiver."""
    before, release, _ = tracked
    attackers = [
        player
        for player in release
        if teams.get(player) == play.team_id and player != play.receiver_id
    ]
    if not attackers:
        nobody = {"mark_id": np.nan, "mark_x": np.nan}
        return nobody | {"lane_att": 0, "lane_run": 0.0, "any_run": 0.0}
    sign = attack_sign(play.attacking_side)
    her = np.array(release[play.defender_id]) * sign
    now = positions(release, attackers, sign)
    earlier = positions({**release, **before}, attackers, sign)  # untracked before: not moving
    run = (now[:, 0] - earlier[:, 0]) / BEFORE_S
    ahead = now[:, 0] > play.aim_x
    in_lane = ahead & (np.abs(now[:, 1] - her[1]) <= LANE_M)
    nearest = distance(now, her).argmin()
    return {
        "mark_id": attackers[nearest],
        "mark_x": now[nearest, 0],
        "lane_att": int(in_lane.sum()),
        "lane_run": run[in_lane].max(initial=0),
        "any_run": run[ahead].max(initial=0),
    }


def _ball(play: Any, frames: dict[int, dict]) -> dict:
    """How far up the pitch the ball was, second by second. Missing where it wasn't tracked."""
    sign = attack_sign(play.attacking_side)
    times = [(f"ball_b{-s}", play.release + FPS * s) for s in BALL_BEFORE_S]
    times += [(f"ball_a{s}", play.touch + FPS * s) for s in BALL_AFTER_S]
    ball_x = {name: frames[frame]["ball"][0] if frame in frames else None for name, frame in times}
    return {name: np.nan if x is None else x * sign for name, x in ball_x.items()}
