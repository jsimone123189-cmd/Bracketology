"""Team ATS / over-under lists from TeamRankings, applied to today's games.

Rules (set by the user):
  ATS list   : 3 or fewer ATS losses (and more covers than losses) -> bet that team
  OVER list  : 3 or fewer unders (and more overs than unders)      -> bet the over
  UNDER list : 3 or fewer overs (and more unders than overs)       -> bet the under
  Lists are rebuilt from the live TeamRankings pages on every run, so a team
  drops off as soon as it stops qualifying.
  Conflicts pass: both teams on the ATS list, or one team OVER and the other UNDER.

Usage: python3 -I tools/betalytics/tr_lists.py DB_DIR YYYY-MM-DD [--cache DIR] [--out OUT_DIR]
  --out also reads OUT_DIR/lines-*.json (fresh from closing.py) and writes OUT_DIR/trlists-latest.json (collection "trlists", doc_id "latest") for the ledger page.
  DB_DIR is a ledger dump with lines/<utc-date>.json (closing.py output).
"""
import glob, html as htmllib, json, os, re, sys, urllib.request
from datetime import datetime, timedelta, timezone

PAGES = {"ats": "https://www.teamrankings.com/ncb/trends/ats_trends/",
         "ou": "https://www.teamrankings.com/ncb/trends/ou_trends/"}
MISS = 3


