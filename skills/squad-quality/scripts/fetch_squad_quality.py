#!/usr/bin/env python3
"""Compute tier-weighted squad quality for all 48 WC26 teams.

Takes each team's 26-man squad from the Guardian team guides, maps every
player's club to a league tier, and scores the squad as the sum of tier
weights (tier 1 = 4, tier 2 = 3, tier 3 = 2, tier 4 = 1 per player).

Tier rules (project-defined):
  Tier 1: EPL, Serie A, La Liga
  Tier 2: Bundesliga, Ligue 1, Primeira Liga, Eredivisie, Belgian Pro League,
          Super Lig, Saudi Pro League, J1 League, Argentina Primera,
          Brasileirao, MLS
  Tier 3: other European leagues, and non-European leagues whose country is
          inside the FIFA top 100
  Tier 4: leagues in countries outside the FIFA top 100 (and any club that
          cannot be mapped, reported in "unmatched")

Club -> league mapping comes from ESPN's per-league club lists, with a
manual override table for clubs in leagues ESPN has no feed for (Swiss,
Czech, Croatian, Greek 2nd, Korean, Qatari, Egyptian, ... clubs).

Output: JSON array of 48 team objects (FIFA team names, snake_case keys):
  team, score, tier_1, tier_2, tier_3, tier_4, unmatched

Usage:
  python3 fetch_squad_quality.py            # print to stdout
  python3 fetch_squad_quality.py -o out.json
"""

import argparse
import json
import sys
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor

GUARDIAN_TEAMS_DOC = "1_ZAfmUkTZ4BvDgvhEGaEruakfu4aWIIjjzXaMAiT1yc"
DOCSDATA_URL = "https://interactive.guim.co.uk/docsdata/{doc_id}.json"
LEAGUE_TEAMS_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/teams?limit=100"
)

TIER_WEIGHTS = {1: 4, 2: 3, 3: 2, 4: 1}

# Guardian team name -> FIFA team name (as used by the fifa-* skills)
GUARDIAN_TO_FIFA = {
    "Cape Verde": "Cabo Verde",
    "DR Congo": "Congo DR",
    "Iran": "IR Iran",
    "South Korea": "Korea Republic",
    "Turkey": "Türkiye",
}

# ESPN league code -> tier, per the project tier rules.
LEAGUE_TIERS = {
    # Tier 1
    "eng.1": 1, "ita.1": 1, "esp.1": 1,
    # Tier 2
    "ger.1": 2, "fra.1": 2, "por.1": 2, "ned.1": 2, "bel.1": 2, "tur.1": 2,
    "ksa.1": 2, "jpn.1": 2, "arg.1": 2, "bra.1": 2, "usa.1": 2,
    # Tier 3: other European leagues ESPN covers
    "eng.2": 3, "eng.3": 3, "eng.4": 3, "esp.2": 3, "ita.2": 3, "ger.2": 3,
    "fra.2": 3, "ned.2": 3, "sco.1": 3, "aut.1": 3, "den.1": 3, "gre.1": 3,
    "nor.1": 3, "swe.1": 3, "rus.1": 3, "irl.1": 3, "cyp.1": 3,
    # Tier 3: non-European leagues, country inside FIFA top 100
    "mex.1": 3, "mex.2": 3, "chn.1": 3, "aus.1": 3, "rsa.1": 3, "nga.1": 3,
    "gha.1": 3, "col.1": 3, "chi.1": 3, "uru.1": 3, "ecu.1": 3, "par.1": 3,
    "per.1": 3, "ven.1": 3, "bol.1": 3, "crc.1": 3, "hon.1": 3, "arg.2": 3,
    "bra.2": 3,
    # Tier 4: country outside FIFA top 100
    "gua.1": 4, "slv.1": 4, "ind.1": 4, "idn.1": 4, "tha.1": 4, "mys.1": 4,
    "sgp.1": 4, "uga.1": 4,
}

