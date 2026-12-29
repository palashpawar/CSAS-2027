"""Parts B3 and B4. One defender or the whole team, how alike the two groups are, and whether a few
teams or matches drive the result."""

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from ..decisions import LEAGUES, decisions, in_reach, test_matches
from ..effects import (
    CONTROLS,
    clustered_se,
    effect,
    interval,
    planned_controls,
    regression,
    standardized,
)
from .common import MOVEMENT, Sample, by_league, movement_controls, of_league, save, show

EVERY_SPEED = 1.5  # m/s: one line between going and holding, so that nobody is left out


def run_teammates(sample: Sample) -> None:
    """Part B3: her speed towards the aim next to that of teammates too far away to matter."""
    everyone = in_reach(decisions(sample.passes, go=EVERY_SPEED, hold=EVERY_SPEED))
    everyone = everyone[everyone["away_n"] >= 1]
    speeds = {"nearest defender, per m/s": "rate", "teammates 20 m+ away, per m/s": "away_rate"}
    rows = []
    for label, controls in (("planned", planned_controls), ("movement", movement_controls)):
        for league in LEAGUES:
            passes = of_league(everyone, league)
            points = 100 * passes["through"].to_numpy(float)
            estimates, pulls = regression(
                passes[list(speeds.values())], points, controls(passes), passes["match_id"]
            )
            for (check, column), estimate, se in zip(
                speeds.items(), estimates, clustered_se(pulls)
            ):
                row = {"check": f"{check}, {label}", "league": league, "n": len(passes)}
                rows.append(row | interval(estimate, se) | {"sd": passes[column].std(ddof=0)})
    table = pd.DataFrame(rows)
    save(table, "teammates")
    show(table)
    print("   spread (sd, m/s):", table[table["league"] == "Both"]["sd"].round(2).tolist())

    with_away = sample.reach[sample.reach["away_n"] >= 1]
    extra = by_league(
        "main result, teammates' movement as a control",
        with_away,
        controls=lambda passes: planned_controls(passes).join(passes["away_rate"]),
    )
    show(pd.DataFrame(extra))


def run_balance(sample: Sample) -> None:
    """Part B4: overlap, balance before and after weighting, and leaving out teams and matches."""
    balance, overlap, influence = [], [], []
    for name, passes in (("main", test_matches(sample.reach)), ("far", test_matches(sample.far))):
        controls = standardized(movement_controls(passes))
        went = passes["go"].to_numpy()
        model = LogisticRegression(C=1e6, max_iter=2000).fit(controls, went)
        chance = model.predict_proba(controls)[:, 1]
        weights = np.where(went, 1 - chance, chance)  # overlap weights
        balance.append(_balance(name, passes, went, weights))
        overlap.append(_overlap_weighted(name, passes, weights, chance))
        influence += _leave_one_out(name, passes)
    balance, overlap, influence = pd.concat(balance), pd.DataFrame(overlap), pd.DataFrame(influence)
    save(balance, "balance")
    save(overlap, "overlap")
    save(influence, "leave_one_out")

    size = balance.assign(raw=balance["raw"].abs(), weighted=balance["weighted"].abs())
    print(size.groupby("group")[["raw", "weighted"]].agg(["max", "median"]).round(3).to_string())
    largest = size[size["group"] == "main"].nlargest(8, "raw").index
    main = balance[balance["group"] == "main"]
    print(main.loc[largest, ["control", "raw", "weighted"]].round(2).to_string(index=False))
    print(overlap.round(2).to_string(index=False))
    print(influence.round(1).to_string(index=False))


def _balance(
    name: str, passes: pd.DataFrame, went: np.ndarray, weights: np.ndarray
) -> pd.DataFrame:
    """Standardized differences between those who went and those who held, for every control."""
    controls = passes[[*CONTROLS, *MOVEMENT]].astype(float)
    controls = controls.fillna(controls.median())
    spread = np.sqrt((controls[went].var() + controls[~went].var()) / 2)

    def gap(weight: np.ndarray) -> pd.Series:
        means = (
            np.average(controls[group], axis=0, weights=weight[group]) for group in (went, ~went)
        )
        return (next(means) - next(means)) / spread

    table = pd.DataFrame(
        {"group": name, "raw": gap(np.ones(len(passes))), "weighted": gap(weights)}
    )
    return table.rename_axis("control").reset_index()


def _overlap_weighted(
    name: str, passes: pd.DataFrame, weights: np.ndarray, chance: np.ndarray
) -> dict:
    """The weighted difference, which counts most where both choices were common."""
    went = passes["go"].to_numpy()
    points = 100 * passes["through"].to_numpy(float)
    design = np.column_stack([went, np.ones(len(passes))]).astype(float)
    weighted = design * weights[:, None]
    inverse = np.linalg.inv(weighted.T @ design)
    coefficients = inverse @ weighted.T @ points
    scores = pd.DataFrame((points - design @ coefficients)[:, None] * weighted)
    scores = scores.groupby(passes["match_id"].to_numpy()).sum().to_numpy()
    se = np.sqrt(((scores @ inverse[0]) ** 2).sum())
    row = {"check": f"{name}: overlap-weighted", "league": "Both", "n": len(passes)}
    row |= interval(coefficients[0], se)
    row["extreme"] = ((chance < 0.05) | (chance > 0.95)).mean()
    for label, group in (("go", went), ("hold", ~went)):
        row[f"e_{label}_p10"], row[f"e_{label}_p90"] = np.quantile(chance[group], [0.1, 0.9])
    return row


def _leave_one_out(name: str, passes: pd.DataFrame) -> list[dict]:
    """The range of the estimate when each team, opponent or match is left out in turn."""
    full = effect(passes, "through")[0]
    rows = []
    for unit, column in (("team", "def_team_id"), ("opponent", "team_id"), ("match", "match_id")):
        without = [
            effect(passes[passes[column] != value], "through")[0]
            for value in passes[column].unique()
        ]
        row = {"group": name, "left_out": unit, "units": len(without), "full": full}
        rows.append(row | {"min": min(without), "max": max(without)})
    return rows
