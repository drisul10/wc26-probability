---
name: fifa-knockout-bracket
description: Fetch the FIFA World Cup 2026 knockout matches (Round of 32 to Final) from the official FIFA calendar API and output them as linked bracket JSON (round, match, date, time, home, away, winner_to, loser_to). Use when the user asks for the knockout bracket, knockout schedule, or bracket-structured data for world cup probability work or bracket UI building.
---

# FIFA World Cup 2026 Knockout Bracket Fetcher

Fetches all 32 knockout matches (16 Round of 32, 8 Round of 16, 4 Quarter-finals, 2 Semi-finals, third-place play-off, Final; M73–M104) and emits a JSON array where every match is linked to its sources and destinations, so a bracket UI can be built directly from the data.

## Usage

Run the bundled script:

```bash
python3 skills/fifa-knockout-bracket/scripts/fetch_knockout_bracket.py            # print JSON to stdout
python3 skills/fifa-knockout-bracket/scripts/fetch_knockout_bracket.py -o data/knockout_bracket.json
```

No dependencies beyond the Python standard library.

## Data source

`GET https://api.fifa.com/api/v3/calendar/matches?language=en&count=100&idSeason=285023&from=2026-06-28`

- `idSeason=285023` = World Cup 2026; `from=2026-06-28` is the earliest knockout date (Round of 32 starts 06-28 UTC)
- Matches are in the top-level `Results` array; the response also includes the last two group-stage matches, which the script drops by filtering out `StageName` "First Stage"

## Output format

JSON array sorted by match number, one object per match:

```json
[
  {
    "round": "Round of 16",
    "match": "M89",
    "date": "2026-07-04",
    "time": "21:00",
    "home": { "placeholder": "W74", "from_match": "M74" },
    "away": { "placeholder": "W77", "from_match": "M77" },
    "winner_to": "M97",
    "loser_to": null
  }
]
```

- `date` / `time` are UTC+0, split from the API's `Date` field.
- `placeholder` is FIFA's slot notation: `1E` (Group E winner), `2A` (Group A runner-up), `3ABCDF` (third-placed team from groups A/B/C/D/F), `W74` (winner of M74), `RU101` (loser of semi-final M101).
- `from_match` links a slot back to the match that produces its team (`W##`/`RU##` placeholders); `null` for slots filled from the group stage.
- `winner_to` / `loser_to` link forward to where this match's winner/loser goes. `loser_to` is only set on the semi-finals (losers meet in M103); `winner_to` is `null` only on M103 and M104.

To build a bracket UI: render each round as a column, and draw connectors by following each match's `winner_to` (or equivalently each slot's `from_match` in the opposite direction). See `skills/fifa-knockout-bracket/bracket-ui-example.png` for an example of the target bracket layout (mirrored: left half feeds semi-final M101, right half feeds M102, with the Final and third-place play-off in the middle).

Field mapping from the API: `StageName[].Description` (en locale) → `round`, `MatchNumber` → `match` (prefixed with `M`), `Date` → `date` + `time`, `PlaceHolderA` → `home.placeholder`, `PlaceHolderB` → `away.placeholder`; `from_match`, `winner_to`, `loser_to` are derived by resolving `W##`/`RU##` placeholders across matches.

## Notes

- The script sends a browser-like `User-Agent`; FIFA's API may reject default Python agents.
- The script fails loudly (non-zero exit) if no knockout matches are returned.
- Once real teams qualify, FIFA may replace placeholders with team names in other fields, but `PlaceHolderA`/`PlaceHolderB` keep the slot notation this script relies on.
