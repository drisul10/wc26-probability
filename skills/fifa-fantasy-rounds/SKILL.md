---
name: fifa-fantasy-rounds
description: Fetch the FIFA Fantasy (play.fifa.com) World Cup 2026 rounds feed and output it as JSON with all keys converted to snake_case — 8 fantasy gameweeks (group matchdays 1-3, R32, R16, QF, SF, third place + final), each with its matches including venue, kickoff, squads, live scores, and goalscorers/assists. Use when the user asks for fixtures by gameweek, fantasy rounds, live scores, or goalscorer data for world cup probability work.
---

# FIFA Fantasy Rounds Fetcher

Fetches the FIFA Fantasy rounds feed (fixtures grouped by gameweek, doubling as a live score/goalscorer feed during matches) and emits it with every key converted from camelCase to snake_case. No fields are dropped.

## Usage

Run the bundled script:

```bash
python3 skills/fifa-fantasy-rounds/scripts/fetch_fantasy_rounds.py            # print JSON to stdout
python3 skills/fifa-fantasy-rounds/scripts/fetch_fantasy_rounds.py -o data/fantasy_rounds.json
```

No dependencies beyond the Python standard library.

## Data source

`GET https://play.fifa.com/json/fantasy/rounds.json`

JSON array of 8 rounds (fantasy gameweeks): rounds 1-3 = group matchdays 1-3 (24 matches each), 4 = Round of 32, 5 = Round of 16, 6 = Quarter-finals, 7 = Semi-finals, 8 = third-place play-off + Final. Matches live in each round's `tournaments` array.

## Output format

Same structure as the API, all keys snake_cased:

```json
[
  {
    "id": 1,
    "status": "scheduled",
    "start_date": "2026-06-11T20:00:00+01:00",
    "end_date": "2026-06-18T05:00:00+01:00",
    "tournaments": [
      {
        "id": 1,
        "period": "pre_match",
        "minutes": 0,
        "extra_minutes": 0,
        "venue_name": "Estadio Banorte",
        "venue_city": "Mexico City",
        "venue_name_translation_key": null,
        "venue_city_translation_key": null,
        "venue_id": 1,
        "date": "2026-06-11T20:00:00+01:00",
        "status": "scheduled",
        "is_suspended": false,
        "home_squad_id": 28,
        "away_squad_id": 40,
        "home_squad_name": "Mexico",
        "away_squad_name": "South Africa",
        "home_squad_abbr": "MEX",
        "away_squad_abbr": "RSA",
        "home_score": null,
        "home_penalty_score": null,
        "home_goal_scorers_assists": null,
        "away_score": null,
        "away_penalty_score": null,
        "away_goal_scorers_assists": null
      }
    ]
  }
]
```

Keys are converted mechanically (camelCase → snake_case), so any field the API adds later comes through automatically.

## Notes

- Timestamps are UTC+1, not UTC.
- Knockout rounds (4-8) have empty `tournaments` arrays until teams qualify; round/match `status` and score fields update live during the tournament.
- Match `id` is sequential by kickoff (1-72 for the group stage) and does NOT match FIFA's official `MatchNumber` from api.fifa.com (e.g. fantasy id 5 = official Match 8). `squad_id` is also fantasy-specific, not FIFA's team id — join to api.fifa.com data on team name/abbreviation + date instead.
- The script sends a browser-like `User-Agent` and fails loudly (non-zero exit) if the feed is empty.
