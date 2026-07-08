#!/usr/bin/env python3
"""Fetch the FIFA World Cup 2026 group-stage standings and print them as simplified JSON.

Output: JSON array of objects with keys
  group, team, rank, p, w, d, l, gf, ga, gd, pts

Usage:
  python3 fetch_group_standings.py            # print to stdout
  python3 fetch_group_standings.py -o out.json
"""

import argparse
import json
import sys
import urllib.request

API_URL = (
    "https://api.fifa.com/api/v3/calendar/17/285023/289273/standing"
    "?language=en&count=200"
)


def en_description(localized):
    items = localized or []
    for item in items:
        if item.get("Locale", "").startswith("en"):
            return item.get("Description")
    return items[0].get("Description") if items else None


def fetch():
    req = urllib.request.Request(API_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)

    results = data.get("Results") or []
    if not results:
        raise ValueError("API returned no standing entries")

    standings = [
        {
            "group": en_description(e.get("Group")),
            "team": en_description((e.get("Team") or {}).get("Name")),
            "rank": e.get("Position"),
            "p": e.get("Played"),
            "w": e.get("Won"),
            "d": e.get("Drawn"),
            "l": e.get("Lost"),
            "gf": e.get("For"),
            "ga": e.get("Against"),
            "gd": e.get("GoalsDiference"),
            "pts": e.get("Points"),
        }
        for e in results
    ]
    standings.sort(key=lambda s: (s["group"], s["rank"]))
    return standings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", help="write JSON to this file instead of stdout")
    args = parser.parse_args()

    standings = fetch()
    out = json.dumps(standings, indent=2, ensure_ascii=False)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(out + "\n")
        print(f"Wrote {len(standings)} standing entries to {args.output}", file=sys.stderr)
    else:
        print(out)


if __name__ == "__main__":
    main()
