"""Does going pay? Adjusted differences between going and holding, with standard errors clustered by
match.

`effect` is the main estimate: a linear regression on the situation at release plus the pass's
flight time, speed and height, which are not known until it has been played.
`aipw` is the check that the answer does not depend on that linear form. Both compare defenders in
similar situations; neither can rule out something the defender saw and the data does not record.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold

CONTROLS = [
    "gap", "flight", "gap2", "momentum", "team_push", "block_x", "cover", "goal_side", "mark_dist",
    "mates10", "receiver_vx", "aim_x", "aim_y_abs", "x_start", "pass_len", "ball_speed", "forward",
    "high_pass", "player_targeted_xpass_completion", "since_regain", "lead", "minute_start",
]  # fmt: skip
SQUARED = ["gap", "flight", "momentum", "team_push", "aim_x"]
NORMAL_95 = 1.96
TREES = {
    "max_iter": 150,
    "learning_rate": 0.05,
    "max_leaf_nodes": 15,
    "min_samples_leaf": 100,
    "random_state": 0,
}


def planned_controls(passes: pd.DataFrame) -> pd.DataFrame:
    """The 22 controls in analysis_plan.md, with squares and one interaction."""
    controls = passes[CONTROLS].astype(float)
    controls = controls.fillna(controls.median())
    for name in SQUARED:
        controls[f"{name}_sq"] = controls[name] ** 2
    controls["gap_x_flight"] = controls["gap"] * controls["flight"]
    return controls


def with_fixed_effects(passes: pd.DataFrame, *columns: str) -> pd.DataFrame:
    """The planned controls plus an indicator for every value of these columns, less one of each."""
    indicators = [
        pd.get_dummies(passes[column], prefix=column, drop_first=True, dtype=float)
        for column in columns
    ]
    return planned_controls(passes).join(indicators)


def standardized(controls: pd.DataFrame) -> pd.DataFrame:
    """Controls with mean 0 and standard deviation 1. Constant ones are dropped."""
    controls = controls.loc[:, controls.std() > 0]
    return (controls - controls.mean()) / controls.std()


def regression(
    treatments: np.ndarray, outcomes: np.ndarray, controls: pd.DataFrame, matches: pd.Series
) -> tuple[np.ndarray, pd.DataFrame]:
    """Least squares of each outcome column on the treatment columns and the controls.

    Returns the treatment coefficients, one per treatment and outcome, and how far each match pulls
    each of them. Standard errors clustered by match come from those pulls.
    """
    treatments, outcomes = (
        np.asarray(a, float).reshape(len(a), -1) for a in (treatments, outcomes)
    )
    design = np.column_stack([treatments, np.ones(len(treatments)), standardized(controls)])
    weights = np.linalg.pinv(design.T @ design) @ design.T
    coefficients = weights @ outcomes
    residuals = outcomes - design @ coefficients
    of_treatments = range(treatments.shape[1])
    pulls = np.column_stack([residuals * weights[row][:, None] for row in of_treatments])
    by_match = pd.DataFrame(pulls).groupby(matches.to_numpy()).sum()
    return coefficients[of_treatments].ravel(), by_match


def clustered_se(pulls: pd.Series | pd.DataFrame) -> float | pd.Series:
    """Standard error from each match's pull on an estimate."""
    return np.sqrt((pulls**2).sum() * len(pulls) / (len(pulls) - 1))


def _go_minus_hold(
    passes: pd.DataFrame, outcome: str, controls: pd.DataFrame | None
) -> tuple[float, pd.Series]:
    if passes["go"].nunique() < 2:
        raise ValueError(f"{outcome}: needs passes where she went and passes where she held")
    controls = planned_controls(passes) if controls is None else controls
    points = 100 * passes[outcome].to_numpy(float)
    estimate, pulls = regression(passes["go"], points, controls, passes["match_id"])
    return estimate[0], pulls[0]


def effect(
    passes: pd.DataFrame, outcome: str, controls: pd.DataFrame | None = None
) -> tuple[float, float]:
    """(go minus hold, standard error) in percentage points, with the planned controls unless told
    otherwise."""
    estimate, pulls = _go_minus_hold(passes, outcome, controls)
    return estimate, clustered_se(pulls)


