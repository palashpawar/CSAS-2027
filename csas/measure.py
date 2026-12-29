"""Measure every pass of the given matches, and refuse to reuse a saved table after the code behind
it has changed."""

import hashlib
import sys
from pathlib import Path

import pandas as pd
from joblib import Parallel, delayed

from . import approach, config, details, outcomes, routes, tracking

PASSES = config.PROCESSED / "passes.parquet"
DETAILS = config.PROCESSED / "details.parquet"
_PASSES_CODE = (approach, config, outcomes, tracking)
_CODE = {PASSES: _PASSES_CODE, DETAILS: (*_PASSES_CODE, details, routes)}
_MADE_BY = {PASSES: "scripts/06_go_hold.py", DETAILS: "scripts/11_details.py"}


def fingerprint(path: Path) -> str:
    """A hash of the code that makes this table."""
    files = [Path(module.__file__) for module in _CODE[path]] + [Path(__file__)]
    return hashlib.sha256(b"".join(file.read_bytes() for file in files)).hexdigest()[:12]


def save(table: pd.DataFrame, path: Path) -> None:
    """Write the table with its fingerprint. An interrupted write never leaves half a table
    behind."""
    table.attrs["made_by"] = fingerprint(path)
    unfinished = path.with_suffix(".part")
    table.to_parquet(unfinished)
    unfinished.replace(path)


def load(path: Path, needed: bool = True) -> pd.DataFrame | None:
    """The saved table. If it's missing or older than the code: stop, or return None when it isn't
    needed."""
    table = pd.read_parquet(path) if path.exists() else None
    if table is not None and table.attrs.get("made_by") == fingerprint(path):
        return table
    if needed:
        sys.exit(f"{path.name} is missing or older than the code. Run {_MADE_BY[path]} first.")
    return None


def measure_match(possessions: pd.DataFrame) -> pd.DataFrame:
    """One match, from possessions and tracking to one row per completed pass."""
    match_id = possessions["match_id"].iloc[0]
    passes = approach.completed_passes(possessions)
    before_release = passes["release"] - approach.BEFORE_FRAMES
    wanted = {*before_release, *passes["release"], *passes["touch"]}
    for start, end in zip(possessions["frame_start"], possessions["frame_end"]):
        wanted.update(range(start, end + 1))
    frames = tracking.read_frames(tracking.tracking_file(match_id), wanted)
    decisions = approach.approaches(passes, match_id, frames)
    passes = passes.merge(decisions, on=["match_id", "event_id"])
    return outcomes.outcomes(passes, possessions, outcomes.control(possessions, frames))


def measure_passes(possessions: pd.DataFrame, match_ids: list[int]) -> pd.DataFrame:
    """Every completed pass of these matches."""
    return _each_match(measure_match, possessions, match_ids)


def measure_details(passes: pd.DataFrame) -> pd.DataFrame:
    """The review's extra measurements, one row for each of these passes."""
    measured = _each_match(details.match_details, passes, passes["match_id"].unique())
    if len(measured) != len(passes):
        raise ValueError(f"{len(passes)} passes went in and {len(measured)} came out")
    return measured


def _each_match(function, table: pd.DataFrame, match_ids) -> pd.DataFrame:
    by_match = dict(list(table.groupby("match_id")))
    jobs = (delayed(function)(by_match[match_id]) for match_id in match_ids)
    return pd.concat(Parallel(n_jobs=config.WORKERS)(jobs), ignore_index=True)
