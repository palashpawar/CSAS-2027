"""Download matches with the SkillCorner client.

The login comes from SKILLCORNER_USERNAME and SKILLCORNER_PASSWORD, which config.py loads from .env.
Nothing here prints event or tracking content, only ids, names and counts.
"""

import json
import sys
import time
from collections.abc import Callable
from os import environ
from pathlib import Path

from skillcorner.client import SkillcornerClient

from .config import RAW
from .tracking import tracking_file

# (connect, read) seconds. Read is the longest silence allowed mid-download, not the total time: the
# server can take minutes to prepare a tracking file. Without a timeout a stalled request never
# ends.
TIMEOUT = (15, 300)
TRACKING_URL = "https://skillcorner.com/api/match/{match_id}/tracking/"
CHUNK_BYTES = 1 << 20
NOT_AVAILABLE = (403, 404)  # not released, or not for this account: retrying won't help


def client() -> SkillcornerClient:
    """A logged-in client whose requests can't hang forever."""
    if not (environ.get("SKILLCORNER_USERNAME") and environ.get("SKILLCORNER_PASSWORD")):
        sys.exit("No SkillCorner login. Copy .env.example to .env and fill in both lines.")
    skillcorner = SkillcornerClient()
    request = skillcorner.session.request

    def request_with_timeout(*args, **kwargs):
        kwargs.setdefault("timeout", TIMEOUT)
        return request(*args, **kwargs)

    skillcorner.session.request = request_with_timeout
    # The client logs in on its own first request, which streaming goes around.
    skillcorner._ensure_authenticated()
    return skillcorner


def competition_editions(skillcorner: SkillcornerClient) -> list[dict]:
    """Competition editions this account can open."""
    return skillcorner.get_competition_editions(params={"user": "true"})


def matches(skillcorner: SkillcornerClient, edition_id: int) -> list[dict]:
    """The matches of one competition edition."""
    return skillcorner.get_matches(params={"competition_edition": edition_id})


def download_match(
    skillcorner: SkillcornerClient, match_id: int, tracking: bool = False, attempts: int = 3
) -> dict[str, str]:
    """Download one match's sheet and events, and its tracking if asked and if it has events.

    Returns what happened to each file. Files already here are skipped.
    """
    folder = RAW / str(match_id)
    folder.mkdir(parents=True, exist_ok=True)

    def save_sheet(path: Path) -> None:
        sheet = skillcorner.get_match(match_id=match_id)
        path.write_text(json.dumps(sheet), encoding="utf-8")

    def save_events(path: Path) -> None:
        skillcorner.save_dynamic_events(
            match_id=match_id, filepath=str(path), params={"file_format": "csv"}
        )

    status = {
        "match.json": _download(folder / "match.json", save_sheet, attempts),
        "dynamic_events.csv": _download(folder / "dynamic_events.csv", save_events, attempts),
    }
    if tracking and tracking_file(match_id):
        status["tracking"] = "cached"
    elif tracking and not (folder / "dynamic_events.csv").exists():
        status["tracking"] = "skipped (no events)"
    elif tracking:
        status["tracking"] = _download(
            folder / "tracking.jsonl",
            lambda path: _stream_tracking(skillcorner, match_id, path),
            attempts,
        )
    return status


def _download(path: Path, save: Callable[[Path], None], attempts: int) -> str:
    """Save to a .part file and rename it when complete, so half a file never counts as
    downloaded."""
    if path.exists() and path.stat().st_size > 0:
        return "cached"
    unfinished = path.with_name(path.name + ".part")
    for attempt in range(attempts):
        unfinished.unlink(missing_ok=True)  # the client refuses to overwrite
        try:
            save(unfinished)
            unfinished.replace(path)
            return "ok"
        except Exception as error:  # network trouble, too many requests, server errors
            unfinished.unlink(missing_ok=True)
            code = getattr(getattr(error, "response", None), "status_code", None)
            if code in NOT_AVAILABLE:
                return f"not available ({code})"
            result = f"error: {type(error).__name__}" + (f" {code}" if code else "")
            time.sleep(3 * 2**attempt)
    return result


def _stream_tracking(skillcorner: SkillcornerClient, match_id: int, path: Path) -> None:
    """Write the raw file to disk as it arrives. The client's own method holds all of it in
    memory."""
    response = skillcorner.session.get(
        TRACKING_URL.format(match_id=match_id),
        stream=True,
        params={"file_format": "jsonl", "data_version": 3},
    )
    response.raise_for_status()
    with open(path, "wb") as file:
        for chunk in response.iter_content(CHUNK_BYTES):
            file.write(chunk)
    size = path.stat().st_size
    if size != int(response.headers.get("Content-Length", size)):
        raise OSError("tracking download ended early")
