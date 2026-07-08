#!/usr/bin/env python3
"""Fetch the last 4 World Cups' results (2010-2022) for all 48 WC26 teams from ESPN.

For each qualified team, fetches its FIFA World Cup matches in the 2010, 2014,
2018, and 2022 editions and computes W/D/L and goal records. Scores are after
extra time, so penalty-shootout matches count as draws. Teams that did not
participate in an edition get an all-zero record for it (no points).

Output: JSON array of 48 team objects (FIFA team names, snake_case keys):
  team, espn_id, world_cups: {"2010": {played, w, d, l, gf, ga, gd}, ...},
  total: {played, w, d, l, gf, ga, gd}

Usage:
  python3 fetch_wc_history.py            # print to stdout
  python3 fetch_wc_history.py -o out.json
"""

import argparse
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

TEAMS_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/teams"
    "?limit=300"
)
SCHEDULE_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/teams"
    "/{team_id}/schedule?season={season}"
)
SEASONS = ("2010", "2014", "2018", "2022")

# ESPN displayName -> FIFA team name (as used by the fifa-* skills)
ESPN_TO_FIFA = {
    "Bosnia-Herzegovina": "Bosnia and Herzegovina",
    "Cape Verde": "Cabo Verde",
    "Iran": "IR Iran",
    "Ivory Coast": "Côte d'Ivoire",
    "South Korea": "Korea Republic",
    "United States": "USA",
}


def fetch_body(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def fetch_teams():
    data = json.loads(fetch_body(TEAMS_URL))
    teams = [
        entry["team"] for entry in data["sports"][0]["leagues"][0]["teams"]
    ]
    if not teams:
        raise ValueError("ESPN returned no teams")
    return teams


def fetch_events(team_id, season):
    # For editions a team did not play in, ESPN returns a schema stub that
    # is not valid JSON: treat parse failure as non-participation.
    body = fetch_body(SCHEDULE_URL.format(team_id=team_id, season=season))
    try:
        data = json.loads(body)
    except ValueError:
        return []
    return data.get("events") or []


def season_record(events, team_id):
    record = {"played": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "gd": 0}
    for event in events:
        competitors = event["competitions"][0]["competitors"]
        own = next(c for c in competitors if c["team"]["id"] == team_id)
        opp = next(c for c in competitors if c["team"]["id"] != team_id)
        own_goals = int(own["score"]["value"])
        opp_goals = int(opp["score"]["value"])
        record["played"] += 1
        record["gf"] += own_goals
        record["ga"] += opp_goals
        if own_goals > opp_goals:
            record["w"] += 1
        elif own_goals < opp_goals:
            record["l"] += 1
        else:
            record["d"] += 1
    record["gd"] = record["gf"] - record["ga"]
    return record


def fetch():
    teams = fetch_teams()

    jobs = [(team, season) for team in teams for season in SEASONS]
    with ThreadPoolExecutor(max_workers=12) as pool:
        records = list(
            pool.map(
                lambda job: season_record(
                    fetch_events(job[0]["id"], job[1]), job[0]["id"]
                ),
                jobs,
            )
        )

    by_team = {}
    for (team, season), record in zip(jobs, records):
        name = ESPN_TO_FIFA.get(team["displayName"], team["displayName"])
        entry = by_team.setdefault(
            name, {"team": name, "espn_id": team["id"], "world_cups": {}}
        )
        entry["world_cups"][season] = record

    results = []
    for entry in sorted(by_team.values(), key=lambda e: e["team"]):
        totals = {key: 0 for key in ("played", "w", "d", "l", "gf", "ga", "gd")}
        for record in entry["world_cups"].values():
            for key in totals:
                totals[key] += record[key]
        entry["total"] = totals
        results.append(entry)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", help="write JSON to this file instead of stdout")
    args = parser.parse_args()

    teams = fetch()
    out = json.dumps(teams, indent=2, ensure_ascii=False)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(out + "\n")
        matches = sum(t["total"]["played"] for t in teams) // 2
        print(
            f"Wrote {len(teams)} teams ({matches} distinct matches counted) "
            f"to {args.output}",
            file=sys.stderr,
        )
    else:
        print(out)


if __name__ == "__main__":
    main()
