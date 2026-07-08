#!/usr/bin/env python3
"""Fetch recent form (overperformance vs FIFA ranking) for all 48 WC26 teams.

For each qualified team, takes its last 25 completed internationals from the
open international-results dataset (martj42/international_results), keeps the
competitive ones (tournament != "Friendly"), and scores each against
expectation from FIFA ranking points:

  expected = 1 / (1 + 10^(-(own_points - opp_points) / 600))   # FIFA's formula
  actual   = 1 / 0.5 / 0 for win / draw / loss (scores are after extra
             time, so shootout matches count as draws)
  overperformance = mean(actual - expected)

Positive = currently outplaying their ranking, negative = underplaying it.

Output: JSON array of 48 team objects (FIFA team names, snake_case keys):
  team, fifa_points, matches, w, d, l, win_rate, overperformance,
  skipped (opponents without a FIFA ranking entry, excluded from the stats)

Usage:
  python3 fetch_recent_form.py            # print to stdout
  python3 fetch_recent_form.py -o out.json
"""

import argparse
import csv
import io
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

RESULTS_URL = (
    "https://raw.githubusercontent.com/martj42/international_results"
    "/master/results.csv"
)
RANKINGS_URL = (
    "https://api.fifa.com/api/v3/fifarankings/rankings/live"
    "?gender=1&sportType=0&language=en"
)
STANDING_URL = (
    "https://api.fifa.com/api/v3/calendar/17/285023/289273/standing"
    "?language=en&count=200"
)

WINDOW = 25
FRIENDLY = "Friendly"
FIFA_ELO_SCALE = 600.0

# Dataset team name -> FIFA name (covers the 48 teams and opponents that
# appear in their last-25 windows under a different name than FIFA uses).
DATASET_TO_FIFA = {
    "Cape Verde": "Cabo Verde",
    "DR Congo": "Congo DR",
    "Czech Republic": "Czechia",
    "Ivory Coast": "Côte d'Ivoire",
    "Iran": "IR Iran",
    "South Korea": "Korea Republic",
    "Turkey": "Türkiye",
    "United States": "USA",
    "China": "China PR",
    "Hong Kong": "Hong Kong, China",
    "Taiwan": "Chinese Taipei",
    "Kyrgyzstan": "Kyrgyz Republic",
    "Brunei": "Brunei Darussalam",
    "Macau": "Macao",
    "Saint Kitts and Nevis": "St Kitts and Nevis",
    "Saint Lucia": "St Lucia",
    "Saint Vincent and the Grenadines": "St Vincent and the Grenadines",
    "North Korea": "Korea DPR",
    "Gambia": "The Gambia",
}
FIFA_TO_DATASET = {fifa: ds for ds, fifa in DATASET_TO_FIFA.items()}


def fetch_url(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8")


def fetch_rankings_points():
    results = json.loads(fetch_url(RANKINGS_URL)).get("Results") or []
    if not results:
        raise ValueError("FIFA rankings API returned no entries")
    points = {}
    for entry in results:
        for name in entry.get("TeamName") or []:
            if name.get("Locale", "").startswith("en"):
                points[name["Description"]] = entry["TotalPoints"]
    return points


def fetch_wc26_teams():
    results = json.loads(fetch_url(STANDING_URL)).get("Results") or []
    if not results:
        raise ValueError("FIFA standing API returned no entries")
    teams = []
    for entry in results:
        for name in (entry.get("Team") or {}).get("Name") or []:
            if name.get("Locale", "").startswith("en"):
                teams.append(name["Description"])
    return sorted(set(teams))


def fetch_completed_results():
    rows = csv.DictReader(io.StringIO(fetch_url(RESULTS_URL)))
    matches = [r for r in rows if r["home_score"] != "NA" and r["away_score"] != "NA"]
    if not matches:
        raise ValueError("Results dataset is empty")
    matches.sort(key=lambda r: r["date"])
    return matches


def expected_score(own_points, opp_points):
    return 1.0 / (1.0 + 10 ** (-(own_points - opp_points) / FIFA_ELO_SCALE))


def team_form(fifa_team, matches_by_team, points):
    dataset_name = FIFA_TO_DATASET.get(fifa_team, fifa_team)
    window = matches_by_team.get(dataset_name) or []
    if not window:
        raise ValueError(f"No matches in dataset for {fifa_team} ({dataset_name})")
    window = window[-WINDOW:]
    own_points = points[fifa_team]

    record = {"matches": 0, "w": 0, "d": 0, "l": 0}
    overperformance_sum = 0.0
    skipped = []
    for row in window:
        if row["tournament"] == FRIENDLY:
            continue
        home = row["home_team"] == dataset_name
        own_goals = int(row["home_score"] if home else row["away_score"])
        opp_goals = int(row["away_score"] if home else row["home_score"])
        opp_name = DATASET_TO_FIFA.get(
            row["away_team"] if home else row["home_team"],
            row["away_team"] if home else row["home_team"],
        )
        if opp_name not in points:
            skipped.append(opp_name)
            continue

        if own_goals > opp_goals:
            actual = 1.0
            record["w"] += 1
        elif own_goals < opp_goals:
            actual = 0.0
            record["l"] += 1
        else:
            actual = 0.5
            record["d"] += 1
        record["matches"] += 1
        overperformance_sum += actual - expected_score(own_points, points[opp_name])

    if record["matches"] == 0:
        raise ValueError(f"No competitive matches in window for {fifa_team}")

    return {
        "team": fifa_team,
        "fifa_points": own_points,
        **record,
        "win_rate": round(record["w"] / record["matches"], 4),
        "overperformance": round(overperformance_sum / record["matches"], 4),
        "skipped": skipped,
    }


def fetch():
    with ThreadPoolExecutor(max_workers=3) as pool:
        points_f = pool.submit(fetch_rankings_points)
        teams_f = pool.submit(fetch_wc26_teams)
        results_f = pool.submit(fetch_completed_results)
    points = points_f.result()
    teams = teams_f.result()
    completed = results_f.result()

    missing = sorted(t for t in teams if t not in points)
    if missing:
        raise ValueError(f"WC26 teams not in FIFA rankings: {', '.join(missing)}")

    matches_by_team = {}
    for row in completed:
        matches_by_team.setdefault(row["home_team"], []).append(row)
        matches_by_team.setdefault(row["away_team"], []).append(row)

    results = [team_form(team, matches_by_team, points) for team in teams]
    for result in results:
        if result["skipped"]:
            print(
                f"warning: {result['team']}: skipped opponents without FIFA "
                f"ranking: {', '.join(result['skipped'])}",
                file=sys.stderr,
            )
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
        print(f"Wrote {len(teams)} teams to {args.output}", file=sys.stderr)
    else:
        print(out)


if __name__ == "__main__":
    main()
