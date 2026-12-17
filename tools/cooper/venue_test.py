"""Does a venue-specific home-court edge (altitude + each arena's own history) beat one flat number?

Data: SBR closing spreads and final scores, 2007-08 .. 2020-21 (xlsx files in SBR_DIR).
Test 1 (margins, no market): rolling team ratings (ridge least squares on each season's earlier games,
  refit daily) with one flat home edge -> out-of-sample residuals; then a venue model
  (altitude terms + each home team's shrunk home residual from *earlier seasons only*) fitted
  leave-one-season-out. Compare RMSE on the held-out season.
Test 2 (beyond the market): same venue features against the home team's cover margin vs the
  closing spread, leave-one-season-out, plus an ATS bet test.
Usage: python3 -I venue_test.py SBR_DIR
"""
import glob
import math
import os
import sys
from collections import defaultdict

import numpy as np
import openpyxl

# Home-arena elevation in feet for the high-altitude programs (approximate city elevations);
# every other program is treated as low (500 ft).
ELEV = {"AirForce": 7258, "Wyoming": 7220, "NorthernArizona": 6910, "SouthernUtah": 5840, "Colorado": 5345,
        "DenverU": 5280, "Denver": 5280, "ColoradoState": 5003, "NewMexico": 5150, "UtahState": 4535,
        "UtahSt.": 4535, "MontanaState": 4820, "WeberState": 4300, "UtahU": 4657, "Utah": 4657, "BYU": 4551,
        "UtahValley": 4550, "NorthernColorado": 4675, "No.Colorado": 4675, "IdahoState": 4462, "Nevada": 4505,
        "UTEP": 3740, "NewMexicoState": 3900, "Montana": 3209, "TexasTech": 3256, "BoiseState": 2730,
        "IdahoU": 2579, "Idaho": 2579, "EasternWashington": 2350, "UNLV": 2030, "DixieState": 2860,
        "GrandCanyon": 1100, "Arizona": 2400, "ArizonaState": 1150}


def num(v):
    if v is None:
        return None
    s = str(v).strip().lower()
    if s in ("pk", "pick", "p"):
        return 0.0
    try:
        return float(s)
    except ValueError:
        return None


