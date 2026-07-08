---
name: fifa-rankings
description: Fetch the full FIFA men's football world ranking from the official FIFA live rankings API and output it as simplified JSON (rank, points, prev_rank, short_name, confederation_name, name). Use when the user asks for FIFA rankings, men's national team rankings, or ranking data for world cup probability work.
---

# FIFA Men's Rankings Fetcher

Fetches the complete live FIFA men's world ranking and emits a simplified JSON array.

## Usage

Run the bundled script:

```bash
python3 skills/fifa-rankings/scripts/fetch_rankings.py            # print JSON to stdout
python3 skills/fifa-rankings/scripts/fetch_rankings.py -o data/rankings.json
```

No dependencies beyond the Python standard library.

## Data source

`GET https://api.fifa.com/api/v3/fifarankings/rankings/live?gender=1&sportType=0&language=en`

- `gender=1` = men, `sportType=0` = football
- Teams are in the top-level `Results` array

## Output format

JSON array sorted by rank, one object per team:

```json
[
  {
    "rank": 1,
    "points": 1877.266571,
    "prev_rank": 3,
    "short_name": "ARG",
    "confederation_name": "CONMEBOL",
    "name": "Argentina"
  }
]
```

Field mapping from the API: `Rank` → `rank`, `TotalPoints` → `points`, `PrevRank` → `prev_rank`, `IdCountry` → `short_name`, `ConfederationName` → `confederation_name`, `TeamName[].Description` (en locale) → `name`.

## Notes

- The script sends a browser-like `User-Agent`; FIFA's API may reject default Python agents.
- The script fails loudly (non-zero exit) if `Results` is empty — don't silently treat that as an empty ranking.
