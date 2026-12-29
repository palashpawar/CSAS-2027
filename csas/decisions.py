"""Who is in the comparison: what counts as going or holding, who could have arrived, and which
matches were for planning and which for the test. Definitions are fixed in analysis_plan.md."""

import pandas as pd

GO, HOLD = 2.0, 1.0  # m/s made up towards the aim while the ball travels: at least, at most
STILL = 1.0  # not committed yet: slower than this towards or away from the receiver before release
RUN = 5.0  # m/s: "meters short" = distance left at the touch after running at this speed
REACH = 6.0  # in reach: at most this many meters short
CLOSE = 3.0  # nearly there: the exploratory 3-meter cut-off
GAP = (3.0, 20.0)  # closer than this is already marking; further is somebody else's player
FAR_GAP = (16.0, 35.0)  # falsification: defenders this far away ...
FAR_SHORT = 8.0  # ... who would also end up more than this many meters short

# The `split` column. All WSL matches were kept for the test.
PLANNING, NWSL_TEST, WSL_TEST = "NWSL exploration", "NWSL held out", "WSL"
LEAGUES = {"NWSL": [NWSL_TEST], "WSL": [WSL_TEST], "Both": [NWSL_TEST, WSL_TEST]}


def decisions(
    passes: pd.DataFrame,
    go: float = GO,
    hold: float = HOLD,
    run: float = RUN,
    gap: tuple[float, float] = GAP,
    still: float = STILL,
    on_camera: bool = True,
) -> pd.DataFrame:
    """Passes where an uncommitted defender clearly went or clearly held. In-between is left out."""
    rate = passes["rate"]
    eligible = passes["gap"].between(*gap) & (passes["momentum"].abs() <= still)
    if on_camera:
        eligible &= passes["on_camera"]
    kept = passes[eligible & ((rate >= go) | (rate <= hold))]
    return kept.assign(
        short=kept["gap"] - run * kept["flight"],
        go=kept["rate"] >= go,
        aim_y_abs=kept["aim_y"].abs(),
        ball_speed=kept["pass_len"] / kept["flight"],
        forward=kept["aim_x"] - kept["x_start"],
    )


def in_reach(passes: pd.DataFrame, meters: float = REACH) -> pd.DataFrame:
    """The decisions where the defender could get within this distance of the aim by the touch."""
    return passes[passes["short"] <= meters]


def far_group(passes: pd.DataFrame) -> pd.DataFrame:
    """Falsification: decisions of defenders too far away for going to matter by the touch."""
    far = decisions(passes, gap=FAR_GAP)
    return far[far["short"] > FAR_SHORT]


def test_matches(passes: pd.DataFrame) -> pd.DataFrame:
    """Everything but the planning matches."""
    return passes[passes["split"] != PLANNING]


def seconds_to_arrive(passes: pd.DataFrame, speed: float) -> pd.Series:
    """Seconds after the touch at which a defender running at this speed since release would reach
    the aim. Negative if she would be there first."""
    return passes["gap"] / speed - passes["flight"]
