"""What every part of the review shares: the passes, extra controls, and tables by league."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .. import measure
from ..config import TABLES
from ..decisions import GO, HOLD, LEAGUES, decisions, far_group, in_reach
from ..effects import effect, interval, planned_controls
from ..routes import routes

MOVEMENT = ["speed", "toward_aim", "vx", "block_vx", "spread", "line_x", "cover10"]
LANE_DANGER = ["lane_att", "lane_run", "lane_def", "any_run"]

Controls = Callable[[pd.DataFrame], pd.DataFrame]


@dataclass(frozen=True)
class Sample:
    """The measured passes and the two groups nearly every part uses."""

    passes: pd.DataFrame  # every measured pass, planning matches included
    reach: pd.DataFrame  # decisions in reach
    far: pd.DataFrame  # decisions of defenders too far away to arrive


def load_sample() -> Sample:
    """Joins the two measured tables and adds what follows from both."""
    main, extra = measure.load(measure.PASSES), measure.load(measure.DETAILS)
    passes = main.merge(extra, on=["match_id", "event_id"], validate="1:1")
    if len(passes) != len(main):
        raise ValueError(
            "details.parquet doesn't cover every pass. Run scripts/11_details.py again."
        )
    # How fast she would have closed on the aim by simply carrying on as she was moving at release.
    coasting = np.hypot(
        passes["dx"] + passes["vx"] * passes["flight"] - passes["aim_x"],
        passes["dy"] + passes["vy"] * passes["flight"] - passes["aim_y"],
    )
    passes = routes(passes).assign(
        speed=np.hypot(passes["vx"], passes["vy"]),
        coast_rate=(passes["gap"] - coasting) / passes["flight"],
    )
    return Sample(passes, in_reach(decisions(passes)), far_group(passes))


def movement_controls(passes: pd.DataFrame) -> pd.DataFrame:
    """The planned controls plus how everyone was moving at release."""
    movement = passes[MOVEMENT].astype(float)
    movement = movement.fillna(movement.median())
    for name in ("toward_aim", "speed"):
        movement[f"{name}_sq"] = movement[name] ** 2
    return planned_controls(passes).join(movement)


def danger_controls(passes: pd.DataFrame) -> pd.DataFrame:
    """Movement controls plus the danger she could see in her own lane at release."""
    return movement_controls(passes).join(passes[LANE_DANGER].astype(float))


def backed_off(passes: pd.DataFrame) -> pd.Series:
    """Moved away from the aim faster than a hold allows."""
    return passes["rate"] < -HOLD


def could_go(passes: pd.DataFrame) -> pd.Series:
    """Far enough away for the lowest speed that counts as going."""
    return passes["gap"] >= GO * passes["flight"]


def clear_choices(passes: pd.DataFrame) -> pd.DataFrame:
    """The stricter version: going was possible, and holds didn't back off."""
    return passes[(passes["go"] | ~backed_off(passes)) & could_go(passes)]


def of_league(passes: pd.DataFrame, league: str) -> pd.DataFrame:
    """The test matches of one league, or of both."""
    return passes[passes["split"].isin(LEAGUES[league])]


def by_league(
    check: str,
    passes: pd.DataFrame,
    outcome: str = "through",
    controls: Controls = planned_controls,
    labels: dict | None = None,
) -> list[dict]:
    """The adjusted effect in the NWSL, the WSL and both, as table rows. Labels are extra
    columns."""
    rows = []
    for league in LEAGUES:
        group = of_league(passes, league)
        has_both = group["go"].nunique() == 2  # otherwise there is nothing to compare
        estimate, se = effect(group, outcome, controls(group)) if has_both else (np.nan, np.nan)
        row = {"check": check, "league": league, "n": len(group), "go_share": group["go"].mean()}
        row |= {"effect": estimate, "se": se} | interval(estimate, se)
        rows.append(row | (labels or {}))
    return rows


def show(table: pd.DataFrame) -> None:
    """Prints estimates with their intervals, one column per league."""
    columns = zip(table["effect"], table["low"], table["high"], table["n"])
    cells = [f"{e:+.1f} [{low:+.1f}, {high:+.1f}] n={n}" for e, low, high, n in columns]
    wide = table.assign(cell=cells).pivot_table(
        index="check", columns="league", values="cell", aggfunc="first", sort=False
    )
    print(wide.to_string())


def save(table: pd.DataFrame, name: str) -> None:
    """Writes outputs/tables/review_<name>.csv."""
    table.to_csv(TABLES / f"review_{name}.csv", index=False)
