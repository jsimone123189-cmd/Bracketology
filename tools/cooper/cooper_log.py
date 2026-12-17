"""COOPER bet log: does Silver Bulletin's COOPER 2.0 help against the market?

Rows live in the private ledger database (collection "cooperlog", one doc per ET date), never in this
public repo. Each row is one side of one game:
  {"game": "Duke @ UNC", "team": "<Odds API team name>", "gkey": "<lines key>",
   "cooper": -6.0,          # COOPER's projected spread for `team` (negative = favored)
   "line": -3.0,            # market spread for `team` when logged / bet
   "odds": -110, "stake": 30, "bet": true|false,
   "close": null, "margin": null, "res": null}   # filled by `grade`
"Tracked" rows (bet false) are every game where COOPER and the market differ by the threshold,
logged on COOPER's side, so the record covers the whole filter, not only what was bet.

Usage:
  python3 -I cooper_log.py DB OUT add DATE ROWS.json   # resolve team names/gkeys, append, grade
  python3 -I cooper_log.py DB OUT grade                # fill close/margin/result from lines + atsscores
  python3 -I cooper_log.py DB OUT report [--min-edge 3]
DB holds lines/, atsscores/ and cooperlog/ as saved by ArtifactData list. Changed docs are written to
OUT/cooperlog-<date>.json; the report goes to OUT/coopersum-latest.json and stdout.
Close = the last consensus spread captured before tip (closing.py snapshots); for late tips it can be
a few hours early, which understates CLV movement slightly.
"""
import difflib
import glob
import json
import math
import os
import re
import sys
from datetime import datetime, timedelta, timezone

MIN_N = 100
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "betalytics"))
from tr_lists import resolve as tr_resolve  # noqa: E402  (TeamRankings-style short names -> Odds API names)


def load(db, coll):
    out = {}
    for f in glob.glob(os.path.join(db, coll, "*.json")):
        out[os.path.basename(f)[:-5]] = json.load(open(f))
    return out


def lines_by_key(db, out):
    g = {}
    for d in load(db, "lines").values():
        g.update(d.get("games", {}))
    for f in sorted(glob.glob(os.path.join(out, "lines-*.json"))):
        g.update(json.load(open(f)).get("games", {}))
    return g


def scores_by_key(db, out):
    s = {}
    for d in load(db, "atsscores").values():
        s.update(d.get("games", {}))
    for f in glob.glob(os.path.join(out, "atsscores-*.json")):
        s.update(json.load(open(f)).get("games", {}))
    return s


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower().replace("state", "st").replace("saint", "st"))


def resolve(row, day, lines):
    """Find the game key and the Odds API name for row['team'] on that ET date."""
    d0 = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc) + timedelta(hours=10)
    d1 = d0 + timedelta(days=1)
    cands = {}
    for k, g in lines.items():
        t = datetime.fromisoformat(g["t"].replace("Z", "+00:00"))
        if d0 <= t < d1:
            for n in (g["h"], g["a"]):
                cands[n] = k
    name = tr_resolve(row["team"], set(cands))
    if not name:
        m = difflib.get_close_matches(row["team"], list(cands), 1, 0.75)
        name = m[0] if m else None
    return (cands[name], name) if name else (None, None)


def spread_for(team, g):
    if g.get("sp") is None:
        return None
    return g["sp"] if team == g["h"] else -g["sp"]


def grade_row(r, lines, scores):
    g = lines.get(r.get("gkey"))
    if g and r.get("close") is None:
        t = datetime.fromisoformat(g["t"].replace("Z", "+00:00"))
        if datetime.now(timezone.utc) > t:  # only once the game has started is the stored line the close
            r["close"] = spread_for(r["team"], g)
    s = scores.get(r.get("gkey"))
    if g and s and r.get("res") is None:
        m = s["hs"] - s["as"] if r["team"] == g["h"] else s["as"] - s["hs"]
        r["margin"] = m
        v = m + r["line"]
        r["res"] = "W" if v > 0 else "L" if v < 0 else "P"
        return True
    return False


def wilson(w, n, z=1.96):
    if not n:
        return (None, None)
    p = w / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def profit(odds):
    return odds / 100 if odds > 0 else 100 / -odds


def mean_ci(xs):
    n = len(xs)
    if n < 2:
        return (sum(xs) / n if n else None, None, None)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m - 1.96 * sd / math.sqrt(n), m + 1.96 * sd / math.sqrt(n))


def summarize(rows):
    dec = [r for r in rows if r.get("res") in ("W", "L")]
    w = sum(r["res"] == "W" for r in dec)
    n = len(dec)
    pushes = sum(r.get("res") == "P" for r in rows)
    rets = [(profit(r.get("odds", -110)) if r["res"] == "W" else -1.0) for r in dec]
    staked = sum(r.get("stake", 1) for r in dec)
    won = sum((profit(r.get("odds", -110)) if r["res"] == "W" else -1.0) * r.get("stake", 1) for r in dec)
    roi, rlo, rhi = mean_ci(rets) if rets else (None, None, None)
    clv = [r["line"] - r["close"] for r in rows if r.get("close") is not None]
    moved = [x for x in clv if abs(x) > 1e-9]
    beat = sum(x > 0 for x in moved)
    cm, clo, chi = mean_ci(clv) if clv else (None, None, None)
    lo, hi = wilson(w, n)
    return {"n": n, "w": w, "l": n - w, "p": pushes, "win_pct": w / n if n else None, "win_ci": [lo, hi],
            "break_even": 0.524, "roi": roi, "roi_ci": [rlo, rhi], "staked": staked, "profit": round(won, 2),
            "clv_pts": cm, "clv_ci": [clo, chi], "beat_close": beat, "moved": len(moved),
            "beat_pct": beat / len(moved) if moved else None, "beat_ci": list(wilson(beat, len(moved))),
            "too_small": n < MIN_N}


