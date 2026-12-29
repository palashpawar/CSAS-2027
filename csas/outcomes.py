"""What happens after the first touch, and one thing that happened before the pass. See
corrections.md, 1 and 2."""

import numpy as np
import pandas as pd

from .config import FPS
from .tracking import attack_sign

WINDOW_S = 5  # seconds from the touch for "played through" and "ball won"
PROGRESS_M = 10  # played through: controlled this far beyond where the receiver was heading
OTHER_PROGRESS_M = (5, 15)  # the same for the sensitivity checks
SHOT_S = 15  # seconds from the touch for shots, by either team
LONGEST_S = 10  # crossings later than this aren't looked for


def control(possessions: pd.DataFrame, frames: dict[int, dict]) -> pd.DataFrame:
    """Who was on the ball and where, at every frame of every possession in one match.

    Positions are the tracked position of the player in possession, with the attack going towards
    +x. Where a frame is missing, the known positions on either side are joined with a straight
    line. The event data's start and end points are known positions too.
    """
    parts = []
    for run in possessions.sort_values(["period", "frame_start"]).itertuples(index=False):
        sign = attack_sign(run.attacking_side)
        span = np.arange(run.frame_start, run.frame_end + 1)
        known = {run.frame_start: (run.x_start, run.y_start), run.frame_end: (run.x_end, run.y_end)}
        for frame in span:
            position = frames[frame]["players"].get(run.player_id) if frame in frames else None
            if position is not None:
                known[frame] = (position[0] * sign, position[1] * sign)
        at = sorted(frame for frame, (x, _) in known.items() if not np.isnan(x))
        if at:
            x, y = (np.interp(span, at, [known[frame][axis] for frame in at]) for axis in (0, 1))
        else:
            x = y = np.full(len(span), np.nan)
        parts.append((run.period, span, run.team_id, run.player_id, x, y))
    lengths = [len(part[1]) for part in parts]
    period, frame, team, player, x, y = zip(*parts)
    return pd.DataFrame(
        {
            "period": np.repeat(period, lengths),
            "frame": np.concatenate(frame),
            "team_id": np.repeat(team, lengths),
            "player_id": np.repeat(player, lengths),
            "x": np.concatenate(x),
            "y": np.concatenate(y),
        }
    )


def _arrays(table: pd.DataFrame, period: int, *columns: str) -> list[np.ndarray]:
    """These columns of one half, as arrays."""
    half = table[table["period"] == period]
    return [half[column].to_numpy() for column in columns]


def crossings(passes: pd.DataFrame, ball: pd.DataFrame) -> pd.DataFrame:
    """The first frame in which the attack controls the ball PROGRESS_M or more beyond the aim,
    before the other team has it.

    cross_s              seconds from the touch to that frame, infinite if not within LONGEST_S
    cross_y              where the ball crossed the line on the way there
    cross_by             who was on the ball at that frame
    cross5_s, cross15_s  cross_s for the other distances
    """
    rows = {}
    for period, group in passes.groupby("period"):
        frame, team, player, x, y = _arrays(ball, period, "frame", "team_id", "player_id", "x", "y")
        for index, touch, own, aim_x in zip(
            group.index, group["touch"], group["team_id"], group["aim_x"]
        ):
            first = np.searchsorted(frame, touch)
            stop = np.searchsorted(frame, touch + LONGEST_S * FPS, side="right")
            lost = np.flatnonzero(team[first:stop] != own)
            if len(lost):  # strictly before the other team has it
                stop = first + np.searchsorted(frame[first:stop], frame[first + lost[0]])
            row = {"cross_s": np.inf, "cross_y": np.nan, "cross_by": np.nan}
            for meters in (PROGRESS_M, *OTHER_PROGRESS_M):
                line = aim_x + meters
                beyond = np.flatnonzero(x[first:stop] >= line)
                at = first + beyond[0] if len(beyond) else None
                seconds = np.inf if at is None else (frame[at] - touch) / FPS
                if meters != PROGRESS_M:
                    row[f"cross{meters}_s"] = seconds
                elif at is not None:
                    row |= {"cross_s": seconds, "cross_y": y[at], "cross_by": player[at]}
                    if at > first:
                        share = (line - x[at - 1]) / (x[at] - x[at - 1])
                        row["cross_y"] = y[at - 1] + share * (y[at] - y[at - 1])
            rows[index] = row
    return pd.DataFrame.from_dict(rows, orient="index", dtype=float)


def gained_before(passes: pd.DataFrame, ball: pd.DataFrame) -> pd.Series:
    """1 if the ball was PROGRESS_M or more further forward at release than exactly WINDOW_S
    earlier, 0 if not, and missing if the other team has had it since. Going can't have caused it.

    With a pass in the air, the ball is on the line between the two players.
    """
    gained = pd.Series(np.nan, index=passes.index)
    for period, group in passes.groupby("period"):
        frame, team, x = _arrays(ball, period, "frame", "team_id", "x")
        spell = np.cumsum(np.r_[True, team[1:] != team[:-1]])
        for index, release, x_end in zip(group.index, group["release"], group["x_end"]):
            moment = release - WINDOW_S * FPS
            now, then = np.searchsorted(frame, [release, moment], side="right") - 1
            if then >= 0 and spell[then] == spell[now]:
                x_then = np.interp(moment, frame[then : then + 2], x[then : then + 2])
                gained[index] = float(x_end - x_then >= PROGRESS_M)
    return gained


def _won_and_shots(passes: pd.DataFrame, possessions: pd.DataFrame) -> pd.DataFrame:
    """Whether the ball was won, and whether either team shot, soon after each touch."""
    parts = []
    for period, group in passes.groupby("period"):
        columns = ("frame_start", "frame_end", "team_id", "end_type")
        start, end, team, end_type = _arrays(possessions, period, *columns)
        touch, own = (group[column].to_numpy()[:, None] for column in ("touch", "team_id"))
        starts_soon = (start >= touch) & (start <= touch + WINDOW_S * FPS)
        shot_soon = (end_type == "shot") & (end >= touch) & (end <= touch + SHOT_S * FPS)
        happened = {
            "won": starts_soon & (team != own),
            "shot_against": shot_soon & (team == own),
            "shot_for": shot_soon & (team != own),
        }
        flags = {name: hits.any(axis=1) for name, hits in happened.items()}
        parts.append(pd.DataFrame(flags, index=group.index))
    return pd.concat(parts)


def outcomes(passes: pd.DataFrame, possessions: pd.DataFrame, ball: pd.DataFrame) -> pd.DataFrame:
    """The passes of one match with their crossings and:

    through        played through: cross_s is within WINDOW_S
    gained_before  see gained_before()
    won            the defending team has a possession that starts within WINDOW_S of the touch
    shot_against   the attackers shoot within SHOT_S; shot_for: the defending team does
    """
    passes = passes.join(crossings(passes, ball))
    passes["through"] = passes["cross_s"] <= WINDOW_S
    passes["gained_before"] = gained_before(passes, ball)
    return passes.join(_won_and_shots(passes, possessions))
