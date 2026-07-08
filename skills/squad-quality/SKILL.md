---
name: squad-quality
description: Compute tier-weighted squad quality for all 48 WC26 teams — each player's club mapped to a league tier (tier 1 = 4 pts down to tier 4 = 1 pt), summed over the 26-man squad. Use when the user asks for squad quality, the league-tier rating parameter, or where each team's players play, for world cup probability work.
---

# WC26 Squad Quality Fetcher (league tiers)

Feeds the "squad quality" parameter of the wc26-winner-probability rating. Takes each team's squad from the Guardian team guides, maps every player's club to a league tier, and scores the squad as the sum of per-player tier weights (tier 1 = 4, tier 2 = 3, tier 3 = 2, tier 4 = 1). No appearances weighting — selection for a 26-man World Cup squad is the filter.

## Tier rules (project-defined)

- **Tier 1**: EPL, Serie A, La Liga
- **Tier 2**: Bundesliga, Ligue 1, Primeira Liga, Eredivisie, Belgian Pro League, Süper Lig, Saudi Pro League, J1 League, Argentina Primera, Brasileirão, MLS
- **Tier 3**: other European leagues; non-European leagues whose country is inside the FIFA top 100
- **Tier 4**: leagues in countries outside the FIFA top 100; players without a club

## Usage

Run the bundled script:

```bash
python3 skills/squad-quality/scripts/fetch_squad_quality.py            # print JSON to stdout
python3 skills/squad-quality/scripts/fetch_squad_quality.py -o data/squad_quality.json
```

No dependencies beyond the Python standard library. Makes ~100 requests (49 Guardian docs + ~55 ESPN league club lists, in parallel); a run takes a few seconds.

## Data sources

- Squads/clubs: Guardian team guides (same docs as the guardian-team-guides skill)
- Club -> league: ESPN per-league club lists, `https://site.api.espn.com/apis/site/v2/sports/soccer/{league_code}/teams` for every league in the script's `LEAGUE_TIERS` table
- Clubs ESPN misses are classified in the script's `CLUB_OVERRIDES` table (normalized club name -> tier): leagues without an ESPN feed (Qatar, UAE, Iraq, Iran, Korea, Uzbekistan, Switzerland, Czechia, ...), clubs relegated after 2025-26 (ESPN lists next season's membership, so e.g. Cremonese/Verona/Pisa are pinned to tier 1 — they played Serie A 2025-26), and Guardian typos ("Utrectht", "NEC Nigmegen", "Al-Hussien")

## Output format

JSON array of 48 teams sorted by name, using FIFA team names so it joins directly with the other skills (Guardian names like "South Korea" or "Turkey" are mapped):

```json
[
  {
    "team": "Spain",
    "score": 102,
    "tier_1": 24,
    "tier_2": 2,
    "tier_3": 0,
    "tier_4": 0,
    "unmatched": []
  }
]
```

`score` = 4·tier_1 + 3·tier_2 + 2·tier_3 + 1·tier_4 over the 26 players. `unmatched` lists clubs that hit no league list and no override — they are counted as tier 4 and warned to stderr; extend `CLUB_OVERRIDES` when they appear.

## Notes

- Matching normalizes names (accents, punctuation, FC/CF/... stop words, Saint -> St) and falls back to containment ("Inter Miami CF" vs "Inter Miami"); on collisions the higher-tier league wins.
- Current run: 0 unmatched clubs. Top scores: Spain 102, England 101, Netherlands 95; bottom: Qatar 52 (all 26 players in the domestic league).
- The tier of a handful of judgment-call clubs is commented in `CLUB_OVERRIDES` (e.g. "Neftchi" read as Uzbekistan's Neftchi Fergana, tier 3, not Azerbaijan's Neftçi Baku).
- Guardian squads are editorial and update over time; re-run rather than caching long-term.
