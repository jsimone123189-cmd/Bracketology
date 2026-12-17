"""Grade every play Claude puts on a card, so the card's own record decides what stays.

Collection "cardlog", doc_id = ET date of the games:
  {"date": "2026-12-16", "plays": [
     {"tag": "O/U list", "gkey": "<lines game key>", "m": "side"|"total",
      "team": "<Odds API team name, side bets>", "pick": "over"|"under" (totals),
      "line": -8.5 | 155.5, "note": "why", "res": null|"W"|"L"|"P"}]}
Scores come from the "atsscores" collection (same game keys as "lines"), plus any
OUT_DIR/atsscores-*.json that ats_scores.py wrote earlier in the same run.

Usage:
  python3 -I card_log.py DB_DIR OUT_DIR
      grades open plays; writes OUT_DIR/cardlog-<date>.json for changed docs and
      OUT_DIR/cardsum-latest.json (collection "cardsum", doc "latest": record by tag,
      all-time / last 7 days / last 14 days), prints {"files", "summary"}.
  python3 -I card_log.py DB_DIR OUT_DIR --add DATE PLAYS.json
      appends plays (list) to that date's doc, grading any already final.
Standard library only.
"""
import glob
import json
import os
import sys
from datetime import date, timedelta


def load(db, coll):
    out = {}
    for f in glob.glob(os.path.join(db, coll, "*.json")):
        out[os.path.basename(f)[:-5]] = json.load(open(f))
    return out


def grade(p, lines, scores):
    s = scores.get(p["gkey"])
    g = lines.get(p["gkey"])
    if not s or not g:
        return None
    if p["m"] == "side":
        if p["team"] == g["h"]:
            v = s["hs"] - s["as"] + p["line"]
        elif p["team"] == g["a"]:
            v = s["as"] - s["hs"] + p["line"]
        else:
            return None
    else:
        t = s["hs"] + s["as"]
        v = t - p["line"] if p["pick"] == "over" else p["line"] - t
    return "W" if v > 0 else "L" if v < 0 else "P"


def main():
    db, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    lines, scores = {}, {}
    for d in load(db, "lines").values():
        lines.update(d.get("games", {}))
    for d in load(db, "atsscores").values():
        scores.update(d.get("games", {}))
    for f in glob.glob(os.path.join(out, "atsscores-*.json")):  # fresh scores from ats_scores.py this run
        scores.update(json.load(open(f)).get("games", {}))
    docs = load(db, "cardlog")
    changed = set()
    if "--add" in sys.argv:
        i = sys.argv.index("--add")
        day, plays = sys.argv[i + 1], json.load(open(sys.argv[i + 2]))
        doc = docs.setdefault(day, {"date": day, "plays": []})
        for p in plays:
            p.setdefault("res", None)
            doc["plays"].append(p)
        changed.add(day)
    for day, doc in docs.items():
        for p in doc["plays"]:
            if p.get("res") is None:
                r = grade(p, lines, scores)
                if r:
                    p["res"] = r
                    changed.add(day)
    files = []
    for day in sorted(changed):
        f = os.path.join(out, f"cardlog-{day}.json")
        json.dump(docs[day], open(f, "w"), indent=1)
        files.append({"doc_id": day, "file": f, "existed": os.path.exists(os.path.join(db, "cardlog", day + ".json"))})
    # summary by tag and window
    last = max(docs) if docs else date.today().isoformat()
    end = date.fromisoformat(last)
    win = {"all": None, "14d": end - timedelta(days=13), "7d": end - timedelta(days=6)}
    summ = {}
    for day, doc in docs.items():
        for p in doc["plays"]:
            if p.get("res") not in ("W", "L", "P"):
                continue
            for w, start in win.items():
                if start and date.fromisoformat(day) < start:
                    continue
                for tag in (p["tag"], "ALL"):
                    r = summ.setdefault(tag, {}).setdefault(w, {"W": 0, "L": 0, "P": 0})
                    r[p["res"]] += 1
    for tag in summ.values():
        for r in tag.values():
            n = r["W"] + r["L"]
            r["units"] = round(r["W"] * 100 / 110 - r["L"], 2)
            r["pct"] = round(r["W"] / n, 3) if n else None
    sf = os.path.join(out, "cardsum-latest.json")
    json.dump({"through": last, "tags": summ}, open(sf, "w"), indent=1)
    print(json.dumps({"files": files, "summary": {"collection": "cardsum", "doc_id": "latest", "file": sf},
                      "record": {t: v["all"] for t, v in summ.items()}}, indent=1))


if __name__ == "__main__":
    main()
