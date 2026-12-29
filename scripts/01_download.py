"""Download match sheets and events, and optionally tracking, for the given competition editions.

Usage, for exactly what the report used (about 22 GB):
  .venv/bin/python scripts/01_download.py --editions 1093 892 --tracking --report

  --tracking     also download tracking, for matches that have events
  --report       only for the report's 255 matches
  --sample 50    only for 50 matches, balanced across teams and the season. This is how the planning
                 matches were first drawn. The draw depends on which matches are out, so use
                 --report to repeat the report
  --limit 5      stop after 5 matches, for a quick trial
Finished files are skipped, so an interrupted download continues where it stopped.
"""

import argparse
import json
import sys
from collections import Counter

import _path  # noqa: F401

from csas import api
from csas.config import RAW
from csas.matches import REPORT, balanced_sample, report_matches


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--editions", type=int, nargs="+", required=True, metavar="ID")
    parser.add_argument("--tracking", action="store_true", help="also download tracking")
    parser.add_argument("--limit", type=int, help="stop after this many matches")
    parser.add_argument("--seed", type=int, default=0, help="for --sample")
    which = parser.add_mutually_exclusive_group()
    which.add_argument(
        "--report", action="store_true", help="tracking for the report's matches only"
    )
    which.add_argument(
        "--sample", type=int, metavar="N", help="tracking for N balanced matches only"
    )
    arguments = parser.parse_args()
    if (arguments.report or arguments.sample) and not arguments.tracking:
        parser.error("--report and --sample choose which tracking to download, so add --tracking")
    return arguments


def choose_sample(client, match_ids: list[int], size: int, seed: int) -> list[int]:
    """A balanced sample. Its choice needs every match's sheet and events, so those come first."""
    for match_id in match_ids:
        api.download_match(client, match_id)
    sample = balanced_sample(match_ids, size, seed)
    per_team = Counter()
    for match_id in sample:
        sheet = json.loads((RAW / str(match_id) / "match.json").read_text(encoding="utf-8"))
        per_team.update([sheet["home_team"]["id"], sheet["away_team"]["id"]])
    fewest, most = min(per_team.values()), max(per_team.values())
    print(f"sample: {len(sample)} matches, {fewest}-{most} for each of {len(per_team)} teams")
    return sample


def main() -> None:
    arguments = parse_arguments()
    client = api.client()
    match_ids = []
    for edition in arguments.editions:
        found = [match["id"] for match in api.matches(client, edition)]
        hint = "" if found else "  <- check the id with 00_list_editions.py"
        print(f"edition {edition}: {len(found)} matches{hint}")
        match_ids += found
    # Always the full list, even with --limit, because step 02 reads it.
    (RAW / "match_ids.json").write_text(json.dumps(match_ids), encoding="utf-8")
    match_ids = match_ids[: arguments.limit]

    with_tracking = set(match_ids) if arguments.tracking else set()
    if arguments.report:
        planning, test = report_matches(match_ids)
        with_tracking = {*planning, *test}
        needed = len(REPORT["planning"]) + len(REPORT["test"])
        print(f"the report's matches in these editions: {len(with_tracking)} of {needed}")
    elif arguments.sample:
        sample = choose_sample(client, match_ids, arguments.sample, arguments.seed)
        with_tracking = set(sample)
        (RAW / "tracking_sample.json").write_text(json.dumps(sample), encoding="utf-8")

    failed = 0
    for number, match_id in enumerate(match_ids, 1):
        status = api.download_match(client, match_id, tracking=match_id in with_tracking)
        if arguments.report and match_id in with_tracking:  # the report needs every file of these
            failed += any(result not in ("ok", "cached") for result in status.values())
        else:
            failed += any(result.startswith("error") for result in status.values())
        results = ", ".join(f"{name}={result}" for name, result in status.items())
        print(f"[{number}/{len(match_ids)}] match {match_id}: {results}", flush=True)
    if failed:
        sys.exit(f"Matches with missing files: {failed}. Run the same command again to retry them.")
    print(f"done: {len(match_ids)} matches")


if __name__ == "__main__":
    main()