def load(sbr):
    games = []
    for f in sorted(glob.glob(os.path.join(sbr, "*.xlsx"))):
        season = int(os.path.basename(f)[:4]) + 1
        rows = list(openpyxl.load_workbook(f, read_only=True).active.iter_rows(values_only=True))[1:]
        i = 0
        while i < len(rows) - 1:
            a, h = rows[i], rows[i + 1]
            if a[2] not in ("V", "N") or h[2] not in ("H", "N"):
                i += 1
                continue
            i += 2
            fa, fh, ca, ch = num(a[6]), num(h[6]), num(a[8]), num(h[8])
            if fa is None or fh is None:
                continue
            md = int(a[0])
            day = (md // 100 - 11) % 12 * 31 + md % 100   # season day index (Nov = 0)
            line = None  # home spread (negative = home favored)
            if ca is not None and ch is not None:
                if ch < ca and ch < 60:
                    line = -ch
                elif ca < ch and ca < 60:
                    line = ca
            games.append({"season": season, "day": day, "home": h[3], "away": a[3], "neutral": a[2] == "N",
                          "margin": fh - fa, "line": line})
    return games


def rolling_preds(games, lam=8.0):
    """Out-of-sample prediction for each game from ratings fitted on earlier days of the same season."""
    by_season = defaultdict(list)
    for g in games:
        by_season[g["season"]].append(g)
    for s, gs in by_season.items():
        teams = sorted({g["home"] for g in gs} | {g["away"] for g in gs})
        ix = {t: i for i, t in enumerate(teams)}
        n = len(teams)
        days = sorted({g["day"] for g in gs})
        past = []
        for d in days:
            today = [g for g in gs if g["day"] == d]
            if len(past) > 400:
                # ridge: margin = r_h - r_a + hca*(not neutral)
                A = np.zeros((len(past), n + 1)); y = np.zeros(len(past))
                for k, g in enumerate(past):
                    A[k, ix[g["home"]]] = 1; A[k, ix[g["away"]]] = -1
                    A[k, n] = 0 if g["neutral"] else 1
                    y[k] = g["margin"]
                reg = lam * np.eye(n + 1); reg[n, n] = 0
                sol = np.linalg.solve(A.T @ A + reg, A.T @ y)
                for g in today:
                    g["pred"] = sol[ix[g["home"]]] - sol[ix[g["away"]]] + (0 if g["neutral"] else sol[n])
                    g["hca_flat"] = sol[n]
            past += today
    return games


def features(g, prior):
    eh = ELEV.get(g["home"], 500)
    ea = ELEV.get(g["away"], 500)
    return [max(0.0, eh - 3000) / 1000,                   # home arena above 3,000 ft
            max(0.0, eh - ea - 2000) / 1000,              # visitors climbing 2,000+ ft
            prior.get(g["home"], 0.0)]                    # this arena's shrunk home residual, earlier seasons


def team_prior(train, key, k=25):
    """Each home team's mean residual in the training games, shrunk toward 0 by k games."""
    s = defaultdict(float); c = defaultdict(int)
    for g in train:
        s[g["home"]] += g[key]; c[g["home"]] += 1
    return {t: s[t] / (c[t] + k) for t in s}


def loso(games, key, label, bet=False):
    seasons = sorted({g["season"] for g in games})
    tot0 = tot1 = n = 0
    per = []
    ats = [0, 0]
    coef = []
    for s in seasons:
        train = [g for g in games if g["season"] < s]       # earlier seasons only, so arena history is honest
        test = [g for g in games if g["season"] == s]
        if len(train) < 3000:
            continue
        prior = team_prior(train, key)
        # arena history inside training must itself come from even earlier seasons: fit beta with a
        # prior built from seasons before each training game's season
        X, y = [], []
        for ts in sorted({g["season"] for g in train}):
            pr = team_prior([g for g in train if g["season"] < ts], key)
            for g in train:
                if g["season"] == ts:
                    X.append(features(g, pr)); y.append(g[key])
        X = np.array(X); y = np.array(y)
        X1 = np.c_[np.ones(len(X)), X]
        beta = np.linalg.lstsq(X1, y, rcond=None)[0]
        coef.append(beta)
        Xt = np.array([features(g, prior) for g in test]); yt = np.array([g[key] for g in test])
        p0 = np.full(len(yt), np.mean(y))                   # flat: training mean residual
        p1 = np.c_[np.ones(len(Xt)), Xt] @ beta
        e0 = float(np.mean((yt - p0) ** 2)); e1 = float(np.mean((yt - p1) ** 2))
        per.append((s, len(yt), math.sqrt(e0), math.sqrt(e1)))
        tot0 += e0 * len(yt); tot1 += e1 * len(yt); n += len(yt)
        if bet:
            for g, p in zip(test, p1):
                if abs(p) < 1.5 or g[key] == 0:
                    continue
                ats[0 if (g[key] > 0) == (p > 0) else 1] += 1
    better = sum(1 for x in per if x[3] < x[2])
    cb = np.mean(coef, axis=0)
    print(f"\n{label}")
    print(f"  held-out seasons: {len(per)}, games: {n}")
    print(f"  RMSE flat {math.sqrt(tot0 / n):.3f}  venue {math.sqrt(tot1 / n):.3f}  "
          f"(gain {math.sqrt(tot0 / n) - math.sqrt(tot1 / n):+.3f} pts); venue better in {better}/{len(per)} seasons")
    d = [x[2] ** 2 - x[3] ** 2 for x in per]
    m = np.mean(d); se = np.std(d, ddof=1) / math.sqrt(len(d))
    print(f"  MSE gain per season {m:+.3f} (95% CI {m - 2.2 * se:+.3f} to {m + 2.2 * se:+.3f})")
    print(f"  avg coefficients: intercept {cb[0]:+.2f}, per 1,000 ft above 3,000 {cb[1]:+.2f}, "
          f"per 1,000 ft climbed beyond 2,000 {cb[2]:+.2f}, arena-history weight {cb[3]:+.2f}")
    if bet:
        w, l = ats
        p = w / (w + l) if w + l else 0
        se = math.sqrt(p * (1 - p) / (w + l)) if w + l else 0
        print(f"  ATS when venue model says 1.5+ pts vs the close: {w}-{l} ({p:.1%}, 95% CI {p - 1.96 * se:.1%}-{p + 1.96 * se:.1%}), "
              f"ROI {100 * (w * 100 / 110 - l) / (w + l):+.1f}%")


def main():
    games = load(sys.argv[1])
    print(f"games loaded: {len(games)}, seasons {min(g['season'] for g in games)}-{max(g['season'] for g in games)}")
    rolling_preds(games)
    home = [g for g in games if not g["neutral"] and "pred" in g]
    for g in home:
        g["res"] = g["margin"] - g["pred"]
    print(f"rating-model games with a home team (after early-season warmup): {len(home)}; "
          f"flat home edge averages {np.mean([g['hca_flat'] for g in home]):.2f} pts")
    loso(home, "res", "TEST 1: predicting margins (rolling ratings), venue vs flat home edge")
    mk = [g for g in games if not g["neutral"] and g["line"] is not None]
    for g in mk:
        g["cover"] = g["margin"] + g["line"]
    print(f"\ngames with a closing spread and a home team: {len(mk)}; mean home cover {np.mean([g['cover'] for g in mk]):+.2f}")
    loso(mk, "cover", "TEST 2: beyond the market (home cover margin vs closing spread)", bet=True)
    # simple descriptive check: high-altitude home teams vs the close
    hi = [g for g in mk if ELEV.get(g["home"], 500) >= 4000]
    w = sum(g["cover"] > 0 for g in hi); l = sum(g["cover"] < 0 for g in hi)
    print(f"\n  descriptive: home teams at 4,000+ ft vs the close: {w}-{l} ({w / (w + l):.1%}), avg cover {np.mean([g['cover'] for g in hi]):+.2f}")


if __name__ == "__main__":
    main()