def raw_effect(passes: pd.DataFrame, outcome: str) -> tuple[float, float]:
    """The same without any controls."""
    return effect(passes, outcome, pd.DataFrame(index=passes.index))


def difference(
    first: pd.DataFrame,
    second: pd.DataFrame,
    outcome: str,
    first_controls: pd.DataFrame | None = None,
    second_controls: pd.DataFrame | None = None,
) -> tuple[float, float]:
    """(effect in the first group minus effect in the second, standard error). The groups come from
    the same matches, so each match's pulls are netted first."""
    first_estimate, first_pulls = _go_minus_hold(first, outcome, first_controls)
    second_estimate, second_pulls = _go_minus_hold(second, outcome, second_controls)
    net = first_pulls.sub(second_pulls, fill_value=0)
    return first_estimate - second_estimate, clustered_se(net)


def aipw(passes: pd.DataFrame, outcome: str, folds: int = 5) -> tuple[float, float, float]:
    """Cross-fitted doubly robust version with boosted trees, folds split by match.

    Returns the difference, its standard error, and the share of passes with an extreme chance of
    going: situations where nearly everyone goes or nearly everyone holds.
    """
    controls = passes[CONTROLS].astype(float).to_numpy()
    went = passes["go"].to_numpy()
    points = 100 * passes[outcome].to_numpy(float)
    matches = passes["match_id"].to_numpy()
    if_went, if_held, chance = (np.empty(len(passes)) for _ in range(3))
    for train, test in GroupKFold(folds).split(controls, went, matches):
        for prediction, group in ((if_went, train[went[train]]), (if_held, train[~went[train]])):
            model = HistGradientBoostingRegressor(**TREES).fit(controls[group], points[group])
            prediction[test] = model.predict(controls[test])
        model = HistGradientBoostingClassifier(**TREES).fit(controls[train], went[train])
        chance[test] = model.predict_proba(controls[test])[:, 1]
    extreme = ((chance < 0.05) | (chance > 0.95)).mean()
    chance = chance.clip(0.05, 0.95)
    scores = (
        if_went
        - if_held
        + went * (points - if_went) / chance
        - ~went * (points - if_held) / (1 - chance)
    )
    pulls = pd.Series(scores - scores.mean()).groupby(matches).sum()
    return scores.mean(), clustered_se(pulls) / len(passes), extreme


def interval(estimate: float, se: float) -> dict[str, float]:
    """An estimate with its 95% interval, as table columns."""
    margin = NORMAL_95 * se
    return {"effect": estimate, "low": estimate - margin, "high": estimate + margin}


def as_text(estimate: float, low: float, high: float) -> str:
    """An estimate and its interval as text, or N/A when there was nothing to compare."""
    if np.isnan([estimate, low, high]).any():
        return "N/A"
    return f"{estimate:+.1f} [{low:+.1f}, {high:+.1f}]"


def describe(estimate: float, se: float) -> str:
    """An estimate and its 95% interval as text."""
    return as_text(*interval(estimate, se).values())


def match_bootstrap_means(
    data: pd.DataFrame, value: str, by: str, n_boot: int = 2000, seed: int = 0
) -> pd.DataFrame:
    """Mean of `value` per group, with a standard error from resampling whole matches: possessions
    in the same match share opponent and game state, so they are not independent."""
    data = data.dropna(subset=[value, by])
    sums, counts = (
        data.pivot_table(index="match_id", columns=by, values=value, aggfunc=how, fill_value=0.0)
        for how in ("sum", "count")
    )
    chances = np.full(len(sums), 1 / len(sums))
    draws = np.random.default_rng(seed).multinomial(len(sums), chances, size=n_boot)
    with np.errstate(invalid="ignore", divide="ignore"):
        resampled = (draws @ sums.to_numpy()) / (draws @ counts.to_numpy())
    return pd.DataFrame(
        {
            "mean": sums.sum() / counts.sum(),
            "se_match": np.nanstd(resampled, axis=0, ddof=1),
            "n": counts.sum(),
            "n_matches": (counts > 0).sum(),
        },
        index=sums.columns,
    )
