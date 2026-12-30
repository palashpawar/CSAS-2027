"""Parts B1 and B2. Does the gap fade with distance, is 3 m a boundary, and when does the gap
open?"""

from collections.abc import Callable

import numpy as np
import pandas as pd

from ..decisions import CLOSE, GAP, LEAGUES, REACH, WSL_TEST, decisions, test_matches
from ..effects import as_text, planned_controls
from .common import Sample, by_league, movement_controls, of_league, save, show
from .resampling import MatchProducts, independent_columns, match_draws

CURVE_AT = np.arange(-4, 16.01, 0.5)  # meters short
CUTOFFS = np.arange(-4, 10.01, 0.5)
CUTOFF_DRAWS = 300
FOLDS = 5
MIDDLE_95 = [0.025, 0.975]


def spline(x: np.ndarray, knots: np.ndarray) -> np.ndarray:
    """A constant and a restricted cubic spline: smooth in the middle, straight beyond the outer
    knots."""

    def cubed(values: np.ndarray) -> np.ndarray:
        return np.clip(values, 0, None) ** 3

    *inner, before_last, last = knots
    width = last - before_last
    scale = (last - knots[0]) ** 2
    bends = [
        (
            cubed(x - knot)
            - cubed(x - before_last) * (last - knot) / width
            + cubed(x - last) * (before_last - knot) / width
        )
        / scale
        for knot in inner
    ]
    return np.column_stack([np.ones(len(x)), x, *bends])


class DistanceModel:
    """One model of being played through at every distance. Controls may matter differently by
    distance; how much going matters depends on the basis columns it is given."""

    def __init__(self, passes: pd.DataFrame, controls: Callable[[pd.DataFrame], pd.DataFrame]):
        self.short = passes["short"].to_numpy(float)
        self.went = passes["go"].to_numpy(float)
        self.points = 100 * passes["through"].to_numpy(float)
        self.matches = passes["match_id"]
        self.controls = independent_columns(controls(passes), interact_with=self.short)

    def products(self, basis: np.ndarray) -> MatchProducts:
        design = np.column_stack([self.went[:, None] * basis, self.controls])
        return MatchProducts(design, self.points, self.matches, self.matches.unique())


def run_curve(sample: Sample, n_boot: int = 1000) -> None:
    """Part B1: the gap at every distance, group contrasts, and where the best cut-off would be."""
    every = decisions(sample.passes, gap=(3, 35))
    curves, contrasts = [], []
    for label, controls in (("planned", planned_controls), ("movement", movement_controls)):
        for league in LEAGUES:
            passes = of_league(every, league)
            model = DistanceModel(passes, controls)
            knots = np.quantile(model.short, [0.05, 0.35, 0.65, 0.95])
            basis = spline(model.short, knots)
            generator = np.random.default_rng(0)
            draws = match_draws(passes["match_id"].nunique(), n_boot, generator)
            # Row 0 is the estimate, from every match once. The other rows are resamples.
            going = model.products(basis).solve(draws)[0][:, : basis.shape[1]]

            curve = going @ spline(CURVE_AT, knots).T
            low, high = np.quantile(curve[1:], MIDDLE_95, axis=0)
            labels = {"controls": label, "league": league}
            curves.append(
                pd.DataFrame(
                    labels | {"short": CURVE_AT, "effect": curve[0], "low": low, "high": high}
                )
            )
            contrasts += _contrasts(
                passes, basis, going, passes.index.isin(sample.far.index), labels
            )
            if league == "Both" and label == "planned":
                cutoffs = _cutoffs(model, passes, basis, draws, generator)
    contrasts = pd.DataFrame(contrasts)
    save(pd.concat(curves), "curve")
    save(contrasts, "contrast")
    save(cutoffs, "cutoff")
    for label, table in contrasts.groupby("controls", sort=False):
        print(label, "controls")
        show(table)
    print(cutoffs.round(4).to_string(index=False, na_rep="N/A"))
    _support(test_matches(every))


