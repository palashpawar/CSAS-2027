"""Read SkillCorner tracking: who plays for which team, and where everyone is at chosen frames."""

import gzip
import json
import re
from collections.abc import Collection, Iterator
from functools import lru_cache
from pathlib import Path
from typing import TextIO

import numpy as np

from .config import RAW

FRAME_NUMBER = re.compile(r'\s*\{\s*"frame":\s*(\d+)')
CHUNK_CHARACTERS = 1 << 20


def tracking_file(match_id: int) -> Path | None:
    """The match's tracking file, plain or gzipped, or None."""
    for name in ("tracking.jsonl", "tracking.jsonl.gz"):
        path = RAW / str(match_id) / name
        if path.exists():
            return path
    return None


@lru_cache(maxsize=8)
def match_players(match_id: int) -> list[dict]:
    """The players listed in match.json."""
    sheet = json.loads((RAW / str(match_id) / "match.json").read_text(encoding="utf-8"))
    return sheet.get("players", [])


def player_teams(match_id: int) -> dict[int, int]:
    """Player id -> team id."""
    return {player["id"]: player["team_id"] for player in match_players(match_id)}


def goalkeepers(match_id: int) -> set[int]:
    """The ids of both teams' goalkeepers."""
    return {
        player["id"]
        for player in match_players(match_id)
        if (player.get("player_role") or {}).get("acronym") == "GK"
    }


def read_frames(path: Path, wanted: Collection[int]) -> dict[int, dict]:
    """Frame number -> {"ball": (x, y), "players": {player id: (x, y)}, "on_camera": {player ids}}.

    Handles both layouts SkillCorner files come in: one frame per line, and an indented JSON array.
    Frames that aren't wanted are skipped before parsing, and the file is never in memory whole.
    """
    frames = {}
    open_file = gzip.open if str(path).endswith(".gz") else open
    with open_file(path, "rt", encoding="utf-8") as handle:
        is_array = handle.readline().strip() == "["
        handle.seek(0)
        for text in _array_items(handle) if is_array else handle:
            number = FRAME_NUMBER.match(text)
            if number and int(number[1]) not in wanted:
                continue
            record = json.loads(text)
            if record.get("frame") in wanted:
                frames[record["frame"]] = _positions(record)
    return frames


def _array_items(handle: TextIO) -> Iterator[str]:
    """The text of each frame in an indented array. Only a frame's own brace is indented by two."""
    rest = ""
    while chunk := handle.read(CHUNK_CHARACTERS):
        *items, rest = (rest + chunk).split("\n  }")
        for item in items:
            yield item[item.index("{") :] + "}"


def _positions(record: dict) -> dict:
    ball, players = record.get("ball_data") or {}, record.get("player_data", [])
    return {
        "ball": (ball.get("x"), ball.get("y")),
        "players": {p["player_id"]: (p["x"], p["y"]) for p in players if p.get("x") is not None},
        "on_camera": {p["player_id"] for p in players if p.get("is_detected")},
    }


def attack_sign(attacking_side: str) -> float:
    """Multiply raw coordinates by this so that the attack always goes towards +x."""
    return 1.0 if attacking_side == "left_to_right" else -1.0


def distance(points: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Meters from each (x, y) point to the target."""
    return np.hypot(*(points - target).T)


def outfield_defenders(
    moments: list[dict], team_id: int, teams: dict[int, int], keepers: set[int]
) -> list[int]:
    """Players of this team, goalkeeper left out, who are tracked before release, at release and at
    the touch. Each moment maps player ids to positions."""
    before, release, touch = moments
    return [
        player
        for player in release
        if teams.get(player) == team_id
        and player not in keepers
        and player in before
        and player in touch
    ]


def positions(moment: dict, players: list[int], sign: float) -> np.ndarray:
    """One (x, y) row per player, with the attack going towards +x."""
    return np.array([moment[player] for player in players]) * sign
