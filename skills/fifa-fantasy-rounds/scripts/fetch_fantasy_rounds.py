#!/usr/bin/env python3
"""Fetch the FIFA Fantasy (play.fifa.com) World Cup 2026 rounds feed with all keys in snake_case.

Output: JSON array of 8 rounds (fantasy gameweeks), each with id, status,
start_date, end_date and a tournaments array of matches. Every key from the
API is preserved, converted from camelCase to snake_case (e.g.
homeSquadName -> home_squad_name, venueNameTranslationKey ->
venue_name_translation_key).

Usage:
  python3 fetch_fantasy_rounds.py            # print to stdout
  python3 fetch_fantasy_rounds.py -o out.json
"""

import argparse
import json
import re
import sys
import urllib.request

API_URL = "https://play.fifa.com/json/fantasy/rounds.json"

CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def snake_case(key):
    return CAMEL_BOUNDARY.sub("_", key).lower()


def snake_case_keys(value):
    if isinstance(value, dict):
        return {snake_case(k): snake_case_keys(v) for k, v in value.items()}
    if isinstance(value, list):
        return [snake_case_keys(v) for v in value]
    return value


def fetch():
    req = urllib.request.Request(API_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)

    if not data:
        raise ValueError("API returned no rounds")

    return snake_case_keys(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", help="write JSON to this file instead of stdout")
    args = parser.parse_args()

    rounds = fetch()
    out = json.dumps(rounds, indent=2, ensure_ascii=False)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(out + "\n")
        print(f"Wrote {len(rounds)} rounds to {args.output}", file=sys.stderr)
    else:
        print(out)


if __name__ == "__main__":
    main()