def _contrasts(
    passes: pd.DataFrame, basis: np.ndarray, going: np.ndarray, is_far: np.ndarray, labels: dict
) -> list[dict]:
    """The curve averaged over the defenders of each distance group, and the groups compared."""
    short = passes["short"]
    is_middle = (short > CLOSE) & (short <= REACH) & (passes["gap"] <= GAP[1])
    close, middle, far = (
        going @ basis[group].mean(axis=0) for group in (short <= CLOSE, is_middle, is_far)
    )
    values = {
        "close, 3 m or less": close,
        "3 to 6 m": middle,
        "too far away": far,
        "close minus 3 to 6 m": close - middle,
        "close minus too far away": close - far,
    }
    rows = []
    for check, value in values.items():
        low, high = np.quantile(value[1:], MIDDLE_95)
        estimate = {"n": len(passes), "effect": value[0], "low": low, "high": high}
        rows.append(
            {"controls": labels["controls"], "check": check, "league": labels["league"]} | estimate
        )
    return rows


def _cutoffs(
    model: DistanceModel,
    passes: pd.DataFrame,
    curve: np.ndarray,
    draws: np.ndarray,
    generator: np.random.Generator,
) -> pd.DataFrame:
    """The best single cut-off, and which shape best predicts matches left out of the fit."""
    ones, short = np.ones(len(passes)), model.short
    gap, flight = (passes[column].to_numpy(float) for column in ("gap", "flight"))
    few = draws[: CUTOFF_DRAWS + 1]
    errors = [
        model.products(np.column_stack([ones, short <= cutoff])).solve(few)[1] for cutoff in CUTOFFS
    ]
    best = CUTOFFS[np.argmin(errors, axis=0)]
    low, high = np.quantile(best[1:], MIDDLE_95)
    rows = [{"best_cutoff": best[0], "low": low, "high": high}]

    shapes = {
        "no going term": np.empty((len(passes), 0)),
        "the same at every distance": ones,
        "straight line": np.column_stack([ones, short]),
        "step at 3 m": np.column_stack([ones, short <= CLOSE]),
        "step at 6 m": np.column_stack([ones, short <= REACH]),
        "curve": curve,
        "distance and travel time apart": np.column_stack([ones, gap, flight, gap * flight]),
        "distance alone": np.column_stack([ones, gap]),
        "travel time alone": np.column_stack([ones, flight]),
    }
    for speed in (3, 4, 6):
        shapes[f"straight line, {speed} m/s"] = np.column_stack([ones, gap - speed * flight])
    fold = generator.permutation(draws.shape[1]) % FOLDS
    left_out = (fold == np.arange(FOLDS)[:, None]).astype(
        float
    )  # one row per fold, one column per match
    for shape, basis in shapes.items():
        products = model.products(basis.reshape(len(passes), -1))
        coefficients = products.solve(1 - left_out)[0]
        error = products.squared_error(left_out, coefficients).sum()
        rows.append({"shape": shape, "error_per_pass": error / len(passes)})
    table = pd.DataFrame(rows)
    nothing = table.loc[table["shape"] == "no going term", "error_per_pass"].iloc[0]
    table["better_than_no_going_%"] = 100 * (1 - table["error_per_pass"] / nothing)
    return table


def _support(every: pd.DataFrame) -> None:
    """How many held and went at each distance, where each league has at least 20 of both."""
    league = np.where(every["split"] == WSL_TEST, "WSL", "NWSL")
    middle = np.floor(every["short"]) + 0.5
    counts = every.assign(league=league, short=middle).groupby(["league", "short", "go"]).size()
    counts = counts.unstack(fill_value=0).rename(columns={False: "held", True: "went"})
    save(counts[counts.min(axis=1) >= 20].reset_index(), "support")


def run_time(sample: Sample) -> None:
    """Part B2: when the gap opens, for defenders who could get close and for those who couldn't."""
    short = sample.reach["short"]
    groups = {
        "close, 3 m or less": sample.reach[short <= CLOSE],
        "3 to 6 m": sample.reach[short > CLOSE],
        "too far away": sample.far,
    }
    rows = []
    for check, passes in groups.items():
        passes = test_matches(passes)
        for seconds in range(1, 11):
            timed = passes.assign(by=passes["cross_s"] <= seconds)
            hold_rate = 100 * timed.loc[~timed["go"], "by"].mean()
            labels = {"seconds": seconds, "hold_rate": hold_rate}
            rows += by_league(check, timed, "by", labels=labels)
    table = pd.DataFrame(rows)
    save(table, "time")
    both = table[table["league"] == "Both"]
    columns = zip(both["effect"], both["low"], both["high"], both["hold_rate"])
    cells = [
        as_text(*estimate) + ("" if np.isnan(rate) else f" of {rate:.0f}")
        for *estimate, rate in columns
    ]
    print(
        both.assign(cell=cells).pivot(index="seconds", columns="check", values="cell").to_string()
    )
