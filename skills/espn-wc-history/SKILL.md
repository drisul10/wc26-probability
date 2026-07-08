---
name: espn-wc-history
description: Fetch the last 4 World Cups' results (2010, 2014, 2018, 2022) for all 48 WC26 teams from ESPN's soccer API — per-edition and total W/D/L, goals for/against, goal difference. Use when the user asks for historical World Cup records, the "wins in the last 4 World Cups" rating parameter, or past tournament performance data.
---

# ESPN World Cup History Fetcher (2010-2022)

Fetches every WC26 team's matches in the last four World Cup editions and computes per-edition and total records. Feeds the "wins in the last 4 World Cups" parameter of the wc26-winner-probability rating.

## Usage

Run the bundled script:

```bash
python3 skills/espn-wc-history/scripts/fetch_wc_history.py            # print JSON to stdout
python3 skills/espn-wc-history/scripts/fetch_wc_history.py -o data/wc_history.json
```

No dependencies beyond the Python standard library. Makes 1 + 48×4 = 193 requests (12 in parallel); a run takes ~10-20 seconds.

## Data source

- Team ids: `GET https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/teams?limit=300` — returns exactly the 48 qualified teams with their ESPN ids (e.g. Spain = 164)
- Results: `GET https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/teams/{id}/schedule?season={2010|2014|2018|2022}` — the JSON behind espn.com's team results pages

## Output format

JSON array of 48 teams sorted by name, using FIFA team names so it joins directly with the fifa-* skills:

```json
[
  {
    "team": "Spain",
    "espn_id": "164",
    "world_cups": {
      "2010": { "played": 7, "w": 6, "d": 0, "l": 1, "gf": 8, "ga": 2, "gd": 6 },
      "2014": { "played": 3, "w": 1, "d": 0, "l": 2, "gf": 4, "ga": 7, "gd": -3 },
      "2018": { "played": 4, "w": 1, "d": 3, "l": 0, "gf": 7, "ga": 6, "gd": 1 },
      "2022": { "played": 4, "w": 1, "d": 2, "l": 1, "gf": 9, "ga": 3, "gd": 6 }
    },
    "total": { "played": 18, "w": 9, "d": 5, "l": 4, "gf": 28, "ga": 18, "gd": 10 }
  }
]
```

Editions a team did not play (e.g. Canada 2010-2018) are all-zero records — no participation, no points.

## Notes

- Scores are after extra time, so penalty-shootout matches count as draws for both teams (the agreed rule; matches standard FIFA statistics).
- ESPN names are mapped to FIFA names via an explicit table in the script: Bosnia-Herzegovina → Bosnia and Herzegovina, Cape Verde → Cabo Verde, Iran → IR Iran, Ivory Coast → Côte d'Ivoire, South Korea → Korea Republic, United States → USA.
- For editions a team did not play, ESPN returns a schema stub that is not valid JSON; the script treats a 200 response that fails to parse as non-participation (HTTP errors still fail loudly).
- Spot-verified: Spain 2010 (6W 1L, 8-2, champions), Argentina total 23 played / 14W 4D 5L with 2014+2022 shootout games as draws, Canada only present in 2022.
