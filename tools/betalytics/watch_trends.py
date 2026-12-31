"""Watch trends: side angles that looked good in the back data but are not proven, tracked forward with no money.

Each run logs every upcoming game (not started yet) that fits a trend, then grades the ones that have finished.
Only games logged before tip count, so the record is a true forward test from START.

Trends (found 2026-12-31 by cutting 4,220 graded Betalytics picks and the ATS-form study ~15 ways, so some of
these are expected to be luck; promote one only if it holds up over ~100 forward picks):
  bl_d_home_dog    Betalytics side, grade D, home underdog -> bet it          (back data 42-25)
  bl_b_away_dog    Betalytics side, grade B, away underdog -> bet it          (164-136; grade B has not appeared since Nov)
  back_cold4       team 0-4 ATS its last 4 -> bet that team                   (93-75)
  fade_hot4        team 4-0 ATS its last 4 -> bet its opponent                (90-73)
  fade_bl_c_hfav   Betalytics side, grade C, home favorite -> bet the away dog (129-104)

Usage: python3 -I tools/betalytics/watch_trends.py DB_DIR OUT_DIR
  Reads DB_DIR/{slates,scores,lines,atsscores,watchlog}/*.json, plus fresh OUT_DIR/{scores,lines,atsscores}-*.json.
  Writes OUT_DIR/watchlog-<utc date>.json (collection "watchlog", doc_id <date>) for each date that changed and
  OUT_DIR/watchsum-latest.json (collection "watchsum", doc_id "latest"). Prints JSON with "files" and "summary".
Standard library only.
"""
import glob
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ats_scores import form_of  # noqa: E402

START = "2026-12-31"
TRENDS = [
    ("bl_d_home_dog", "Betalytics side · grade D · home underdog", "42–25"),
    ("bl_b_away_dog", "Betalytics side · grade B · away underdog", "164–136"),
    ("back_cold4", "Back a team 0–4 ATS in its last 4", "93–75"),
    ("fade_hot4", "Fade a team 4–0 ATS in its last 4", "90–73"),
    ("fade_bl_c_hfav", "Fade Betalytics grade C home favorites", "129–104"),
]


def load_dir(d, coll):
    out = {}
    for p in glob.glob(os.path.join(d, coll, "*.json")):
        out[os.path.splitext(os.path.basename(p))[0]] = json.load(open(p))
    return out


def merged_games(db, out, coll):
    """{doc_id: games dict}, fresh OUT files over the DB copy."""
    docs = {k: dict((v.get("games") or {})) for k, v in load_dir(db, coll).items()}
    for p in glob.glob(os.path.join(out, coll + "-*.json")):
        doc_id = os.path.basename(p)[len(coll) + 1:-5]
        docs.setdefault(doc_id, {}).update(json.load(open(p)).get("games") or {})
    return docs


def payout(price):
    return price / 100 if price > 0 else 100 / -price


def grade(margin):
    return "P" if margin == 0 else ("W" if margin > 0 else "L")


