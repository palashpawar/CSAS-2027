"""Numbers the report quotes that are not in the planned tables. Parts 1, 3 and 4 were added AFTER
the test results were seen, so they are exploratory.

Usage: .venv/bin/python scripts/09_after_the_fact.py   (after 06; prints league summaries only)
"""

import numpy as np
import pandas as pd

import _path  # noqa: F401

from csas import measure
from csas.decisions import (
    FAR_GAP,
    GAP,
    LEAGUES,
    REACH,
    decisions,
    far_group,
    in_reach,
    test_matches,
)
from csas.effects import (
    CONTROLS,
    NORMAL_95,
    describe,
    difference,
    effect,
    planned_controls,
    standardized,
)

LABELS = {
    "gap": "distance",
    "flight": "travel time",
    "momentum": "already moving",
    "team_push": "team already pressing",
    "aim_x": "pitch position",
}


def ground_gained(reach: pd.DataFrame) -> None:
    print(
        "1. Does ground gained before the pass explain the main result? (passes where it is known)"
    )
    known = reach[reach["gained_before"].notna()]
    for league, splits in LEAGUES.items():
        passes = known[known["split"].isin(splits)]
        gained = passes["gained_before"]
        with_it = planned_controls(passes).assign(gained=gained.astype(float))
        as_treatment = passes.assign(go=gained.astype(bool))
        print(
            f"   {league}: n {len(passes)}, as planned {describe(*effect(passes, 'through'))}, "
            f"with it as a control {describe(*effect(passes, 'through', with_it))}; "
            f"earlier gain on later played through {describe(*effect(as_treatment, 'through'))}"
        )
    leagues = (reach[reach["split"].isin(LEAGUES[league])] for league in ("NWSL", "WSL"))
    print(f"   NWSL minus WSL: {describe(*difference(*leagues, 'through'))}")


def percent_true(answers: pd.Series) -> str:
    """How often the answer is yes, or N/A when there are no cases."""
    return "N/A" if answers.empty else f"{100 * answers.mean():.0f}%"


def describe_cases(passes: pd.DataFrame, reach: pd.DataFrame) -> None:
    print("2. Describing the cases")
    any_momentum = in_reach(decisions(passes, still=np.inf))
    for speed in (2, 3):
        moving = any_momentum[any_momentum["momentum"] >= speed]
        print(f"   already closing at {speed} m/s or more: {percent_true(moving['go'])} go")
    print(
        f"   uncommitted, in reach: {percent_true(reach['go'])} go; "
        f"median flight {reach['flight'].median():.1f} s, gap {reach['gap'].median():.0f} m"
    )
    seen = passes[passes["gap"].between(*GAP) & passes["on_camera"]]
    miss = np.hypot(seen["aim_x"] - seen["spot_x"], seen["aim_y"] - seen["spot_y"])
    print(
        f"   aim to real receiving point, median {miss.median():.1f} m; "
        f"on camera {percent_true(passes['on_camera'])}"
    )
    team_matches = reach.groupby(["match_id", "def_team_id"]).ngroups
    held = reach[~reach["go"]]
    for label, group in (("in reach", held), ("with 3 m or less to go", in_reach(held, 3))):
        print(
            f"   holds {label} per team per match {len(group) / team_matches:.0f}, "
            f"of which played through {group['through'].sum() / team_matches:.1f}"
        )


def squared_error(outcome: np.ndarray, predictors: np.ndarray) -> float:
    fitted = predictors @ np.linalg.lstsq(predictors, outcome, rcond=None)[0]
    return ((outcome - fitted) ** 2).sum()


def without_control(controls: pd.DataFrame, name: str) -> pd.DataFrame:
    """The controls less this one and everything computed from it."""
    drop = [name, f"{name}_sq"]
    if name in ("gap", "flight"):
        drop.append("gap_x_flight")
    return controls.drop(columns=drop, errors="ignore")