# Normalized club name -> tier, for clubs ESPN's league feeds miss: leagues
# without a feed, clubs relegated after 2025-26 (ESPN lists next season's
# membership), and Guardian typos. Grouped by league; extend when
# "unmatched" warnings appear.
CLUB_OVERRIDES = {
    # Serie A 2025-26 members missing from ESPN's next-season ita.1 list
    "cremonese": 1, "verona": 1, "pisa": 1,
    # Eredivisie (Guardian typos)
    "nec nigmegen": 2, "utrectht": 2,
    # Belgian Pro League (name variants)
    "cercle bruges": 2, "krc genk": 2,
    # MLS
    "los angeles": 2,
    # Saudi Pro League (typo) / Saudi lower divisions
    "at ettifaq": 2, "abha": 3, "al ula": 3,
    # Switzerland
    "young boys": 3, "st gallen": 3, "zurich": 3, "servette": 3, "lugano": 3,
    # Czechia
    "slavia prague": 3, "viktoria plzen": 3, "hradec kralove": 3,
    "slovan liberec": 3,
    # Croatia
    "dinamo zagreb": 3, "hajduk split": 3, "hnk rijeka": 3, "rijeka": 3,
    # Poland
    "cracovia": 3, "pogon szczecin": 3, "widzew lodz": 3,
    # Hungary / Slovakia / Slovenia / Bulgaria / Romania
    "ferencvaros": 3, "puskas akademia": 3, "slovan bratislava": 3,
    "tatran presov": 3, "maribor": 3, "ludogorets razgrad": 3,
    "pfc montana": 3, "fcsb": 3, "universitatea cluj": 3,
    # Other Europe
    "austria wien": 3, "red bull salzburg": 3, "bodø glimt": 3,
    "ifk norrkoping": 3, "copenhagen": 3, "kobenhavn": 3, "sjk": 3,
    "bastia": 3, "beveren": 3, "braintree town": 3, "cosmos koblenz": 3,
    "backa topola": 3, "borac banja luka": 3, "dynamo moscow": 3, "igdir": 3,
    # Portugal Liga 2
    "chaves": 3, "farense": 3, "vizela": 3, "torrense": 3,
    # Israel (FIFA rank inside 100)
    "maccabi haifa": 3, "maccabi tel aviv": 3, "kiryat shmona": 3,
    # K League (Korea)
    "jeonbuk hyundai motors": 3, "ulsan hd": 3, "ulsan hyundai": 3,
    "seoul": 3, "gangwon": 3, "daejeon hana citizen": 3,
    # Iran
    "esteghlal": 3, "persepolis": 3, "tractor": 3, "sepahan": 3,
    "foolad khuzestan": 3, "malavan": 3,
    # Uzbekistan
    "pakhtakor": 3, "nasaf": 3, "navbakhor": 3, "olmaliq": 3, "surkhon": 3,
    "dinamo samarkand": 3, "buxoro": 3,
    # Neftchi: Uzbekistan's Neftchi Fergana (appears in Uzbek context;
    # Azerbaijan's Neftci Baku would be tier 4)
    "neftchi": 3,
    # Qatar
    "al duhail": 3, "al sadd": 3, "al rayyan": 3, "al gharafa": 3,
    "al wakrah": 3, "al arabi": 3, "al sailiya": 3, "al shamal": 3,
    "qatar": 3,
    # UAE
    "al ain": 3, "al jazira": 3, "al wahda": 3, "al dhafra": 3,
    "al bataeh": 3, "baniyas": 3, "dibba": 3, "kalba": 3,
    # Iraq
    "al shorta": 3, "al zawraa": 3, "al karma": 3, "al talaba": 3,
    "al quwa al jawiya": 3,
    # Jordan ("al hussien" is a Guardian typo)
    "al hussein": 3, "al hussien": 3, "al wehdat": 3, "al faisaly": 3,
    "shabab al ordon": 3,
    # Egypt
    "al ahly": 3, "zamalek": 3, "pyramids": 3, "el gouna": 3,
    # Tunisia ("africain" = Club Africain after stop-word stripping)
    "esperance tunis": 3, "africain": 3, "cs sfaxien": 3, "us monastir": 3,
    "etoile du sahel": 3,
    # Algeria / Morocco
    "usm alger": 3, "js kabylie": 3, "far rabat": 3, "rs berkane": 3,
    # Americas without an ESPN feed entry
    "ldu quito": 3, "mazatlan": 3, "plaza amador": 3, "violette": 3,
    "el paso locomotive": 3,
    # Countries outside the FIFA top 100
    "astana": 4, "turan tovuz": 4, "noah": 4,
    # No club
    "free agent": 4, "unattached": 4,
}


