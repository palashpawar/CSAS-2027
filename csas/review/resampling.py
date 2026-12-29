"""Refit a regression on resampled matches without going back to the passes."""

import numpy as np
import pandas as pd
from scipy.linalg import orth

from ..effects import standardized

SAME_COLUMN = 1e-10  # columns closer than this to a combination of the others add nothing
SINGULAR = 1e-12  # the same for cross-products, which square the scale


def independent_columns(
    controls: pd.DataFrame, interact_with: np.ndarray | None = None
) -> np.ndarray:
    """An intercept and the controls, as independent columns that span the same space.

    Some controls are exact combinations of others (forward = aim_x - x_start). The effect of going
    is the same for any columns with the same span, and independent ones can be solved many at a
    time."""
    columns = standardized(controls).to_numpy(float)
    if interact_with is not None:
        scaled = (interact_with - interact_with.mean()) / interact_with.std()
        columns = np.column_stack([columns, columns * scaled[:, None]])
    independent = orth(np.column_stack([np.ones(len(columns)), columns]), rcond=SAME_COLUMN)
    return independent * np.sqrt(len(columns))  # values around 1, like the going columns


def match_draws(match_count: int, n_boot: int, generator: np.random.Generator) -> np.ndarray:
    """How often each match is drawn, one row per resample. The first row takes every match once."""
    chances = np.full(match_count, 1 / match_count)
    draws = generator.multinomial(match_count, chances, size=n_boot)
    return np.vstack([np.ones(match_count), draws])


class MatchProducts:
    """Each match's cross-products, so that a fit to any mix of matches is only a weighted sum."""

    def __init__(
        self, design: np.ndarray, outcomes: np.ndarray, matches: pd.Series, match_ids: np.ndarray
    ):
        """match_ids fixes which match each column of the weights belongs to."""
        outcomes = outcomes.reshape(len(design), -1)
        positions = matches.reset_index(drop=True).groupby(matches.to_numpy()).indices
        rows = [positions[match_id] for match_id in match_ids]
        self.design = np.array([design[r].T @ design[r] for r in rows])
        self.cross = np.array([design[r].T @ outcomes[r] for r in rows])
        self.outcomes = np.array([(outcomes[r] ** 2).sum(axis=0) for r in rows])

    def solve(self, weights: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Coefficients and squared error for each row of match weights. With a single outcome, both
        come without the outcome dimension."""
        design = np.tensordot(weights, self.design, 1)
        inverse = np.linalg.pinv(design, rcond=SINGULAR, hermitian=True)
        coefficients = inverse @ np.tensordot(weights, self.cross, 1)
        if coefficients.shape[2] == 1:
            coefficients = coefficients[:, :, 0]
        return coefficients, self.squared_error(weights, coefficients)

    def squared_error(self, weights: np.ndarray, coefficients: np.ndarray) -> np.ndarray:
        """How far these coefficients miss the outcomes of the weighted matches."""
        shape = (len(weights), self.cross.shape[1], -1)
        coefficients = coefficients.reshape(shape)
        cross = np.tensordot(weights, self.cross, 1)
        fitted = np.tensordot(weights, self.design, 1) @ coefficients
        error = weights @ self.outcomes + (coefficients * (fitted - 2 * cross)).sum(axis=1)
        return error[:, 0] if error.shape[1] == 1 else error
