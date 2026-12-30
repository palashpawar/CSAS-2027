"""Part A. Is "go or hold" measured properly, and do the falsification checks still fail?"""

import numpy as np
import pandas as pd

from ..decisions import CLOSE, GO, PLANNING, REACH, decisions, in_reach, test_matches
from ..effects import planned_controls
from .common import (
    Sample,
    backed_off,
    by_league,
    clear_choices,
    could_go,
    movement_controls,
    save,
    show,
)

SLOW = 1.5  # m/s in any direction


def run(sample: Sample) -> None:
    reach = sample.reach
    _describe_choices(test_matches(reach))
    _pace(test_matches(reach))
    anticipated = in_reach(decisions(_with_predicted_flight(sample.passes)))
    definitions = [
        *by_league("As planned", reach),
        *by_league(
            "Go vs set (holds that didn't back off)", reach[reach["go"] | ~backed_off(reach)]
        ),
        *by_league("Go vs drop", reach[reach["go"] | backed_off(reach)]),
        *by_league("Going was possible", reach[could_go(reach)]),
        *by_league("Movement controls", reach, controls=movement_controls),
        *by_league(
            "RULE: set, possible, movement controls",
            clear_choices(reach),
            controls=movement_controls,
        ),
        *by_league("Not already carried there", _not_carried(reach), controls=movement_controls),
        *by_league(
            "Slower than 1.5 m/s in any direction", _slow(reach), controls=movement_controls
        ),
        *by_league("Travel time predicted at release", anticipated),
    ]
    definitions = pd.DataFrame(definitions)
    save(definitions, "definitions")
    show(definitions)
    print()
    _falsification(sample)


def _slow(passes: pd.DataFrame) -> pd.DataFrame:
    return passes[passes["speed"] < SLOW]


def _not_carried(passes: pd.DataFrame) -> pd.DataFrame:
    """Without defenders who would have counted as going by just carrying on as they were."""
    return passes[passes["coast_rate"] < GO]


def _describe_choices(reach: pd.DataFrame) -> None:
    held, went = reach[~reach["go"]], reach[reach["go"]]
    speed = reach["speed"]
    print(
        f"   holds that are really dropping off: {backed_off(held).mean():.1%}; "
        f"cases where going was impossible: {(~could_go(reach)).mean():.1%}; "
        "goes that carrying on would have produced anyway: "
        f"{(went['coast_rate'] >= GO).mean():.1%}\n"
        f"   speed at release, any direction: median {speed.median():.1f} m/s, "
        f"quarter above {speed.quantile(0.75):.1f}"
    )


def _pace(reach: pd.DataFrame) -> None:
    """What going looks like on the pitch: nobody averages 5 m/s from a standing start."""
    bands = pd.cut(reach["short"], [-15, CLOSE, REACH], labels=["3 m or less", "3 to 6 m"])
    reach = reach.assign(band=bands, covered=reach["gap"] - reach["left_m"])
    pace = reach.groupby(["band", "go"], observed=True).agg(
        n=("go", "size"),
        start_m=("gap", "median"),
        pass_s=("flight", "median"),
        speed=("rate", "median"),
        covered_m=("covered", "median"),
        left_m=("left_real", "median"),
    )
    save(pace.reset_index(), "pace")
    print(pace.round(1).to_string())


def _with_predicted_flight(passes: pd.DataFrame) -> pd.DataFrame:
    """Redo the aim, the distance and the reach with a travel time predicted from the pass's length
    at release, its height and its completion probability, fitted on the planning matches."""
    length = np.hypot(passes["recv_x"] - passes["x_end"], passes["recv_y"] - passes["y_end"])
    high = passes["high_pass"].astype("boolean").fillna(False).astype(float)
    ease = passes["player_targeted_xpass_completion"]
    ease = ease.fillna(ease.median())
    predictors = np.column_stack(
        [np.ones(len(passes)), length, length**2, high, high * length, ease]
    )
    planning = (passes["split"] == PLANNING).to_numpy()
    flight = passes["flight"]
    fitted = np.linalg.lstsq(predictors[planning], flight[planning], rcond=None)[0]
    predicted = (predictors @ fitted).clip(0.5, 3)
    explained = np.corrcoef(predicted[~planning], flight[~planning])[0, 1] ** 2
    print(
        f"   travel time predicted at release explains {explained:.0%} of the real one "
        "on the test matches"
    )
    aim_x, aim_y = (
        passes[f"recv_{axis}"]
        + (passes[f"aim_{axis}"] - passes[f"recv_{axis}"]) / flight * predicted
        for axis in "xy"
    )
    return passes.assign(
        flight=predicted,
        gap=np.hypot(passes["dx"] - aim_x, passes["dy"] - aim_y),
        aim_x=aim_x,
        aim_y=aim_y,
        pass_len=np.hypot(aim_x - passes["x_end"], aim_y - passes["y_end"]),
    )


def _falsification(sample: Sample) -> None:
    """The two checks that should be zero, for narrower groups and with more controls."""
    known = sample.reach[sample.reach["gained_before"].notna()]
    groups = {
        "": lambda passes: passes,
        ", slower than 1.5 m/s": _slow,
        ", not already carried": _not_carried,
    }
    controls = {"planned controls": planned_controls, "movement controls": movement_controls}
    rows = []
    for group_label, narrow in groups.items():
        for controls_label, chosen in controls.items():
            label = f"{group_label}: {controls_label}"
            rows += by_league(
                f"Ground gained before{label}", narrow(known), "gained_before", chosen
            )
            rows += by_league(f"Too far away{label}", narrow(sample.far), "through", chosen)
    table = pd.DataFrame(rows)
    save(table, "falsification")
    show(table)
