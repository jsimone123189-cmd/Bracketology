"""Lineup/injury adjustment, COOPER-style, from free box scores (NCAA.com API mirror).

1. Absences: a "regular" (5+ earlier games, played in 70%+ of them, 24+ minutes per game played) who does
   not appear in a game's box score. Feature per game = missing minutes (sum of the regulars' mpg) / 40
   for each side, home minus away.
2. Effect size, fitted on the TRAIN season only (no market): rolling team ratings (ridge on earlier games,
   flat home edge) give each game an out-of-sample predicted margin; regress the residual on the feature.
3. Beyond the market, on the TEST season: home cover margin vs the closing spread (ledger "lines" +
   "atsscores", matched to box scores by date and final score). Does the fitted adjustment predict covers?
   Also an ATS bet test on games where it moves the number by 2+ points, and on first missed games only.
Usage: python3 -I injury_test.py TRAIN.jsonl[,more] TEST.jsonl LEDGER_DB
"""
import glob
import json
import math
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import numpy as np

MIN_GAMES, MIN_SHARE, MIN_MPG = 5, 0.7, 24.0


def load(paths, min_games=15):
    """D-I vs D-I games whose box scores look complete (each side logs 185-300 player-minutes)."""
    games = {}
    for p in paths.split(","):
        for line in open(p):
            g = json.loads(line)
            games[g["id"]] = g
    cnt = defaultdict(int)
    for g in games.values():
        cnt[g["home"]] += 1; cnt[g["away"]] += 1
    out = []
    for g in games.values():
        if cnt[g["home"]] < min_games or cnt[g["away"]] < min_games:
            continue
        g["complete"] = all(185 <= sum(p[1] for p in g["players"][s]) <= 300 for s in ("home", "away"))
        out.append(g)
    return sorted(out, key=lambda g: (g["date"], g["id"]))


def absences(games):
    """Adds g['miss'] = {'home': [(name, mpg, first_miss)], 'away': [...]}, from each team's earlier games only."""
    hist = defaultdict(list)  # team -> list of {name: minutes} for earlier games
    for g in games:
        g["miss"] = {}
        for side in ("home", "away"):
            team = g[side]
            past = hist[team]
            played = {p[0]: p[1] for p in g["players"][side] if p[1] > 0}
            out = []
            if len(past) >= MIN_GAMES and g["complete"]:
                tot = defaultdict(float); cnt = defaultdict(int)
                for pg in past:
                    for n, m in pg.items():
                        tot[n] += m; cnt[n] += 1
                for n in tot:
                    if cnt[n] >= MIN_SHARE * len(past) and tot[n] / cnt[n] >= MIN_MPG and n not in played:
                        first = n in past[-1]          # played last game -> this is the first miss
                        out.append((n, tot[n] / cnt[n], first))
            g["miss"][side] = out
            if g["complete"]:
                hist[team].append(played)
        mh = sum(x[1] for x in g["miss"]["home"]) / 40
        ma = sum(x[1] for x in g["miss"]["away"]) / 40
        g["feat"] = mh - ma            # positive = home team missing more
        g["first"] = any(x[2] for x in g["miss"]["home"] + g["miss"]["away"])
    return games


def rolling(games, lam=8.0):
    teams = sorted({g["home"] for g in games} | {g["away"] for g in games})
    ix = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    days = sorted({g["date"] for g in games})
    past = []
    for d in days:
        today = [g for g in games if g["date"] == d]
        if len(past) > 400:
            A = np.zeros((len(past), n + 1)); y = np.zeros(len(past))
            for k, g in enumerate(past):
                A[k, ix[g["home"]]] = 1; A[k, ix[g["away"]]] = -1; A[k, n] = 1; y[k] = g["hs"] - g["as"]
            reg = lam * np.eye(n + 1); reg[n, n] = 0
            sol = np.linalg.solve(A.T @ A + reg, A.T @ y)
            for g in today:
                g["pred"] = sol[ix[g["home"]]] - sol[ix[g["away"]]] + sol[n]
        past += today
    return games