def fmt(s, label):
    if not s["n"] and not s["moved"]:
        return f"{label}: nothing graded yet"
    pc = lambda x: "–" if x is None else f"{100 * x:.1f}%"
    out = [f"{label}: {s['w']}-{s['l']}" + (f"-{s['p']}" if s["p"] else "") +
           f"  win {pc(s['win_pct'])} (95% CI {pc(s['win_ci'][0])}–{pc(s['win_ci'][1])}; need 52.4% at -110)"]
    if s["roi"] is not None:
        out.append(f"   ROI {pc(s['roi'])} per unit (95% CI {pc(s['roi_ci'][0]) if s['roi_ci'][0] is not None else '–'} to "
                   f"{pc(s['roi_ci'][1]) if s['roi_ci'][1] is not None else '–'}), profit {s['profit']:+.2f}")
    if s["clv_pts"] is not None:
        ci = s["clv_ci"]
        out.append(f"   CLV {s['clv_pts']:+.2f} pts/bet" + (f" (95% CI {ci[0]:+.2f} to {ci[1]:+.2f})" if ci[0] is not None else "") +
                   f"; beat the close {s['beat_close']}/{s['moved']} moved lines ({pc(s['beat_pct'])})")
    if s["too_small"]:
        out.append(f"   TOO SMALL TO CONCLUDE ANYTHING: {s['n']} graded, need ~{MIN_N}+")
    return "\n".join(out)


def main():
    db, out, cmd = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(out, exist_ok=True)
    lines, scores = lines_by_key(db, out), scores_by_key(db, out)
    docs = load(db, "cooperlog")
    changed = set()
    if cmd == "add":
        day, rows = sys.argv[4], json.load(open(sys.argv[5]))
        doc = docs.setdefault(day, {"date": day, "rows": []})
        for r in rows:
            k, name = resolve(r, day, lines)
            if not k:
                print(f"UNMATCHED: {r['team']} on {day}", file=sys.stderr)
                continue
            r.update({"gkey": k, "team": name, "odds": r.get("odds", -110), "stake": r.get("stake", 0 if not r.get("bet") else 1),
                      "close": None, "margin": None, "res": None})
            if r.get("line") is None:
                r["line"] = spread_for(name, lines[k])
            r["edge"] = round(r["line"] - r["cooper"], 2)   # points of value COOPER sees on this side
            if not r.get("bet") and r["edge"] < 0:          # tracked games are logged on COOPER's side
                g = lines[k]
                r["team"] = g["a"] if name == g["h"] else g["h"]
                r["line"], r["cooper"], r["edge"] = -r["line"], -r["cooper"], -r["edge"]
            doc["rows"].append(r)
        changed.add(day)
    for day, doc in docs.items():
        for r in doc["rows"]:
            before = (r.get("close"), r.get("res"))
            grade_row(r, lines, scores)
            if (r.get("close"), r.get("res")) != before:
                changed.add(day)
    files = []
    for day in sorted(changed):
        f = os.path.join(out, f"cooperlog-{day}.json")
        json.dump(docs[day], open(f, "w"), indent=1)
        files.append({"doc_id": day, "file": f, "existed": os.path.exists(os.path.join(db, "cooperlog", day + ".json"))})
    min_edge = float(sys.argv[sys.argv.index("--min-edge") + 1]) if "--min-edge" in sys.argv else 3.0
    rows = [r for d in docs.values() for r in d["rows"]]
    bets = [r for r in rows if r.get("bet")]
    def cooper_side(r):  # a bet against COOPER counts on COOPER's side for the tracked record
        if r.get("edge", 0) >= 0:
            return r
        f = dict(r, line=-r["line"], cooper=-r["cooper"], edge=-r["edge"], odds=-110,
                 close=None if r.get("close") is None else -r["close"])
        f["res"] = {"W": "L", "L": "W"}.get(r.get("res"), r.get("res"))
        return f
    tracked = [cooper_side(r) for r in rows if abs(r.get("edge", 0)) >= min_edge]
    rep = {"through": max(docs) if docs else None, "min_edge": min_edge,
           "bets": summarize(bets), "tracked": summarize(tracked)}
    sf = os.path.join(out, "coopersum-latest.json")
    json.dump(rep, open(sf, "w"), indent=1)
    if cmd == "report" or cmd == "add":
        print(fmt(rep["bets"], "Your COOPER bets"))
        print(fmt(rep["tracked"], f"Every game COOPER differs from the market by {min_edge:g}+ (COOPER's side, bet or not)"))
    print(json.dumps({"files": files, "summary": {"collection": "coopersum", "doc_id": "latest", "file": sf}}))


if __name__ == "__main__":
    main()
