"""Download D-I men's box scores (player minutes) from the public NCAA.com API mirror.

Usage: python3 -I fetch_boxscores.py START END OUT.jsonl     (dates YYYY-MM-DD, inclusive)
One JSON line per game: {id, date, home, away, hs, as, players: {home: [[name, min, starter, pts]], away: [...]}}
Resumes: games already in OUT are skipped. About 2.5 requests/second (the mirror allows 5).
"""
import json
import os
import sys
import time
import urllib.request
from datetime import date, timedelta

API = "https://ncaa-api.henrygd.me"
UA = {"User-Agent": "BracketologyResearch/1.0 (personal research; low rate)"}


def get(path, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(API + path, headers=UA)
            return json.load(urllib.request.urlopen(req, timeout=40))
        except Exception:
            time.sleep(2 + 3 * i)
    return None


def main():
    start, end, out = date.fromisoformat(sys.argv[1]), date.fromisoformat(sys.argv[2]), sys.argv[3]
    done = set()
    if os.path.exists(out):
        for line in open(out):
            try:
                done.add(json.loads(line)["id"])
            except Exception:
                pass
    f = open(out, "a")
    d = start
    while d <= end:
        sb = get(f"/scoreboard/basketball-men/d1/{d.year}/{d.month:02d}/{d.day:02d}/all-conf")
        time.sleep(0.4)
        for g in (sb or {}).get("games", []):
            g = g["game"]
            gid = g["gameID"]
            if gid in done or g.get("gameState") != "final":
                continue
            b = get(f"/game/{gid}/boxscore")
            time.sleep(0.4)
            if not b or "teamBoxscore" not in b:
                continue
            side = {t["teamId"]: ("home" if t["isHome"] else "away") for t in b["teams"]}
            name = {("home" if t["isHome"] else "away"): t["seoname"] for t in b["teams"]}
            pl = {"home": [], "away": []}
            for tb in b["teamBoxscore"]:
                s = side.get(str(tb["teamId"]))
                if not s:
                    continue
                for p in tb.get("playerStats", []):
                    raw = str(p.get("minutesPlayed") or "0")
                    try:  # "21.5" or "21:30"
                        mins = float(raw) if ":" not in raw else int(raw.split(":")[0]) + int(raw.split(":")[1]) / 60
                    except ValueError:
                        mins = 0.0
                    pl[s].append([f"{p.get('firstName', '')} {p.get('lastName', '')}".strip(), mins,
                                  bool(p.get("starter")), int(p.get("points") or 0)])
            rec = {"id": gid, "date": d.isoformat(), "home": name.get("home"), "away": name.get("away"),
                   "hs": int(g["home"]["score"] or 0), "as": int(g["away"]["score"] or 0), "players": pl}
            f.write(json.dumps(rec) + "\n")
            f.flush()
            done.add(gid)
        d += timedelta(days=1)


if __name__ == "__main__":
    main()
