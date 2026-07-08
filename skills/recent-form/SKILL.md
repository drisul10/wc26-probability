---
name: recent-form
description: Compute recent form for all 48 WC26 teams — win rate and overperformance vs FIFA ranking expectation over the competitive matches among each team's last 25 internationals. Use when the user asks for recent form, the "last 25 competitive matches" rating parameter, or current over/underperformance data for world cup probability work.
---

# WC26 Recent Form Fetcher (last 25 internationals)

Feeds the "recent form" parameter of the wc26-winner-probability rating. For each qualified team: take its last 25 completed internationals, keep the competitive ones (friendlies excluded, typically ~17-21 remain), and score each result against the expectation implied by FIFA ranking points:

```
expected = 1 / (1 + 10^(-(own_points - opp_points) / 600))   # FIFA's own update formula
actual   = 1 (win) / 0.5 (draw) / 0 (loss)
overperformance = mean(actual - expected)
win_rate = wins / competitive matches
```

Positive overperformance = currently outplaying their ranking (hot streak), negative = underplaying it. Beating a minnow as a favorite scores ≈ 0, so confederation bias is neutralized and the parameter stays complementary to FIFA points rather than redundant.

## Usage

Run the bundled script:

```bash
python3 skills/recent-form/scripts/fetch_recent_form.py            # print JSON to stdout
python3 skills/recent-form/scripts/fetch_recent_form.py -o data/recent_form.json
```

No dependencies beyond the Python standard library. Three fetches total (~5 MB).

## Data sources

- Matches: `https://raw.githubusercontent.com/martj42/international_results/master/results.csv` — open dataset of all internationals since 1872, updated through the current window. Chosen over ESPN's per-team schedule API, whose `soccer/all` feed silently omits qualifiers for smaller nations (Curaçao came back with only 4 friendlies).
- Opponent strength: FIFA live rankings (same endpoint as the fifa-rankings skill).
- The 48 qualified teams: FIFA standing endpoint (same as the fifa-group-standings skill).

## Output format

JSON array of 48 teams sorted by name, FIFA team names:

```json
[
  {
    "team": "Spain",
    "fifa_points": 1874.71,
    "matches": 21,
    "w": 16,
    "d": 5,
    "l": 0,
    "win_rate": 0.7619,
    "overperformance": 0.1527,
    "skipped": []
  }
]
```

`matches` counts only the competitive matches inside the 25-match window. `skipped` lists opponents excluded because they have no FIFA ranking (non-FIFA Concacaf members like Saint Martin, Sint Maarten, Guadeloupe) — a warning is also printed to stderr.

## Notes

- Scores in the dataset are after extra time, so penalty-shootout matches count as draws (the agreed rule, consistent with espn-wc-history).
- Unplayed fixtures (scores `NA`) are excluded, so the window always ends at the most recent completed match.
- Dataset names are mapped to FIFA names via a table in the script (South Korea → Korea Republic, Turkey → Türkiye, North Korea → Korea DPR, Gambia → The Gambia, etc.). New unmapped opponents show up in `skipped` warnings — extend `DATASET_TO_FIFA` when that happens.
- Sanity-checked: Spain 21 competitive, 16W 5D 0L, +0.15 overperformance; surprise qualifiers (Jordan, Norway, Uzbekistan) top the overperformance list; Belgium, Qatar, and Brazil are the biggest underperformers — all consistent with the real-world narrative.
