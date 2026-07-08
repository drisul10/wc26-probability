#!/usr/bin/env python3
"""Fetch the full FIFA men's world ranking and print it as simplified JSON.

Output: JSON array of objects with keys
  rank, points, prev_rank, short_name, confederation_name, name

Usage:
  python3 fetch_rankings.py            # print to stdout
  python3 fetch_rankings.py -o out.json
"""

import argparse
import json
import sys
import urllib.request

API_URL = (
    "https://api.fifa.com/api/v3/fifarankings/rankings/live"
    "?gender=1&sportType=0&language=en"
)


def team_name(entry):
    names = entry.get("TeamName") or []
    for n in names:
        if n.get("Locale", "").startswith("en"):
            return n.get("Description")
    return names[0].get("Description") if names else None


def fetch():
    req = urllib.request.Request(API_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)

    results = data.get("Results") or []
    if not results:
        raise ValueError("API returned no ranking entries")

    teams = [
        {
            "rank": e.get("Rank"),
            "points": e.get("TotalPoints"),
            "prev_rank": e.get("PrevRank"),
            "short_name": e.get("IdCountry"),
            "confederation_name": e.get("ConfederationName"),
            "name": team_name(e),
        }
        for e in results
    ]
    teams.sort(key=lambda t: t["rank"])
    return teams


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", help="write JSON to this file instead of stdout")
    args = parser.parse_args()

    teams = fetch()
    out = json.dumps(teams, indent=2, ensure_ascii=False)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(out + "\n")
        print(f"Wrote {len(teams)} teams to {args.output}", file=sys.stderr)
    else:
        print(out)


if __name__ == "__main__":
    main()