def normalize(name):
    name = unicodedata.normalize("NFKD", name)
    name = "".join(c for c in name if not unicodedata.combining(c))
    name = name.lower()
    for token in (".", "-", "'", "&", "/"):
        name = name.replace(token, " ")
    words = [w for w in name.split() if w not in {"fc", "cf", "afc", "ac", "as", "sc", "cd", "club", "de", "sk", "fk", "if", "bk", "ca"}]
    words = ["st" if w == "saint" else w for w in words]
    return " ".join(words)


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fetch_league_clubs(code):
    data = fetch_json(LEAGUE_TEAMS_URL.format(code=code))
    clubs = set()
    for entry in data["sports"][0]["leagues"][0]["teams"]:
        team = entry["team"]
        for key in ("displayName", "shortDisplayName", "name", "location"):
            value = team.get(key)
            if value:
                clubs.add(normalize(value))
    return clubs


def fetch_squads():
    teams = fetch_json(DOCSDATA_URL.format(doc_id=GUARDIAN_TEAMS_DOC))["sheets"]["Teams"]
    if not teams:
        raise ValueError("Guardian Teams sheet is empty")

    def players_of(team):
        doc = fetch_json(DOCSDATA_URL.format(doc_id=team["spreadsheet"]))
        return [p.get("club", "") for p in doc["sheets"]["Players"]]

    with ThreadPoolExecutor(max_workers=8) as pool:
        clubs = list(pool.map(players_of, teams))
    return [
        (GUARDIAN_TO_FIFA.get(t["Team"], t["Team"]), c)
        for t, c in zip(teams, clubs)
    ]


def build_club_index():
    codes = list(LEAGUE_TIERS)
    with ThreadPoolExecutor(max_workers=12) as pool:
        club_sets = list(pool.map(fetch_league_clubs, codes))

    index = {}
    for code, clubs in zip(codes, club_sets):
        tier = LEAGUE_TIERS[code]
        for club in clubs:
            # Tier-1/2 league lists win over lower tiers on name collisions
            if club not in index or tier < index[club]:
                index[club] = tier
    return index


def club_tier(club, index):
    key = normalize(club)
    if key in CLUB_OVERRIDES:
        return CLUB_OVERRIDES[key], True
    if key in index:
        return index[key], True
    # containment fallback: "Inter Miami CF" vs "Inter Miami"
    candidates = [
        (len(name), tier) for name, tier in index.items()
        if len(name) >= 5 and (name in key or key in name)
    ]
    if candidates:
        return max(candidates)[1], True
    return 4, False


def fetch():
    squads = fetch_squads()
    index = build_club_index()

    results = []
    for team, clubs in sorted(squads):
        counts = {1: 0, 2: 0, 3: 0, 4: 0}
        unmatched = []
        for club in clubs:
            tier, matched = club_tier(club, index)
            counts[tier] += 1
            if not matched:
                unmatched.append(club)
        results.append(
            {
                "team": team,
                "score": sum(TIER_WEIGHTS[t] * n for t, n in counts.items()),
                "tier_1": counts[1],
                "tier_2": counts[2],
                "tier_3": counts[3],
                "tier_4": counts[4],
                "unmatched": unmatched,
            }
        )

    for result in results:
        if result["unmatched"]:
            print(
                f"warning: {result['team']}: unmatched clubs (counted as tier 4): "
                f"{', '.join(sorted(set(result['unmatched'])))}",
                file=sys.stderr,
            )
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", help="write JSON to this file instead of stdout")
    args = parser.parse_args()

    teams = fetch()
    out = json.dumps(teams, indent=2, ensure_ascii=False)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(out + "\n")
        print(f"Wrote {len(teams)} teams to {args.output}", file=sys.stderr)
    else:
        print(out)


if __name__ == "__main__":
    main()