def fetch(kind, cache):
    path = os.path.join(cache, kind + ".html") if cache else None
    req = urllib.request.Request(PAGES[kind], headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    if path:
        open(path, "w").write(html)
    rows = re.findall(r"<tr.*?</tr>", html, re.S)
    out = {}
    for r in rows[1:]:
        c = [htmllib.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<t[dh].*?</t[dh]>", r, re.S)]
        m = re.match(r"(\d+)-(\d+)-(\d+)", c[1]) if len(c) > 1 else None
        if m:
            out[c[0]] = (int(m.group(1)), int(m.group(2)))
    return out


ABBR = {"N": "North", "S": "South", "E": "East", "W": "West", "C": "Central", "St": "St",
        "Car": "Carolina", "Hou": "Houston", "Miss": "Miss", "Mt": "Mt.", "U": "U"}
ABBR2 = {"N": "Northern", "S": "Southern", "E": "Eastern", "W": "Western"}
SCHOOLWORDS = ("St", "State", "Christian", "A&M", "Tech", "(OH)", "Southern", "Upstate", "Asheville", "Wilmington",
               "Greensboro", "Charlotte", "Central", "Eastern", "Shore", "Baptist", "Poly", "Int'l", "Valley", "Indiana", "Miss", "Utah",
               "Illinois", "Methodist", "Atlantic", "Gulf", "A&T", "Kentucky", "Carolina", "Dakota", "Texas")
SPECIAL = {  # TeamRankings name -> Odds API school prefix
    "Miami": "Miami Hurricanes", "Miami OH": "Miami (OH)", "Georgia So": "Georgia Southern", "SC Upstate": "South Carolina Upstate",
    "Maryland ES": "Maryland-Eastern Shore", "Texas So": "Texas Southern", "UNC Asheville": "UNC Asheville",
    "J Madison": "James Madison", "Bethune": "Bethune-Cookman", "Nicholls": "Nicholls St", "C Connecticut": "Central Connecticut St",
    "UT Rio Grande": "UT Rio Grande Valley", "NW State": "Northwestern St",
    "NC A&T": "North Carolina A&T", "G Washington": "GW", "Abl Christian": "Abilene Christian",
    "FGCU": "Florida Gulf Coast", "CS Fullerton": "CSU Fullerton", "SF Austin": "Stephen F. Austin",
    "Texas": "Texas Longhorns", "NC Greensboro": "UNC Greensboro", "NC Wilmington": "UNC Wilmington",
    "CS Bakersfield": "CSU Bakersfield", "NC Central": "North Carolina Central", "CS Northridge": "CSU Northridge",
    "UT Arlington": "UT-Arlington", "Middle Tenn": "Middle Tennessee", "Illinois Chicago": "UIC",
    "San Jose St": "San José St", "LSU New Orleans": "New Orleans", "Loyola Mymt": "Loyola Marymount",
    "AR-Pine Bluff": "Arkansas-Pine Bluff", "UCSD": "UC San Diego", "UMass": "Massachusetts", "NC Asheville": "UNC Asheville", "Saint Joseph's": "Saint Joseph's", "Hou Christian": "Houston Christian",
    "Coastal Car": "Coastal Carolina", "UCSB": "UC Santa Barbara", "F Dickinson": "Fairleigh Dickinson",
    "Little Rock": "Arkansas-Little Rock", "Tenn Tech": "Tennessee Tech", "UT Martin": "Tenn-Martin",
    "Penn": "Pennsylvania", "St Thomas": "St. Thomas", "Mt St Mary's": "Mt. St. Mary's",
    "St Bonaventure": "St. Bonaventure", "St John's": "St. John's", "UL Monroe": "UL Monroe",
    "Loyola MD": "Loyola (MD)", "Loyola Chi": "Loyola (Chi)", "Florida Intl": "Florida Int'l",
    "Grambling": "Grambling St", "Prairie View": "Prairie View", "IU Indy": "IUPUI",
    "Purdue FW": "Fort Wayne", "SIU Edward": "SIU-Edwardsville", "TX A&M-CC": "Texas A&M-CC",
    "Kansas City": "UMKC", "Sam Houston": "Sam Houston St", "App State": "Appalachian St",
    "Ole Miss": "Ole Miss", "Mississippi": "Ole Miss", "Connecticut": "UConn", "S Carolina St": "South Carolina St",
    "Charleston So": "Charleston Southern", "Gard-Webb": "Gardner-Webb", "Boston U": "Boston Univ.",
    "N Carolina": "North Carolina", "NC State": "NC State", "Saint Peter's": "Saint Peter's",
    "Texas St": "Texas State", "Utah St": "Utah State", "Kent St": "Kent State", "Ohio St": "Ohio State",
    "Penn St": "Penn State", "Iowa St": "Iowa State", "Boise St": "Boise State", "Weber St": "Weber State",
    "Tarleton St": "Tarleton State", "E Texas A&M": "East Texas A&M", "LIU": "LIU",
}


def norm(s):
    return re.sub(r"[^a-z0-9&]", "", s.lower())


def candidates(tr):
    if tr in SPECIAL:
        yield SPECIAL[tr]
    yield tr
    yield " ".join(ABBR.get(w, w) for w in tr.split())
    yield re.sub(r"\bSt$", "State", tr)
    yield " ".join(ABBR2.get(w, w) for w in tr.split())


def resolve(tr, odds_teams):
    """Match a TeamRankings short name to the Odds API full name (school + mascot)."""
    for cand in candidates(tr):
        hits = [t for t in odds_teams if t == cand or t.startswith(cand + " ")]
        # keep only names whose remainder is a mascot, not more of a school name ("Illinois" must not
        # match "Illinois St Redbirds" even when Illinois itself is not playing today)
        ok = [t for t in hits if t == cand or t[len(cand):].strip().split()[0] not in SCHOOLWORDS]
        if len(ok) == 1:
            return ok[0]
    return None


def build(db, day, cache=None, extra=None):
    ats, ou = fetch("ats", cache), fetch("ou", cache)
    lists = {
        "ATS": {t: r for t, r in ats.items() if r[1] <= MISS and r[0] > r[1]},
        "OVER": {t: r for t, r in ou.items() if r[1] <= MISS and r[0] > r[1]},
        "UNDER": {t: r for t, r in ou.items() if r[0] <= MISS and r[1] > r[0]},
    }
    # today's ET games = UTC times from 10:00Z today to 10:00Z tomorrow
    d0 = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc) + timedelta(hours=10)
    d1 = d0 + timedelta(days=1)
    games = {}
    files = glob.glob(os.path.join(db, "lines", "*.json"))
    if extra:  # fresh lines written by closing.py earlier in the same run win over the stored copies
        files += sorted(glob.glob(os.path.join(extra, "lines-*.json")))
    for f in files:
        for k, g in json.load(open(f)).get("games", {}).items():
            t = datetime.fromisoformat(g["t"].replace("Z", "+00:00"))
            if d0 <= t < d1:
                games[k] = g
    odds_teams = {g["h"] for g in games.values()} | {g["a"] for g in games.values()}
    full = {}
    for name in set(ats) | set(ou):
        m = resolve(name, odds_teams)
        if m:
            full[m] = name
    rec = lambda s, x: f"{lists[s][x][0]}-{lists[s][x][1]}"
    plays = []
    for k, g in sorted(games.items(), key=lambda kv: kv[1]["t"]):
        h, a = g["h"], g["a"]
        th, ta = full.get(h), full.get(a)
        nh, na = th or h, ta or a
        sp, tot = g.get("sp"), g.get("tot")
        on = {s: [x for x in (ta, th) if x and x in lists[s]] for s in lists}
        base = {"t": g["t"], "gkey": k, "game": f"{na} @ {nh}"}
        if on["ATS"] and sp is not None:
            if len(on["ATS"]) == 2:
                plays.append(dict(base, kind="pass", m="side",
                                  why=f"both on ATS list: {na} {rec('ATS', ta)}, {nh} {rec('ATS', th)}"))
            else:
                x = on["ATS"][0]
                line = sp if x == th else -sp
                plays.append(dict(base, kind="side", m="side", team=h if x == th else a, label=x, line=line,
                                  limit=line - 1, why=f"{x} {rec('ATS', x)} ATS"))
        if tot is not None and (on["OVER"] or on["UNDER"]):
            if on["OVER"] and on["UNDER"]:
                plays.append(dict(base, kind="pass", m="total",
                                  why=f"{on['OVER'][0]} on Over list ({rec('OVER', on['OVER'][0])}), "
                                      f"{on['UNDER'][0]} on Under list ({rec('UNDER', on['UNDER'][0])})"))
            else:
                s = "OVER" if on["OVER"] else "UNDER"
                pick = s.lower()
                plays.append(dict(base, kind="total", m="total", pick=pick, line=tot,
                                  limit=tot + 1 if pick == "over" else tot - 1, both=len(on[s]) == 2,
                                  why=", ".join(f"{x} {rec(s, x)}" for x in on[s]) + " O-U"))
    order = {"ATS": lambda kv: (kv[1][1], -kv[1][0]), "OVER": lambda kv: (kv[1][1], -kv[1][0]),
             "UNDER": lambda kv: (kv[1][0], -kv[1][1])}
    out_lists = {k: [[t, r[0], r[1]] for t, r in sorted(v.items(), key=order[k])] for k, v in lists.items()}
    return {"date": day, "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source": "teamrankings.com ATS and over/under trends, all games",
            "rule": "3 or fewer misses and more hits than misses",
            "lists": out_lists, "plays": plays}


def main():
    db, day = sys.argv[1], sys.argv[2]
    cache = sys.argv[sys.argv.index("--cache") + 1] if "--cache" in sys.argv else None
    out_dir = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
    res = build(db, day, cache, out_dir)
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
        os.makedirs(out, exist_ok=True)
        f = os.path.join(out, "trlists-latest.json")
        json.dump(res, open(f, "w"), indent=1)
        print(json.dumps({"files": [{"collection": "trlists", "doc_id": "latest", "file": f}],
                          "lists": {k: len(v) for k, v in res["lists"].items()},
                          "plays": sum(p["kind"] != "pass" for p in res["plays"])}, indent=1))
        return
    for k, lst in res["lists"].items():
        print(f"\n{k} LIST ({len(lst)} teams)")
        for t, w, l in lst:
            print(f"  {t:22s} {w}-{l}")
    print(f"\nTODAY {day} (ET)")
    for p in res["plays"]:
        tm = (datetime.fromisoformat(p["t"].replace("Z", "+00:00")) - timedelta(hours=5)).strftime("%I:%M %p")
        if p["kind"] == "pass":
            print(f"  {tm}  PASS {p['m']} {p['game']}: {p['why']}")
        elif p["kind"] == "side":
            print(f"  {tm}  SIDE {p['label']} {p['line']:+g} (lowest {p['limit']:+g})  why: {p['why']}")
        else:
            print(f"  {tm}  {p['pick'].upper()} {p['game']} {p['pick'][0]}{p['line']:g} (limit {p['limit']:g})"
                  f"{' BOTH' if p['both'] else ''}  why: {p['why']}")


if __name__ == "__main__":
    main()
