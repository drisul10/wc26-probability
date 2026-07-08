#!/usr/bin/env python3
"""Simulate the World Cup 2026 with Monte Carlo and output winner probabilities.

Algorithm: power rating + logistic win probability + Monte Carlo.
  - Per match, P(A beats B) = 1 / (1 + 10^(-(rating_a - rating_b) / scale)).
  - Group matches add a draw outcome: p_draw = draw_factor * sqrt(p_a * p_b)
    (~25% for equal teams), win/loss probabilities scaled by (1 - p_draw).
  - The full tournament (12 groups -> 8 best thirds -> 32-match bracket) is
    played n times with a seeded RNG; probabilities are occurrence fractions.

Inputs (JSON files produced by the sibling skills):
  --ratings  array [{"team": ..., "rating": ...}] or object {team: rating}
  --groups   fifa-group-standings output (group composition)
  --bracket  fifa-knockout-bracket output (linked knockout structure)

Output (all sections counted from the same runs, so they always agree):
  parameters  iterations / seed / scale / draw_factor
  teams       per team: champion / final / semi_final / quarter_final /
              round_of_16 / round_of_32 reach probabilities
  groups      per group: probabilistic final table (expected points,
              p_first..p_fourth, p_third_qualified, p_advance)
  bracket     per knockout match node: each team's probability of playing it
  chalk       deterministic favorite-always-advances playthrough, each match
              annotated with the favorite's win probability

Usage:
  python3 simulate_tournament.py --ratings r.json --groups g.json --bracket b.json
  python3 simulate_tournament.py ... -n 10000 --seed 26 --scale 40 -o out.json
"""

import argparse
import itertools
import json
import math
import random
import re
import sys

DEFAULT_ITERATIONS = 10_000
DEFAULT_SEED = 26
DEFAULT_SCALE = 40.0
DRAW_FACTOR = 0.5  # draw probability for equal teams = 0.5 * sqrt(0.25) = 25%

THIRD_PLACE_SLOT = re.compile(r"^3([A-L]+)$")
DIRECT_SLOT = re.compile(r"^([12])([A-L])$")
MATCH_REF = re.compile(r"^(W|RU)(\d+)$")

STAGE_KEYS = {
    "Round of 32": "round_of_32",
    "Round of 16": "round_of_16",
    "Quarter-final": "quarter_final",
    "Semi-final": "semi_final",
    "Final": "final",
}


def win_probability(rating_a, rating_b, scale):
    return 1.0 / (1.0 + 10 ** (-(rating_a - rating_b) / scale))


def play_group_match(team_a, team_b, ratings, scale, rng):
    """Return team_a, team_b, or None (draw)."""
    p_a = win_probability(ratings[team_a], ratings[team_b], scale)
    p_b = 1.0 - p_a
    p_draw = DRAW_FACTOR * math.sqrt(p_a * p_b)
    roll = rng.random()
    if roll < p_a * (1.0 - p_draw):
        return team_a
    if roll < (p_a + p_b) * (1.0 - p_draw):
        return team_b
    return None


def play_knockout_match(team_a, team_b, ratings, scale, rng):
    p_a = win_probability(ratings[team_a], ratings[team_b], scale)
    return team_a if rng.random() < p_a else team_b


def simulate_group(teams, ratings, scale, rng):
    """Round-robin a group; return teams ranked 1-4 and their points."""
    points = {t: 0 for t in teams}
    head_to_head = {}
    for a, b in itertools.combinations(teams, 2):
        winner = play_group_match(a, b, ratings, scale, rng)
        head_to_head[frozenset((a, b))] = winner
        if winner is None:
            points[a] += 1
            points[b] += 1
        else:
            points[winner] += 3

    def break_ties(cluster):
        # Simplified FIFA tiebreak: head-to-head points among the tied
        # teams, then random (we simulate outcomes, not scorelines, so
        # goal-based criteria are unavailable).
        if len(cluster) == 1:
            return cluster
        sub_points = {t: 0 for t in cluster}
        for a, b in itertools.combinations(cluster, 2):
            winner = head_to_head[frozenset((a, b))]
            if winner is None:
                sub_points[a] += 1
                sub_points[b] += 1
            elif winner in sub_points:
                sub_points[winner] += 3
        return sorted(cluster, key=lambda t: (-sub_points[t], rng.random()))

    ranked = []
    for _, cluster in itertools.groupby(
        sorted(teams, key=lambda t: -points[t]), key=lambda t: points[t]
    ):
        ranked.extend(break_ties(list(cluster)))
    return ranked, points


