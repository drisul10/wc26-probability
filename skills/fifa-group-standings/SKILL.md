---
name: fifa-group-standings
description: Fetch the FIFA World Cup 2026 group-stage standings from the official FIFA calendar API and output them as simplified JSON (group, team, rank, p, w, d, l, gf, ga, gd, pts). Use when the user asks for World Cup group standings, group tables, or group-stage data for world cup probability work.
---

# FIFA World Cup 2026 Group Standings Fetcher

Fetches the group-stage standings for all 12 groups (48 teams) and emits a simplified JSON array.

## Usage

Run the bundled script:

```bash
python3 skills/fifa-group-standings/scripts/fetch_group_standings.py            # print JSON to stdout
python3 skills/fifa-group-standings/scripts/fetch_group_standings.py -o data/group_standings.json
```

No dependencies beyond the Python standard library.

## Data source

`GET https://api.fifa.com/api/v3/calendar/17/285023/289273/standing?language=en&count=200`

- Path segments: `17` = competition (FIFA World Cup), `285023` = season (2026), `289273` = stage (group stage)
- Standing entries are in the top-level `Results` array, one per team

## Output format

JSON array sorted by group then rank, one object per team:

```json
[
  {
    "group": "Group A",
    "team": "Mexico",
    "rank": 1,
    "p": 0,
    "w": 0,
    "d": 0,
    "l": 0,
    "gf": 0,
    "ga": 0,
    "gd": 0,
    "pts": 0
  }
]
```

Field mapping from the API: `Group[].Description` (en locale) → `group`, `Team.Name[].Description` (en locale) → `team`, `Position` → `rank`, `Played` → `p`, `Won` → `w`, `Drawn` → `d`, `Lost` → `l`, `For` → `gf`, `Against` → `ga`, `GoalsDiference` → `gd` (sic, the API misspells it), `Points` → `pts`.

## Notes

- The script sends a browser-like `User-Agent`; FIFA's API may reject default Python agents.
- The script fails loudly (non-zero exit) if `Results` is empty — don't silently treat that as an empty standing.
- Before the tournament starts, all stats are zero and `rank` reflects draw order only.
