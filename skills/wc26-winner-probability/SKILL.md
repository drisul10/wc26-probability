---
name: wc26-winner-probability
description: Simulate the FIFA World Cup 2026 with a power rating + logistic win probability + Monte Carlo model and output each team's probability of winning, reaching the final, semis, quarters, R16, and R32. Use when the user asks to predict the World Cup winner, compute tournament probabilities, or run/re-run the simulation with updated ratings.
---

# WC26 Winner Probability Simulator

Runs the full tournament (12 group round-robins → group ranking with tiebreaks → 8 best third-placed teams → 32-match knockout bracket) thousands of times with a seeded RNG and reports, per team, the fraction of simulations in which they won or reached each stage.

Architecture: **power rating + logistic (Elo/Bradley–Terry-style) win probability + Monte Carlo simulation**, with a Davidson-style draw adjustment for group games.

## Usage

```bash
# 1. Fetch the four rating parameters and the tournament structure:
python3 skills/fifa-rankings/scripts/fetch_rankings.py -o data/rankings.json
python3 skills/recent-form/scripts/fetch_recent_form.py -o data/recent_form.json
python3 skills/espn-wc-history/scripts/fetch_wc_history.py -o data/wc_history.json
python3 skills/squad-quality/scripts/fetch_squad_quality.py -o data/squad_quality.json
python3 skills/fifa-group-standings/scripts/fetch_group_standings.py -o data/groups.json
python3 skills/fifa-knockout-bracket/scripts/fetch_knockout_bracket.py -o data/bracket.json

# 2. Build the ratings:
python3 skills/wc26-winner-probability/scripts/build_ratings.py \
  --rankings data/rankings.json --form data/recent_form.json \
  --history data/wc_history.json --squads data/squad_quality.json \
  -o data/ratings.json

# 3. Simulate:
python3 skills/wc26-winner-probability/scripts/simulate_tournament.py \
  --ratings data/ratings.json --groups data/groups.json --bracket data/bracket.json \
  [-n 10000] [--seed 26] [--scale 40] [-o data/probabilities.json]
```

No dependencies beyond the Python standard library. A 10,000-iteration run takes a few seconds.

## Ratings input (the model's contract)

`--ratings` is a JSON array `[{"team": ..., "rating": ...}]` (or object `{team: rating}`; extra keys are ignored). Team names must match the FIFA feed names used by fifa-group-standings (e.g. "Korea Republic", "Türkiye", "Côte d'Ivoire"). The script fails loudly listing any group-stage team without a rating.

`build_ratings.py` produces this file from the four parameter skills:

1. Each parameter is min–max normalized to 0–100 across the 48 teams:
   - `fifa_points` — FIFA ranking **points** (not ordinal rank), from fifa-rankings
   - `recent_form` — overperformance vs ranking over the last 25 internationals, from recent-form
   - `wc_history` — `3w + 1d + 0.1gd` over the last 4 World Cups, from espn-wc-history (a small pedigree prior)
   - `squad_quality` — tier-weighted squad score, from squad-quality
2. Rating = weighted mean (weights are named constants in the script, equal in v1), keeping the 0–100 scale that the simulator's default `--scale 40` is calibrated against.
3. Hosts (USA, Mexico, Canada) get a flat `HOST_BONUS` of +10 (≈ a 64/36 edge over an equal-rated team; host advantage is part of the rating, not the engine).

The output includes a `params` breakdown per team for auditing. Any other rating source works too, as long as the scale is consistent — `--scale` is what gives gaps meaning.

## Match model

- `P(A beats B) = 1 / (1 + 10^(-(rating_A - rating_B) / scale))` — logistic in the rating gap. With the default `scale` 40: a 2-point gap ≈ 53/47, a 40-point gap ≈ 91/9.
- Group matches add a draw outcome: `p_draw = 0.5 * sqrt(p_A * p_B)` (≈25% for equal teams, shrinking as the gap grows); win/loss probabilities are scaled by `(1 - p_draw)`. Knockout matches are two-outcome (winning via extra time/penalties is folded into the logistic).
- Group ranking: points, then head-to-head points among tied teams, then random. The engine simulates outcomes (W/D/L), not scorelines, so goal-based tiebreakers don't exist in the model — a documented simplification.
- Best thirds: ranked across groups by points (random tiebreak), top 8 qualify; they are assigned to the bracket's `3XXXXX` slots by backtracking so every slot gets a third from an allowed group.

## Output format

All sections are counted from the same simulated runs, so they can never disagree with each other.

```json
{
  "parameters": { "iterations": 10000, "seed": 26, "scale": 40.0, "draw_factor": 0.5 },
  "teams": [
    {
      "team": "Spain", "group": "H", "rating": 87.97,
      "champion": 0.3187, "final": 0.4463, "semi_final": 0.613,
      "quarter_final": 0.711, "round_of_16": 0.86, "round_of_32": 0.9936
    }
  ],
  "groups": [
    {
      "group": "H",
      "table": [
        {
          "team": "Spain", "expected_points": 7.77,
          "p_first": 0.8075, "p_second": 0.1629, "p_third": 0.0232,
          "p_fourth": 0.0065, "p_third_qualified": 0.0232, "p_advance": 0.9936
        }
      ]
    }
  ],
  "bracket": [
    {
      "match": "M104", "round": "Final",
      "teams": [ { "team": "Spain", "p": 0.4463 }, { "team": "Argentina", "p": 0.2716 } ]
    }
  ],
  "chalk": {
    "groups": [ { "group": "A", "table": ["Mexico", "Korea Republic", "..."] } ],
    "bracket": [
      { "match": "M104", "round": "Final", "home": "Spain", "away": "Argentina",
        "winner": "Spain", "p_win": 0.6382 }
    ],
    "champion": "Spain"
  }
}
```

- `teams`: sorted by champion probability; `champion` sums to 1.0, `round_of_32` to 32; each stage column is the probability of *reaching* that stage.
- `groups`: probabilistic final table per group, sorted by expected points. `p_advance` = `p_first` + `p_second` + `p_third_qualified`.
- `bracket`: per knockout node, each team's probability of playing that match (sorted descending). The Final node's probabilities equal the `final` column in `teams` by construction.
- `chalk`: the deterministic favorite-always-advances playthrough — group tables ranked by rating, every knockout match won by the higher-rated team, annotated with that match's win probability. It is the most likely outcome of each *individual* step, useful as a "predicted bracket" display; it is NOT the tournament probabilities and the full path's joint probability is far below 1%.

## Notes

- Runs are reproducible: same ratings + seed + iterations + scale → identical output. Report the `parameters` block alongside any numbers.
- `--scale` is the model's main tuning dial (how decisive a rating gap is). Calibrate it so favorites' win rates look like historical upset rates; smaller = more deterministic, larger = more random.
- 10,000 iterations gives ~±1% noise on a 25% champion probability; use `-n 100000` for finer comparisons.
- Sanity-tested with ratings built from FIFA ranking points alone: Argentina/France/Spain came out 22–25% to win, in line with real-world odds. First full-pipeline run (all four parameters, 2026-06-11 data): Spain 31.9%, Argentina 13.8%, France/Netherlands/England ≈ 9.5%, hosts Mexico 5.4%.