def collect_third_slots(bracket):
    slots = []
    for match in bracket:
        for side in ("home", "away"):
            ref = THIRD_PLACE_SLOT.match(match[side]["placeholder"])
            if ref:
                slots.append(((match["match"], side), ref.group(1)))
    return slots


def assign_third_places(slots, qualified):
    """Match qualified third-place group letters to 3XXXXX slots (backtracking)."""

    def backtrack(i, used):
        if i == len(slots):
            return {}
        slot_id, allowed = slots[i]
        for letter in allowed:
            if letter in qualified and letter not in used:
                rest = backtrack(i + 1, used | {letter})
                if rest is not None:
                    rest[slot_id] = qualified[letter]
                    return rest
        return None

    assignment = backtrack(0, set())
    if assignment is None:
        raise ValueError("No valid third-place allocation for this simulation")
    return assignment


def resolve_slot(match, side, first, second, third_assignment, winners, losers):
    placeholder = match[side]["placeholder"]
    ref = DIRECT_SLOT.match(placeholder)
    if ref:
        source = first if ref.group(1) == "1" else second
        return source[ref.group(2)]
    if THIRD_PLACE_SLOT.match(placeholder):
        return third_assignment[(match["match"], side)]
    ref = MATCH_REF.match(placeholder)
    source = winners if ref.group(1) == "W" else losers
    return source[f"M{ref.group(2)}"]


def simulate_tournament(groups, bracket, ratings, scale, rng):
    """Play one full tournament; return a result record."""
    first = {}
    second = {}
    thirds = []
    group_tables = {}
    for letter, teams in groups.items():
        ranked, points = simulate_group(teams, ratings, scale, rng)
        group_tables[letter] = (ranked, points)
        first[letter] = ranked[0]
        second[letter] = ranked[1]
        thirds.append((letter, ranked[2], points[ranked[2]]))

    thirds.sort(key=lambda item: (-item[2], rng.random()))
    qualified = {letter: team for letter, team, _ in thirds[:8]}
    third_assignment = assign_third_places(collect_third_slots(bracket), qualified)

    winners = {}
    losers = {}
    reached = {key: set() for key in STAGE_KEYS.values()}
    match_teams = {}
    champion = None

    for match in bracket:
        team_a = resolve_slot(match, "home", first, second, third_assignment, winners, losers)
        team_b = resolve_slot(match, "away", first, second, third_assignment, winners, losers)
        winner = play_knockout_match(team_a, team_b, ratings, scale, rng)
        winners[match["match"]] = winner
        losers[match["match"]] = team_b if winner == team_a else team_a
        match_teams[match["match"]] = (team_a, team_b)

        stage = STAGE_KEYS.get(match["round"])
        if stage:
            reached[stage].update((team_a, team_b))
        if match["round"] == "Final":
            champion = winner

    return {
        "champion": champion,
        "reached": reached,
        "group_tables": group_tables,
        "qualified_thirds": set(qualified.values()),
        "match_teams": match_teams,
    }


def chalk_playthrough(groups, bracket, ratings, scale):
    """Deterministic favorite-always-advances outcome, annotated with the
    favorite's win probability per knockout match. The single most likely
    outcome of each step - NOT the tournament probabilities."""
    first = {}
    second = {}
    thirds = []
    chalk_groups = []
    for letter in sorted(groups):
        ranked = sorted(groups[letter], key=lambda t: -ratings[t])
        chalk_groups.append({"group": letter, "table": ranked})
        first[letter] = ranked[0]
        second[letter] = ranked[1]
        thirds.append((letter, ranked[2]))

    thirds.sort(key=lambda item: -ratings[item[1]])
    qualified = {letter: team for letter, team in thirds[:8]}
    third_assignment = assign_third_places(collect_third_slots(bracket), qualified)

    winners = {}
    losers = {}
    matches = []
    for match in bracket:
        team_a = resolve_slot(match, "home", first, second, third_assignment, winners, losers)
        team_b = resolve_slot(match, "away", first, second, third_assignment, winners, losers)
        winner = team_a if ratings[team_a] >= ratings[team_b] else team_b
        loser = team_b if winner == team_a else team_a
        winners[match["match"]] = winner
        losers[match["match"]] = loser
        matches.append(
            {
                "match": match["match"],
                "round": match["round"],
                "home": team_a,
                "away": team_b,
                "winner": winner,
                "p_win": round(win_probability(ratings[winner], ratings[loser], scale), 4),
            }
        )

    return {
        "groups": chalk_groups,
        "bracket": matches,
        "champion": matches[-1]["winner"],
    }


