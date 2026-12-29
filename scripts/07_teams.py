"""Which teams hold when they could go? Descriptive, on every measured match, in reach only.

A team's go rate is compared with what an average defender in its league does in the same
situations. It is only worth showing if it repeats: a team's rate in a random half of its matches
should predict its rate in the other half.

Usage: .venv/bin/python scripts/07_teams.py   (after 06)
Writes outputs/tables/go_teams.csv and go_reliability.csv (team summaries only).
"""

import numpy as np
import pandas as pd

import _path  # noqa: F401

from csas import measure
from csas.config import PROCESSED, TABLES
from csas.decisions import decisions, in_reach
from csas.effects import match_bootstrap_means, planned_controls, standardized

HALVES = 500


def add_over_expected(passes: pd.DataFrame) -> pd.DataFrame:
    """`over`: percentage points above the go rate expected in the same situation."""
    controls = np.column_stack([np.ones(len(passes)), standardized(planned_controls(passes))])
    went = 100 * passes["go"].to_numpy(float)
    expected = controls @ np.linalg.lstsq(controls, went, rcond=None)[0]
    return passes.assign(over=went - expected)


def team_rates(passes: pd.DataFrame) -> pd.DataFrame:
    """One row per defending team."""
    teams = match_bootstrap_means(passes, "over", "def_team_id")
    teams = teams.rename(columns={"mean": "go_over_expected", "se_match": "se"})
    held = passes[~passes["go"]].groupby("def_team_id")
    teams["go_rate"] = 100 * passes.groupby("def_team_id")["go"].mean()
    teams["held_in_reach_per_match"] = held.size() / teams["n_matches"]
    teams["of_which_played_through"] = held["through"].sum() / teams["n_matches"]
    return teams.reset_index()


def split_half(passes: pd.DataFrame, generator: np.random.Generator) -> float:
    """The correlation between team rates in two random halves of the matches, averaged."""
    by_match = (
        passes.groupby(["def_team_id", "match_id"])["over"].agg(["sum", "size"]).reset_index()
    )
    by_team = by_match.groupby("def_team_id")["match_id"]
    correlations = []
    for _ in range(HALVES):
        first = by_team.transform(lambda ids: generator.permutation(len(ids)) < len(ids) / 2)
        totals = [
            by_match[half].groupby("def_team_id")[["sum", "size"]].sum() for half in (first, ~first)
        ]
        rates = [total["sum"] / total["size"] for total in totals]
        correlations.append(np.corrcoef(*rates)[0, 1])
    return np.mean(correlations)


def main() -> None:
    reach = in_reach(decisions(measure.load(measure.PASSES))).reset_index(drop=True)
    names = pd.read_parquet(PROCESSED / "pp.parquet", columns=["team_id", "team_shortname"])
    names = names.groupby("team_id")["team_shortname"].first()

    generator = np.random.default_rng(0)
    teams, reliability = [], []
    for league, passes in reach.groupby("competition"):
        passes = add_over_expected(passes)
        teams.append(team_rates(passes).assign(league=league))
        half = split_half(passes, generator)
        full = 2 * half / (1 + half)  # Spearman-Brown: from half the matches to all of them
        row = {"league": league, "split_half_r": half, "full_season_reliability": full}
        reliability.append(row)

    teams, reliability = pd.concat(teams), pd.DataFrame(reliability)
    teams.insert(0, "team", teams["def_team_id"].map(names))
    teams = teams.drop(columns="def_team_id").sort_values(["league", "go_over_expected"])
    teams.to_csv(TABLES / "go_teams.csv", index=False)
    reliability.to_csv(TABLES / "go_reliability.csv", index=False)
    print(teams.round(2).to_string(index=False))
    print(reliability.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
