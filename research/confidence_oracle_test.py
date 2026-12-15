"""Owner questions 2026-12-15 (retrospective only, Selection Sunday, v2.0 held out by season, Matrix scoring):
 1. Calibration: when v2.0 says X% chance of exactly this line, how often is it exactly right?
 2. Ceiling: if the owner fixes EVERY team under a confidence cutoff perfectly (true line; a wrongly picked team is swapped for the
    right team at its true line) and nothing else changes, what does the bracket score vs the Matrix consensus?"""
import sys; sys.path.insert(0, "research")
import statistics, matrix_full
from bracketology import history, model, project
from bracketology.features import build_year
from bracketology.sources import bracketmatrix as bm
from bracketology.teams import key
Y = sorted(history.SELECTION_SUNDAY); BINS = [(0, .1), (.1, .2), (.2, .3), (.3, .4), (.4, .5), (.5, .6), (.6, .7), (.7, .8), (.8, .9), (.9, 1.01)]
cal = {b: [] for b in BINS}; res = {}; nlow = {}
for h in Y:
    m = model.Model().fit(project.training_rows(exclude={h})); rows = model.prepare(build_year(h)); m.score(rows)
    f, _ = model.choose_field(rows, h, project_autos=False); o = model.assign_lines(f, h); project.confidence(o, h)
    off = {r["key"]: r["seed"] for r in rows if r["in_field"]}; V = {r["key"]: r["line"] for r in o}; C = {r["key"]: r["confidence"] for r in o}
    for k, c in C.items():
        cal[next(b for b in BINS if b[0] <= c < b[1])].append((c, off.get(k) == V[k]))
    M = {key(t): l for t, l in matrix_full.submissions(h)["MATRIX"].items()}
    s = lambda L: bm.score(L, off)["score"]; row = {"model": s(V), "consensus": s(M)}
    missing = sorted((k for k in off if k not in V), key=lambda k: off[k])
    for cut in (.3, .5, .7):
        L = dict(V); low = [k for k in V if C[k] < cut]; spare = list(missing)
        for k in low:
            if k in off: L[k] = off[k]
            elif spare: del L[k]; t = spare.pop(0); L[t] = off[t]      # wrong team out, a right team in at its true line
            else: del L[k]
        row[f"oracle fix conf<{cut}"] = s(L); nlow.setdefault(cut, []).append(len(low))
    res[h] = row; print(h, row, flush=True)
print("\n1. Calibration (all seasons pooled): stated chance vs how often exactly right")
for b, v in cal.items():
    if v: print(f"   {b[0]:.0%}-{min(b[1],1):.0%}: {len(v):3d} teams, stated avg {statistics.mean(c for c, _ in v):.0%}, actually exact {statistics.mean(x for _, x in v):.0%}")
print("\n2. Scores, average over seasons and vs consensus")
for n in next(iter(res.values())):
    v = [res[h][n] for h in res]; d = [res[h][n] - res[h]["consensus"] for h in res]
    print(f"   {n:24} {statistics.mean(v):6.1f}  vs consensus {statistics.mean(d):+5.1f}  better {sum(x > 0 for x in d)}/7")
for c, v in nlow.items(): print(f"   teams under {c:.0%} per season: {statistics.mean(v):.1f}")