def load_ratings(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        return {team: float(rating) for team, rating in data.items()}
    return {entry["team"]: float(entry["rating"]) for entry in data}


def load_groups(path):
    with open(path, encoding="utf-8") as f:
        entries = json.load(f)
    groups = {}
    for entry in entries:
        letter = entry["group"].replace("Group ", "")
        groups.setdefault(letter, []).append(entry["team"])
    return groups


def run(args):
    ratings = load_ratings(args.ratings)
    groups = load_groups(args.groups)
    with open(args.bracket, encoding="utf-8") as f:
        bracket = sorted(json.load(f), key=lambda m: int(m["match"][1:]))

    group_of = {
        team: letter for letter, teams in groups.items() for team in teams
    }
    missing = sorted(set(group_of) - set(ratings))
    if missing:
        raise ValueError(f"Teams without a rating: {', '.join(missing)}")

    rng = random.Random(args.seed)
    n = args.iterations
    counts = {
        team: {"champion": 0, **{key: 0 for key in STAGE_KEYS.values()}}
        for team in group_of
    }
    group_stats = {
        team: {"points": 0, "positions": [0, 0, 0, 0], "third_qualified": 0}
        for team in group_of
    }
    node_counts = {match["match"]: {} for match in bracket}

    for _ in range(n):
        result = simulate_tournament(groups, bracket, ratings, args.scale, rng)
        counts[result["champion"]]["champion"] += 1
        for stage, teams in result["reached"].items():
            for team in teams:
                counts[team][stage] += 1
        for ranked, points in result["group_tables"].values():
            for position, team in enumerate(ranked):
                group_stats[team]["positions"][position] += 1
                group_stats[team]["points"] += points[team]
        for team in result["qualified_thirds"]:
            group_stats[team]["third_qualified"] += 1
        for label, pair in result["match_teams"].items():
            for team in pair:
                node_counts[label][team] = node_counts[label].get(team, 0) + 1

    teams = [
        {
            "team": team,
            "group": group_of[team],
            "rating": ratings[team],
            "champion": counts[team]["champion"] / n,
            "final": counts[team]["final"] / n,
            "semi_final": counts[team]["semi_final"] / n,
            "quarter_final": counts[team]["quarter_final"] / n,
            "round_of_16": counts[team]["round_of_16"] / n,
            "round_of_32": counts[team]["round_of_32"] / n,
        }
        for team in group_of
    ]
    teams.sort(key=lambda t: (-t["champion"], -t["final"], -t["rating"]))

    groups_out = []
    for letter in sorted(groups):
        table = []
        for team in groups[letter]:
            stats = group_stats[team]
            p1, p2, p3, p4 = (stats["positions"][i] / n for i in range(4))
            p3q = stats["third_qualified"] / n
            table.append(
                {
                    "team": team,
                    "expected_points": round(stats["points"] / n, 2),
                    "p_first": round(p1, 4),
                    "p_second": round(p2, 4),
                    "p_third": round(p3, 4),
                    "p_fourth": round(p4, 4),
                    "p_third_qualified": round(p3q, 4),
                    "p_advance": round(p1 + p2 + p3q, 4),
                }
            )
        table.sort(key=lambda e: -e["expected_points"])
        groups_out.append({"group": letter, "table": table})

    bracket_out = [
        {
            "match": match["match"],
            "round": match["round"],
            "teams": [
                {"team": team, "p": round(count / n, 4)}
                for team, count in sorted(
                    node_counts[match["match"]].items(), key=lambda kv: -kv[1]
                )
            ],
        }
        for match in bracket
    ]

    return {
        "parameters": {
            "iterations": n,
            "seed": args.seed,
            "scale": args.scale,
            "draw_factor": DRAW_FACTOR,
        },
        "teams": teams,
        "groups": groups_out,
        "bracket": bracket_out,
        "chalk": chalk_playthrough(groups, bracket, ratings, args.scale),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ratings", required=True, help="team ratings JSON")
    parser.add_argument("--groups", required=True, help="fifa-group-standings output JSON")
    parser.add_argument("--bracket", required=True, help="fifa-knockout-bracket output JSON")
    parser.add_argument("-n", "--iterations", type=int, default=DEFAULT_ITERATIONS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--scale", type=float, default=DEFAULT_SCALE,
                        help="rating gap giving a ~91%% favorite (logistic D)")
    parser.add_argument("-o", "--output", help="write JSON to this file instead of stdout")
    args = parser.parse_args()

    result = run(args)
    out = json.dumps(result, indent=2, ensure_ascii=False)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(out + "\n")
        print(
            f"Simulated {args.iterations} tournaments "
            f"(seed {args.seed}, scale {args.scale}) -> {args.output}",
            file=sys.stderr,
        )
    else:
        print(out)


if __name__ == "__main__":
    main()
