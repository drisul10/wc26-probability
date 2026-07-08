---
name: guardian-team-guides
description: Fetch the Guardian's World Cup 2026 team guides (Experts' Network) — all 48 teams with coach, bio, strengths, weaknesses, player pick, plus each team's full squad with player bios, positions, clubs, and per-match ratings. Use when the user asks for team guides, squad lists, player bios, or qualitative scouting data for world cup probability work.
---

# Guardian World Cup 2026 Team Guides Fetcher

Fetches the Guardian's editorial team-guide data: a master sheet of 48 teams, then each team's own spreadsheet of players (26 per squad, 1248 total), nested under the team as `players`. Per-team fetches run in parallel (8 workers), so a full run takes a few seconds.

## Usage

Run the bundled script:

```bash
python3 skills/guardian-team-guides/scripts/fetch_team_guides.py            # print JSON to stdout
python3 skills/guardian-team-guides/scripts/fetch_team_guides.py -o data/team_guides.json
```

No dependencies beyond the Python standard library.

## Data source

`GET https://interactive.guim.co.uk/docsdata/<doc_id>.json` — the Guardian's pipeline that publishes a Google Sheets document as JSON.

- Master doc `1_ZAfmUkTZ4BvDgvhEGaEruakfu4aWIIjjzXaMAiT1yc`, sheet `Teams`: one row per team, whose `spreadsheet` field is the doc id of that team's player spreadsheet (sheet `Players`)
- Doc ids are static (Google Sheets ids); the content behind them is editorial and updates as Guardian journalists edit (e.g. empty `Team_rating` and `rating_match1..8` fields will fill in during the tournament)

## Output format

JSON array of 48 team objects, all keys snake_cased, with the squad appended as `players`:

```json
[
  {
    "team": "Czechia",
    "fifa_ranking": "41",
    "team_rating": "",
    "group": "A",
    "byline": "Jan Palicka for <a href=\"...\">Seznamzpravy.cz</a>",
    "coach": "Miroslav Koubek",
    "bio": "Having squeezed in via the playoffs, ...",
    "strengths": "The spine of the side has plenty of experience, ...",
    "weaknesses": "A serious lack of technical players, ...",
    "player_pick": "Patrik Schick",
    "spreadsheet": "1pQM2ChOwxKRvC_vEfPRV9GErhqu2pPoIUCEk-Mr0Joo",
    "players": [
      {
        "team": "Czechia",
        "name": "Matej Kovar",
        "pa_name_to_override": "",
        "bio": "A favourite in the Czech national team since last autumn. ...",
        "photo_done": "Yes",
        "special_player": "",
        "position": "Goalkeeper",
        "number": "1",
        "caps": "",
        "goals_for_country": "",
        "club": "PSV Eindhoven",
        "date_of_birth": "17/05/2000",
        "image_reference": "",
        "grid_image": "https://media.guim.co.uk/.../500.jpg",
        "": "",
        "rating_match1": "",
        "rating_match2": "",
        "rating_match3": "",
        "rating_match4": "",
        "rating_match5": "",
        "rating_match6": "",
        "rating_match7": "",
        "rating_match8": ""
      }
    ]
  }
]
```

Keys are converted from the sheets' raw column headers to snake_case (`Team` → `team`, `FIFA_ranking` → `fifa_ranking`, `paNameToOverride` → `pa_name_to_override`, `photo done?` → `photo_done`, `date of birth` → `date_of_birth`). Two specials: the long `special player? (eg. key player, promising talent, etc) OPTIONAL` column is mapped to `special_player`, and the sheets' unnamed empty column is kept under the `""` key.

## Notes

- All values are strings; `Bio`/`Byline` contain embedded HTML links; `date of birth` is DD/MM/YYYY.
- This is an unversioned editorial source with no stability guarantee — cache responses (use `-o`) rather than relying on it as infrastructure.
- The script makes 49 requests total (1 master + 48 squads) and fails loudly (non-zero exit) if the Teams sheet is empty, a team has no `spreadsheet` id, or any team's Players sheet is empty.
