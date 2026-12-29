"""List the competition editions this account can open and how many matches each has.

Usage: .venv/bin/python scripts/00_list_editions.py
       .venv/bin/python scripts/00_list_editions.py --search "Super League" WSL
Searches every edition with --search. Prints ids and names only. Step 01 needs the ids for NWSL 2025 and FAWSL 2024/25.
"""

import argparse

import _path  # noqa: F401

from csas import api


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--search", nargs="+", metavar="TEXT", help="parts of the name, any case")
    searched = parser.parse_args().search

    client = api.client()
    if searched:
        editions = [
            edition
            for edition in client.get_competition_editions()
            if any(text.lower() in (edition.get("name") or "").lower() for text in searched)
        ]
    else:
        editions = api.competition_editions(client)
    for edition in editions:
        try:
            size = f"{len(api.matches(client, edition['id']))} matches"
        except Exception as error:  # the search also finds editions this account can't open
            size = f"no access: {type(error).__name__}"
        print(f"{edition['id']:>6}  {edition.get('name')}  ({size})")


if __name__ == "__main__":
    main()
