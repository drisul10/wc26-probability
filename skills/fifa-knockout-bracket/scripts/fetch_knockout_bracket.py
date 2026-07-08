#!/usr/bin/env python3
"""Fetch the FIFA World Cup 2026 knockout matches (Round of 32 to Final) as linked bracket JSON.

Output: JSON array sorted by match number, one object per match with keys
  round, match, date, time, home, away, winner_to, loser_to

  home/away: {placeholder, from_match} — from_match is the "M##" the slot's
  team comes from (W## winner / RU## loser placeholders), null for group-stage
  qualifiers like "1E" or "3ABCDF".
  winner_to / loser_to: the "M##" this match's winner/loser advances to,
  null at the end of a path. Dates and times are UTC.

Usage:
  python3 fetch_knockout_bracket.py            # print to stdout
  python3 fetch_knockout_bracket.py -o out.json
"""

import argparse
import json
import re
import sys
import urllib.request

API_URL = (
    "https://api.fifa.com/api/v3/calendar/matches"
    "?language=en&count=100&idSeason=285023&from=2026-06-28"
)

PLACEHOLDER_REF = re.compile(r"^(W|RU)(\d+)$")


def en_description(localized):
    items = localized or []
    for item in items:
        if item.get("Locale", "").startswith("en"):
            return item.get("Description")
    return items[0].get("Description") if items else None


def slot(placeholder):
    ref = PLACEHOLDER_REF.match(placeholder or "")
    return {
        "placeholder": placeholder,
        "from_match": f"M{ref.group(2)}" if ref else None,
    }


def fetch():
    req = urllib.request.Request(API_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)

    results = data.get("Results") or []
    knockout = [
        e for e in results
        if en_description(e.get("StageName")) != "First Stage"
    ]
    if not knockout:
        raise ValueError("API returned no knockout matches")

    knockout.sort(key=lambda e: e["MatchNumber"])

    # W## sends the winner of M## here, RU## sends the loser
    winner_to = {}
    loser_to = {}
    for e in knockout:
        label = f"M{e['MatchNumber']}"
        for placeholder in (e.get("PlaceHolderA"), e.get("PlaceHolderB")):
            ref = PLACEHOLDER_REF.match(placeholder or "")
            if ref:
                target = winner_to if ref.group(1) == "W" else loser_to
                target[f"M{ref.group(2)}"] = label

    matches = []
    for e in knockout:
        label = f"M{e['MatchNumber']}"
        date, _, time = (e.get("Date") or "").partition("T")
        matches.append(
            {
                "round": en_description(e.get("StageName")),
                "match": label,
                "date": date,
                "time": time.rstrip("Z")[:5],
                "home": slot(e.get("PlaceHolderA")),
                "away": slot(e.get("PlaceHolderB")),
                "winner_to": winner_to.get(label),
                "loser_to": loser_to.get(label),
            }
        )
    return matches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", help="write JSON to this file instead of stdout")
    args = parser.parse_args()

    matches = fetch()
    out = json.dumps(matches, indent=2, ensure_ascii=False)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(out + "\n")
        print(f"Wrote {len(matches)} knockout matches to {args.output}", file=sys.stderr)
    else:
        print(out)


if __name__ == "__main__":
    main()