def main(db, out):
    now = datetime.now(timezone.utc)
    now_s = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    slates = load_dir(db, "slates")
    scores = {}
    for g in merged_games(db, out, "scores").values():
        scores.update(g)
    lines_by_day = merged_games(db, out, "lines")
    lines = {}
    for g in lines_by_day.values():
        lines.update(g)
    ats = {}
    for g in merged_games(db, out, "atsscores").values():
        ats.update(g)
    logs = {k: v for k, v in load_dir(db, "watchlog").items()}
    seen = {e["id"] for doc in logs.values() for e in doc.get("plays", [])}
    changed = set()

    def add(e):
        if e["id"] in seen or e["t"][:10] < START:
            return
        day = e["t"][:10]
        logs.setdefault(day, {"date": day, "plays": []})["plays"].append(e)
        seen.add(e["id"]); changed.add(day)

    # Betalytics side trends, from tonight's captured slates.
    for doc in slates.values():
        for bid, g in (doc.get("games") or {}).items():
            p = (g.get("picks") or {}).get("sp")
            if not p or p.get("line") is None or g["t"] <= now_s:
                continue
            gr, sd, ln = p.get("grade"), p.get("side"), p["line"]
            game = f"{g['a']['n']} @ {g['h']['n']}"
            team = g["h" if sd == "home" else "a"]["n"]
            other = g["a" if sd == "home" else "h"]["n"]
            base = {"t": g["t"], "game": game, "src": "bl", "bid": bid, "res": None, "logged": now_s}
            if gr == "D" and sd == "home" and ln > 0:
                add(dict(base, id=f"bl_d_home_dog:{bid}", trend="bl_d_home_dog", side="home", team=team, line=ln,
                         price=p.get("price") or -110))
            if gr == "B" and sd == "away" and ln > 0:
                add(dict(base, id=f"bl_b_away_dog:{bid}", trend="bl_b_away_dog", side="away", team=team, line=ln,
                         price=p.get("price") or -110))
            if gr == "C" and sd == "home" and ln < 0:
                add(dict(base, id=f"fade_bl_c_hfav:{bid}", trend="fade_bl_c_hfav", side="away", team=other, line=-ln,
                         price=-110))

    # ATS-form trends, from every game with a consensus line (same history the ATS study uses).
    games = sorted(((g["t"], k, g) for k, g in lines.items() if g.get("sp") is not None and g.get("h")), key=lambda x: (x[0], x[1]))
    hist = {}
    for t, k, g in games:
        s = ats.get(k)
        if s and s.get("hs") is not None:
            home_m = (s["hs"] - s["as"]) + g["sp"]
            for team, sign in ((g["h"], 1), (g["a"], -1)):
                hist.setdefault(team, []).append(home_m * sign)
            continue
        if t <= now_s:
            continue
        game = f"{g['a']} @ {g['h']}"
        for team, opp, sd, sign in ((g["h"], g["a"], "home", 1), (g["a"], g["h"], "away", -1)):
            groups, _ = form_of(hist.get(team, []))
            base = {"t": t, "game": game, "src": "line", "gkey": k, "res": None, "logged": now_s, "price": -110}
            if "cold4" in groups:
                add(dict(base, id=f"back_cold4:{k}:{sd}", trend="back_cold4", side=sd, team=team, line=g["sp"] * sign))
            if "hot4" in groups:
                osd = "away" if sd == "home" else "home"
                add(dict(base, id=f"fade_hot4:{k}:{osd}", trend="fade_hot4", side=osd, team=opp, line=-g["sp"] * sign))

    # Grade.
    for day, doc in logs.items():
        for e in doc.get("plays", []):
            if e.get("res"):
                continue
            s = scores.get(e["bid"]) if e["src"] == "bl" else ats.get(e["gkey"])
            if not s or s.get("hs") is None:
                continue
            me, op = (s["hs"], s["as"]) if e["side"] == "home" else (s["as"], s["hs"])
            e["res"] = grade(me + e["line"] - op)
            changed.add(day)

    os.makedirs(out, exist_ok=True)
    files = []
    for day in sorted(changed):
        p = os.path.join(out, f"watchlog-{day}.json")
        json.dump(logs[day], open(p, "w"), indent=1)
        files.append({"doc_id": day, "file": p, "existed": day in load_dir(db, "watchlog")})

    allp = [e for doc in logs.values() for e in doc.get("plays", [])]
    rows = []
    for key, name, back in TRENDS:
        mine = [e for e in allp if e["trend"] == key]
        w = sum(e["res"] == "W" for e in mine); l = sum(e["res"] == "L" for e in mine); pu = sum(e["res"] == "P" for e in mine)
        u = sum(payout(e["price"]) if e["res"] == "W" else -1 if e["res"] == "L" else 0 for e in mine)
        rows.append({"key": key, "name": name, "back": back, "w": w, "l": l, "p": pu, "units": round(u, 2),
                     "open": sum(1 for e in mine if not e["res"])})
    opn = sorted([e for e in allp if not e["res"]], key=lambda e: e["t"])
    recent = sorted([e for e in allp if e["res"]], key=lambda e: e["t"], reverse=True)[:30]
    summ = {"updated": now.isoformat(timespec="minutes"), "start": START, "promote_at": 100, "trends": rows,
            "open": [{k: e[k] for k in ("t", "game", "trend", "team", "line", "price")} for e in opn[:60]],
            "recent": [{k: e[k] for k in ("t", "game", "trend", "team", "line", "res")} for e in recent]}
    sp = os.path.join(out, "watchsum-latest.json")
    json.dump(summ, open(sp, "w"), indent=1)
    print(json.dumps({"files": files, "summary": {"collection": "watchsum", "doc_id": "latest", "file": sp},
                      "trends": {r["key"]: f"{r['w']}-{r['l']}" + (f"-{r['p']}" if r["p"] else "") + f" ({r['open']} open)" for r in rows}},
                     indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
