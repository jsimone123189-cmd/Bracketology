"""The weekly NFL TD card, logged and graded like the college card.

Rule (same as the page's "Your weekly TD card"): Betalytics anytime-TD overs whose edge (Betalytics' chance minus the
market's) is 5-10 points, likeliest first, top 5 per NFL week, half unit each. Only props for games that have not
started are logged, so the record is a forward test. Tag: "TD card (Betalytics)".

Usage: python3 -I tools/betalytics/td_card.py DB_DIR OUT_DIR
  Reads DB_DIR/{nflprops,nflresults,tdlog}/*.json and fresh OUT_DIR/nflresults-*.json.
  Writes OUT_DIR/tdlog-<season_week>.json (collection "tdlog") for each week that changed and
  OUT_DIR/tdsum-latest.json (collection "tdsum", doc_id "latest"). Prints JSON with "files", "summary", "record".
Standard library only.
"""
import glob
import json
import os
import sys
from datetime import datetime, timezone

TOP, UNIT = 5, 0.5
TAG = "TD card (Betalytics)"


def load_dir(d, coll):
    return {os.path.splitext(os.path.basename(p))[0]: json.load(open(p)) for p in glob.glob(os.path.join(d, coll, "*.json"))}


def main(db, out):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    stats = {}
    for doc in load_dir(db, "nflresults").values():
        stats.update(doc.get("stats") or {})
    for p in glob.glob(os.path.join(out, "nflresults-*.json")):
        stats.update(json.load(open(p)).get("stats") or {})
    logs = load_dir(db, "tdlog")
    existed = set(logs)
    changed = set()

    # Log: upcoming props in the 5-10 pt edge range, grouped by NFL week, likeliest first, until a week has 5.
    cand = {}
    for gid, doc in load_dir(db, "nflprops").items():
        season, week = gid.split("_")[0], gid.split("_")[1]
        for key, p in (doc.get("props") or {}).items():
            if p.get("mk") != "player_anytime_td" or p.get("side") != "over" or p.get("hit") is None or p.get("mkt") is None:
                continue
            e = (p["hit"] - p["mkt"]) * 100
            if not (5 <= e < 10) or p["t"][:19] <= now:
                continue
            cand.setdefault(f"{season}_{week}", []).append((p["hit"], gid, key, p, e))
    for wk, lst in cand.items():
        doc = logs.setdefault(wk, {"week": wk, "tag": TAG, "plays": []})
        have = {pl["id"] for pl in doc["plays"]}
        lst.sort(key=lambda x: -x[0])
        for hit, gid, key, p, e in lst:
            if len(doc["plays"]) >= TOP:
                break
            pid = f"{gid}|{key}"
            if pid in have:
                continue
            doc["plays"].append({"id": pid, "gid": gid, "pid": p["pid"], "player": p.get("n"), "team": p.get("tm"),
                                 "t": p["t"], "price": p["price"], "hit": round(hit, 4), "edge": round(e, 2),
                                 "u": UNIT, "tag": TAG, "res": None, "logged": now})
            changed.add(wk)

    # Grade.
    for wk, doc in logs.items():
        for pl in doc["plays"]:
            if pl.get("res"):
                continue
            s = (stats.get(pl["gid"]) or {}).get(pl["pid"])
            if s is None or "player_anytime_td" not in s:
                continue
            pl["res"] = "W" if s["player_anytime_td"] > 0 else "L"
            changed.add(wk)

    os.makedirs(out, exist_ok=True)
    files = []
    for wk in sorted(changed):
        p = os.path.join(out, f"tdlog-{wk}.json")
        json.dump(logs[wk], open(p, "w"), indent=1)
        files.append({"doc_id": wk, "file": p, "existed": wk in existed})

    def pay(pl):
        if pl["res"] == "W":
            return pl["u"] * (pl["price"] / 100 if pl["price"] > 0 else 100 / -pl["price"])
        return -pl["u"] if pl["res"] == "L" else 0
    allp = [pl for d in logs.values() for pl in d["plays"]]
    graded = [pl for pl in allp if pl.get("res")]
    w = sum(pl["res"] == "W" for pl in graded); l = len(graded) - w
    units = round(sum(pay(pl) for pl in graded), 2)
    risk = sum(pl["u"] for pl in graded)
    weeks = [{"week": wk, "w": sum(pl["res"] == "W" for pl in d["plays"]), "l": sum(pl["res"] == "L" for pl in d["plays"]),
              "open": sum(1 for pl in d["plays"] if not pl.get("res")), "units": round(sum(pay(pl) for pl in d["plays"] if pl.get("res")), 2)}
             for wk, d in sorted(logs.items())]
    summ = {"updated": now + "Z", "tag": TAG, "rule": "Betalytics anytime-TD overs, edge 5-10 pts, top 5 likeliest per week, 0.5u",
            "w": w, "l": l, "units": units, "roi": round(units / risk, 3) if risk else None, "weeks": weeks,
            "open": [pl for pl in sorted(allp, key=lambda x: x["t"]) if not pl.get("res")]}
    sp = os.path.join(out, "tdsum-latest.json")
    json.dump(summ, open(sp, "w"), indent=1)
    print(json.dumps({"files": files, "summary": {"collection": "tdsum", "doc_id": "latest", "file": sp},
                      "record": f"{w}-{l}, {units:+.2f}u"}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