def match_market(games, db):
    lines, scores = {}, {}
    for f in glob.glob(os.path.join(db, "lines", "*.json")):
        lines.update(json.load(open(f)).get("games", {}))
    for f in glob.glob(os.path.join(db, "atsscores", "*.json")):
        scores.update(json.load(open(f)).get("games", {}))
    def tok(x):
        stop = {"st", "state", "university", "the", "of", "u"}
        return {w for w in x.lower().replace("-", " ").replace(".", "").replace("'", "").split() if w not in stop}
    idx = defaultdict(list)
    for k, g in lines.items():
        sc = scores.get(k)
        if not sc or g.get("sp") is None:
            continue
        et = (datetime.fromisoformat(g["t"].replace("Z", "+00:00")) - timedelta(hours=5)).date().isoformat()
        idx[et].append((g, sc["hs"] - sc["as"]))     # TeamRankings rows store only the margin; hs - as works for both
    out = []
    for g in games:
        th, ta, m = tok(g["home"]), tok(g["away"]), g["hs"] - g["as"]
        hits = []
        for lg, lm in idx.get(g["date"], []):
            lh, la = tok(lg["h"]), tok(lg["a"])
            if th & lh and ta & la and lm == m:
                hits.append(lg["sp"])
            elif th & la and ta & lh and lm == -m:
                hits.append(-lg["sp"])
        if len(hits) != 1:
            continue
        g["line"] = hits[0]                           # home team's spread
        g["cover"] = m + hits[0]
        out.append(g)
    return out


def ci(w, n):
    p = w / n if n else 0
    se = math.sqrt(p * (1 - p) / n) if n else 0
    return p, p - 1.96 * se, p + 1.96 * se


def main():
    train = rolling(absences(load(sys.argv[1])))
    tr = [g for g in train if "pred" in g]
    res = np.array([g["hs"] - g["as"] - g["pred"] for g in tr]); X = np.array([g["feat"] for g in tr])
    beta = float(np.sum(X * res) / np.sum(X * X))
    nz = int(np.sum(X != 0))
    se = float(np.sqrt(np.sum((res - beta * X) ** 2) / (len(X) - 1) / np.sum(X * X)))
    print(f"TRAIN: {len(train)} games, {len(tr)} with pre-game ratings, {nz} with a regular out")
    print(f"  effect: {beta:+.2f} pts of margin per 40 missing minutes (95% CI {beta - 1.96 * se:+.2f} to {beta + 1.96 * se:+.2f})")
    print(f"  i.e. losing a 32-mpg regular costs about {-beta * 32 / 40:.1f} pts vs the team's rating")
    rmse0 = math.sqrt(np.mean(res ** 2)); rmse1 = math.sqrt(np.mean((res - beta * X) ** 2))
    print(f"  in-sample RMSE {rmse0:.3f} -> {rmse1:.3f}")

    test = absences(load(sys.argv[2], min_games=6))
    rolling(test)
    tp = [g for g in test if "pred" in g]
    if tp:
        r = np.array([g["hs"] - g["as"] - g["pred"] for g in tp]); x = np.array([g["feat"] for g in tp])
        print(f"\nTEST season, no market ({len(tp)} games with ratings, {int(np.sum(x != 0))} with a regular out):")
        print(f"  RMSE ratings only {math.sqrt(np.mean(r ** 2)):.3f} -> with train-fitted adjustment {math.sqrt(np.mean((r - beta * x) ** 2)):.3f}")
    mk = match_market(test, sys.argv[3])
    print(f"\nTEST season vs the closing spread: {len(mk)} games matched to ledger lines")
    aff = [g for g in mk if g["feat"] != 0]
    c = np.array([g["cover"] for g in mk]); x = np.array([g["feat"] for g in mk])
    print(f"  games with a regular out: {len(aff)}")
    if aff:
        ca = np.array([g["cover"] for g in aff]); xa = np.array([g["feat"] for g in aff])
        b2 = float(np.sum(xa * ca) / np.sum(xa * xa))
        se2 = float(np.sqrt(np.sum((ca - b2 * xa) ** 2) / max(1, len(xa) - 1) / np.sum(xa * xa)))
        print(f"  cover margin vs missing minutes: {b2:+.2f} pts per 40 min (95% CI {b2 - 1.96 * se2:+.2f} to {b2 + 1.96 * se2:+.2f}); "
              f"0 = the market already prices it")
        print(f"  RMSE of cover: market alone {math.sqrt(np.mean(c ** 2)):.3f}, market + adjustment {math.sqrt(np.mean((c - beta * x) ** 2)):.3f}")
    for label, pool in (("all games with a regular out", aff), ("first game a regular misses", [g for g in aff if g["first"]])):
        for th in (1.0, 2.0, 3.0):
            w = l = 0
            for g in pool:
                adj = beta * g["feat"]          # expected home cover if the market ignored the absence
                if abs(adj) < th or g["cover"] == 0:
                    continue
                if (g["cover"] > 0) == (adj > 0):
                    w += 1
                else:
                    l += 1
            if w + l:
                p, lo, hi = ci(w, w + l)
                print(f"  ATS, {label}, adjustment {th:g}+ pts: {w}-{l} ({p:.1%}, 95% CI {lo:.1%}-{hi:.1%}), "
                      f"ROI {100 * (w * 100 / 110 - l) / (w + l):+.1f}%")


if __name__ == "__main__":
    main()
