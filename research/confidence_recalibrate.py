"""Owner request 2026-12-15: recalibrate confidence so a stated X% is exactly right X% of the time, then rerun the
review tests at cutoffs 50/45/40/35%. Leave-one-season-out: each season's calibration is fitted on the other six only.
Calibration = logistic regression of 'exactly right' on logit(raw confidence) (Platt scaling). Retrospective only."""
import sys; sys.path.insert(0, "research")
import math, statistics, json, matrix_full
import numpy as np
from sklearn.linear_model import LogisticRegression
from bracketology import history, model, project
from bracketology.features import build_year
from bracketology.sources import bracketmatrix as bm
from bracketology.teams import key
Y = sorted(history.SELECTION_SUNDAY); CUTS = (.5, .45, .4, .35)
lg = lambda c: math.log(max(c, 1e-4) / max(1 - c, 1e-4))
D = {}
for h in Y:
    m = model.Model().fit(project.training_rows(exclude={h})); rows = model.prepare(build_year(h)); m.score(rows)
    f, _ = model.choose_field(rows, h, project_autos=False); o = model.assign_lines(f, h); project.confidence(o, h)
    off = {r["key"]: r["seed"] for r in rows if r["in_field"]}
    D[h] = {"V": {r["key"]: r["line"] for r in o}, "C": {r["key"]: r["raw_confidence"] for r in o}, "off": off,
            "M": {key(t): l for t, l in matrix_full.submissions(h)["MATRIX"].items()}}
    print("built", h, flush=True)
def fit(seasons):
    X = [[lg(c)] for h in seasons for k, c in D[h]["C"].items()]; y = [int(D[h]["off"].get(k) == D[h]["V"][k]) for h in seasons for k in D[h]["C"]]
    return LogisticRegression(C=1e6).fit(X, y)
for h in Y:
    cal = fit([s for s in Y if s != h]); D[h]["N"] = {k: float(cal.predict_proba([[lg(c)]])[0, 1]) for k, c in D[h]["C"].items()}
full = fit(Y); print(f"\nCalibration fitted on all 7 seasons (for live use): intercept {full.intercept_[0]:.4f}, slope {full.coef_[0][0]:.4f}")
BINS = [(0, .3), (.3, .4), (.4, .5), (.5, .6), (.6, .7), (.7, .8), (.8, .9), (.9, 1.01)]
for name, f in (("OLD (raw)", "C"), ("NEW (recalibrated, held out)", "N")):
    pts = [(D[h][f][k], int(D[h]["off"].get(k) == D[h]["V"][k])) for h in Y for k in D[h]["V"]]
    print(f"\n{name}: Brier {statistics.mean((c - x) ** 2 for c, x in pts):.4f}")
    for b in BINS:
        v = [(c, x) for c, x in pts if b[0] <= c < b[1]]
        if v: print(f"   {b[0]:.0%}-{min(b[1], 1):.0%}: {len(v):3d} teams, stated {statistics.mean(c for c, _ in v):.0%}, actually exact {statistics.mean(x for _, x in v):.0%}")
def oracle(V, off, low):
    L = dict(V); spare = sorted((k for k in off if k not in V), key=lambda k: off[k])
    for k in low:
        if k in off: L[k] = off[k]
        elif spare: del L[k]; t = spare.pop(0); L[t] = off[t]
        else: del L[k]
    return L
print("\nScores (average of 7 seasons; consensus = Matrix column)")
res = {}
for h in Y:
    d = D[h]; s = lambda L: bm.score(L, d["off"])["score"]; r = {"model": s(d["V"]), "consensus": s(d["M"])}
    for f, tag in (("C", "old"), ("N", "new")):
        for cut in CUTS:
            low = [k for k in d["V"] if d[f][k] < cut]
            r[f"{tag} <{cut:.0%} perfect fix"] = s(oracle(d["V"], d["off"], low))
            r[f"{tag} <{cut:.0%} -> consensus"] = s({k: (d["M"][k] if k in d["M"] and d[f][k] < cut else v) for k, v in d["V"].items()})
            r[f"{tag} <{cut:.0%} teams"] = len(low)
            r[f"{tag} <{cut:.0%} already exact"] = sum(d["off"].get(k) == d["V"][k] for k in low)
    res[h] = r
for n in res[Y[0]]:
    v = [res[h][n] for h in Y]
    if n.endswith("teams") or n.endswith("exact"): print(f"   {n:30} {statistics.mean(v):5.1f} per season"); continue
    dd = [res[h][n] - res[h]["consensus"] for h in Y]
    print(f"   {n:30} {statistics.mean(v):6.1f}  vs consensus {statistics.mean(dd):+5.1f}  better {sum(x > 0 for x in dd)}/7  worst {min(dd):+d}")
