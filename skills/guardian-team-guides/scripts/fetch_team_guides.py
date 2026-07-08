#!/usr/bin/env python3
"""Fetch the Guardian's World Cup 2026 team guides with each team's full squad.

Fetches the master Teams sheet, then every team's own spreadsheet (in
parallel), and nests the squad under each team as "players". All fields are
kept, with keys converted to snake_case (Team -> team, FIFA_ranking ->
fifa_ranking, "photo done?" -> photo_done, "date of birth" -> date_of_birth);
the long "special player? ..." column becomes special_player, and the sheets'
unnamed empty column is kept under the "" key.

Output: JSON array of 48 team objects, each with a "players" array appended.

Usage:
  python3 fetch_team_guides.py            # print to stdout
  python3 fetch_team_guides.py -o out.json
"""

import argparse
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

TEAMS_DOC_ID = "1_ZAfmUkTZ4BvDgvhEGaEruakfu4aWIIjjzXaMAiT1yc"
DOCSDATA_URL = "https://interactive.guim.co.uk/docsdata/{doc_id}.json"

KEY_OVERRIDES = {
    "special player? (eg. key player, promising talent, etc) OPTIONAL": "special_player",
}

CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
NON_ALNUM = re.compile(r"[^a-z0-9]+")


def snake_case(key):
    if key in KEY_OVERRIDES:
        return KEY_OVERRIDES[key]
    key = CAMEL_BOUNDARY.sub("_", key)
    return NON_ALNUM.sub("_", key.lower()).strip("_")


def snake_case_keys(value):
    if isinstance(value, dict):
        return {snake_case(k): snake_case_keys(v) for k, v in value.items()}
    if isinstance(value, list):
        return [snake_case_keys(v) for v in value]
    return value


def fetch_doc(doc_id):
    url = DOCSDATA_URL.format(doc_id=doc_id)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fetch_players(team):
    doc_id = team.get("spreadsheet")
    if not doc_id:
        raise ValueError(f"Team {team.get('Team')!r} has no spreadsheet id")
    players = fetch_doc(doc_id).get("sheets", {}).get("Players") or []
    if not players:
        raise ValueError(f"Empty Players sheet for team {team.get('Team')!r}")
    return players


def fetch():
    teams = fetch_doc(TEAMS_DOC_ID).get("sheets", {}).get("Teams") or []
    if not teams:
        raise ValueError("Teams sheet is empty")

    with ThreadPoolExecutor(max_workers=8) as pool:
        squads = list(pool.map(fetch_players, teams))

    return snake_case_keys(
        [{**team, "players": players} for team, players in zip(teams, squads)]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", help="write JSON to this file instead of stdout")
    args = parser.parse_args()

    teams = fetch()
    out = json.dumps(teams, indent=2, ensure_ascii=False)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(out + "\n")
        total_players = sum(len(t["players"]) for t in teams)
        print(
            f"Wrote {len(teams)} teams ({total_players} players) to {args.output}",
            file=sys.stderr,
        )
    else:
        print(out)


if __name__ == "__main__":
    main()
