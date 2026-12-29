"""Read the per-match event files into tidy tables: player possessions and on-ball engagements."""

import json
import sys

import numpy as np
import pandas as pd

from .config import OBE_TYPE_IDS, OBE_TYPE_NAMES, PROCESSED, RAW

TRUE_FALSE = {
    "True": True,
    "False": False,
    "TRUE": True,
    "FALSE": False,
    "true": True,
    "false": False,
}


def _with_booleans(events: pd.DataFrame) -> pd.DataFrame:
    """Turns text columns that only hold true and false into real booleans."""
    for column in events.columns[events.dtypes == object]:
        values = set(events[column].dropna().unique()[:10])
        if values and values <= set(TRUE_FALSE):
            events[column] = events[column].map(TRUE_FALSE).astype("boolean")
    return events


def match_meta(match_id: int) -> dict:
    """Competition, date and both teams, from match.json."""
    path = RAW / str(match_id) / "match.json"
    if not path.exists():
        return {"match_id": match_id}
    sheet = json.loads(path.read_text(encoding="utf-8"))
    home, away = (sheet.get(side) or {} for side in ("home_team", "away_team"))
    edition, competition = (sheet.get(key) or {} for key in ("competition_edition", "competition"))
    return {
        "match_id": match_id,
        "competition": edition.get("name") or competition.get("name"),
        "date": sheet.get("date_time"),
        "home_team_id": home.get("id"),
        "away_team_id": away.get("id"),
        "home_team": home.get("short_name"),
        "away_team": away.get("short_name"),
    }


def load_match(match_id: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One match's (possessions, engagements)."""
    events = pd.read_csv(
        RAW / str(match_id) / "dynamic_events.csv", low_memory=False, encoding="utf-8"
    )
    events = _with_booleans(events)
    events["match_id"] = match_id
    is_possession = events["event_type"] == "player_possession"
    is_engagement = events["event_type_id"].isin(OBE_TYPE_IDS) | events["event_type"].isin(
        OBE_TYPE_NAMES
    )
    return events[is_possession].copy(), events[is_engagement].copy()


def build_tables(match_ids: list[int]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Writes pp (possessions), obe (engagements) and matches to data/processed and returns them.
    Matches without event data are left out."""
    has_events = [m for m in match_ids if (RAW / str(m) / "dynamic_events.csv").exists()]
    if not has_events:
        sys.exit("None of the matches has event data yet. Run scripts/01_download.py again.")
    possessions, engagements = zip(*(load_match(match_id) for match_id in has_events))
    possessions = pd.concat(possessions, ignore_index=True).copy()  # copy undoes fragmentation
    engagements = pd.concat(engagements, ignore_index=True)
    matches = pd.DataFrame([match_meta(match_id) for match_id in has_events])

    teams = matches[["match_id", "home_team_id", "away_team_id", "competition"]]
    possessions = possessions.merge(teams, on="match_id", how="left")
    home, away = possessions.pop("home_team_id"), possessions.pop("away_team_id")
    possessions["def_team_id"] = np.where(possessions["team_id"] == home, away, home)

    possessions.to_parquet(PROCESSED / "pp.parquet")
    engagements.to_parquet(PROCESSED / "obe.parquet")
    matches.to_parquet(PROCESSED / "matches.parquet")
    return possessions, engagements, matches
