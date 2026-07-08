#!/usr/bin/env python3
"""Build the WC26 team ratings from the four parameter skills' outputs.

Each parameter is min-max normalized to 0-100 across the 48 teams, the
rating is the weighted mean (0-100 scale, matching the simulator's default
--scale calibration), and hosts get a flat bonus:

  param 1  fifa-rankings     FIFA ranking points
  param 2  recent-form       overperformance vs ranking, last 25 internationals
  param 3  espn-wc-history   3*w + 1*d + 0.1*gd over the last 4 World Cups
  param 4  squad-quality     tier-weighted squad score

Output: JSON array [{"team", "rating", "params": {...}}] sorted by rating,
ready for simulate_tournament.py --ratings.

Usage:
  python3 build_ratings.py --rankings r.json --form f.json \
      --history h.json --squads s.json [-o ratings.json]
"""

import argparse
import json
import sys

# Per-parameter weights (v1: equal). Tune here, not inline.
WEIGHT_FIFA_POINTS = 1.0
WEIGHT_RECENT_FORM = 1.0
WEIGHT_WC_HISTORY = 1.0
WEIGHT_SQUAD_QUALITY = 1.0

# WC-history score: wins dominate, draws count, goal difference breaks ties.
HISTORY_DRAW_WEIGHT = 1.0 / 3.0
HISTORY_GD_WEIGHT = 0.1 / 3.0

# Flat rating bonus for host nations (documented home advantage; ~0.25 of
# the simulator's default scale, i.e. a ~64/36 edge over an equal team).
HOST_BONUS = 10.0
HOSTS = ("USA", "Mexico", "Canada")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def min_max(values):
    lo, hi = min(values.values()), max(values.values())
    if lo == hi:
        raise ValueError("Cannot normalize a constant parameter")
    return {team: 100.0 * (v - lo) / (hi - lo) for team, v in values.items()}


def build(rankings_path, form_path, history_path, squads_path):
    form = {e["team"]: e["overperformance"] for e in load(form_path)}
    history = {
        e["team"]: (
            e["total"]["w"]
            + HISTORY_DRAW_WEIGHT * e["total"]["d"]
            + HISTORY_GD_WEIGHT * e["total"]["gd"]
        )
        for e in load(history_path)
    }
    squads = {e["team"]: e["score"] for e in load(squads_path)}
    teams = set(form)
    fifa_points = {
        e["name"]: e["points"] for e in load(rankings_path) if e["name"] in teams
    }

    for label, param in (
        ("fifa-rankings", fifa_points),
        ("espn-wc-history", history),
        ("squad-quality", squads),
    ):
        missing = sorted(teams - set(param)) + sorted(set(param) - teams)
        if missing:
            raise ValueError(f"{label}: team mismatch: {', '.join(missing)}")

    normalized = {
        "fifa_points": min_max(fifa_points),
        "recent_form": min_max(form),
        "wc_history": min_max(history),
        "squad_quality": min_max(squads),
    }
    weights = {
        "fifa_points": WEIGHT_FIFA_POINTS,
        "recent_form": WEIGHT_RECENT_FORM,
        "wc_history": WEIGHT_WC_HISTORY,
        "squad_quality": WEIGHT_SQUAD_QUALITY,
    }
    total_weight = sum(weights.values())

    ratings = []
    for team in sorted(teams):
        params = {key: round(normalized[key][team], 2) for key in normalized}
        rating = (
            sum(weights[key] * normalized[key][team] for key in normalized)
            / total_weight
        )
        if team in HOSTS:
            rating += HOST_BONUS
            params["host_bonus"] = HOST_BONUS
        ratings.append({"team": team, "rating": round(rating, 2), "params": params})

    ratings.sort(key=lambda r: -r["rating"])
    return ratings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rankings", required=True, help="fifa-rankings output JSON")
    parser.add_argument("--form", required=True, help="recent-form output JSON")
    parser.add_argument("--history", required=True, help="espn-wc-history output JSON")
    parser.add_argument("--squads", required=True, help="squad-quality output JSON")
    parser.add_argument("-o", "--output", help="write JSON to this file instead of stdout")
    args = parser.parse_args()

    ratings = build(args.rankings, args.form, args.history, args.squads)
    out = json.dumps(ratings, indent=2, ensure_ascii=False)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(out + "\n")
        print(f"Wrote {len(ratings)} team ratings to {args.output}", file=sys.stderr)
    else:
        print(out)


if __name__ == "__main__":
    main()