def hidden_factor(passes: pd.DataFrame) -> tuple[float, float, pd.DataFrame]:
    """How strong an unmeasured factor would have to be (Cinelli & Hazlett 2020).

    Returns the main estimate, the share of the rest of going and of the outcome that a hidden
    factor would need to explain to erase it, and what is left of the estimate if a hidden factor
    were one, two or three times as strong as each control.
    """
    controls = standardized(planned_controls(passes)).assign(constant=1.0)
    outcome, went = 100 * passes["through"].to_numpy(float), passes["go"].to_numpy(float)
    estimate, se = effect(passes, "through")
    freedom = len(passes) - controls.shape[1] - 1
    outcome_error = squared_error(outcome, np.column_stack([went, controls]))
    went_error = squared_error(went, controls.to_numpy())
    partial_f = abs(estimate) * np.sqrt(went_error / outcome_error)
    needed = (np.sqrt(partial_f**4 + 4 * partial_f**2) - partial_f**2) / 2
    rows = []
    for name in CONTROLS:
        rest = without_control(controls, name).to_numpy()
        # Share of going, and of the outcome given going, that this control explains beyond the
        # rest.
        r2_went = 1 - went_error / squared_error(went, rest)
        r2_outcome = 1 - outcome_error / squared_error(outcome, np.column_stack([went, rest]))
        for times in (1, 2, 3):
            hidden_went = times * r2_went / (1 - r2_went)
            overlap = times * r2_went**2 / ((1 - times * r2_went) * (1 - r2_went))
            hidden_outcome = (
                ((np.sqrt(times) + np.sqrt(overlap)) / np.sqrt(1 - overlap)) ** 2
                * r2_outcome
                / (1 - r2_outcome)
            )
            bias = np.sqrt(hidden_outcome * hidden_went / (1 - hidden_went))
            left = estimate + bias * np.sqrt(outcome_error / went_error)
            wider = np.sqrt((1 - hidden_outcome) / (1 - hidden_went) * freedom / (freedom - 1))
            rows.append(
                {
                    "control": LABELS.get(name, name),
                    "times": times,
                    "going": r2_went,
                    "outcome": r2_outcome,
                    "left": left,
                    "high": left + NORMAL_95 * se * wider,
                }
            )
    return estimate, needed, pd.DataFrame(rows)


def hidden_factors(reach: pd.DataFrame) -> None:
    print("3. How strong would something unmeasured have to be? (both leagues, in reach)")
    estimate, needed, table = hidden_factor(reach)
    print(
        f"   to erase {estimate:+.1f} points it would need to explain "
        f"{100 * needed:.1f}% of what's "
        "left in both going and being played through"
    )
    strongest = table[table["times"] == 1].nlargest(6, "left")
    percent = {column: 100 * strongest[column] for column in ("going", "outcome")}
    print(strongest.assign(**percent).round(2).to_string(index=False))
    first = table[table["control"] == strongest["control"].iloc[0]]
    print(first[["control", "times", "left", "high"]].round(2).to_string(index=False))


def far_overlap(passes: pd.DataFrame, reach: pd.DataFrame) -> None:
    print("4. Is anyone in both the far group and the in-reach group?")
    wide, far = decisions(passes, gap=FAR_GAP), far_group(passes)
    if not far.index.intersection(reach.index).empty:
        raise ValueError("a pass is in both groups")
    for league, splits in LEAGUES.items():
        all_far, planned = (group[group["split"].isin(splits)] for group in (wide, far))
        print(
            f"   {league}: {len(all_far)} were 16 to 35 m away, "
            f"{len(in_reach(all_far))} of them could "
            f"get within 6 m; the 8 m rule leaves {len(planned)}, {len(in_reach(planned))} of them "
            f"within 6 m. As planned {describe(*effect(planned, 'through'))}"
        )
        for speed in (6, 7, 8):  # leave out anyone who could get within 6 m by running faster
            beyond = planned[planned["gap"] - speed * planned["flight"] > REACH]
            print(
                f"      also out of reach at {speed} m/s: {len(beyond)} left "
                f"({beyond['go'].sum()} went), {describe(*effect(beyond, 'through'))}"
            )


def main() -> None:
    passes = test_matches(measure.load(measure.PASSES))
    reach = in_reach(decisions(passes))
    ground_gained(reach)
    describe_cases(passes, reach)
    hidden_factors(reach)
    far_overlap(passes, reach)


if __name__ == "__main__":
    main()
