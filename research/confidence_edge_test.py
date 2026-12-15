"""Owner question 2026-12-15: if he adjusts by our confidence ratings, does that beat the Bracket Matrix consensus?
Retrospective only. The Matrix consensus here stands in for 'the crowd'; it is never a model input.
Selection Sunday, v2.0 held out by season (2019, 2021-26), Matrix scoring.
  model                 : v2.0 alone
  consensus             : the Matrix column (the consensus bracket itself)
  model, low->consensus : v2.0, but teams under the confidence cutoff take the consensus line (the 'adjust here and there' plan)
  consensus, high->model: the consensus, but where v2.0 is at least that confident on a different line, keep v2.0's line
Seeds only for teams both have in the field; field picks stay as each base bracket has them."""
import sys; sys.path.insert(0, "research")
import statistics, matrix_full
from bracketology import history, model, project
from bracketology.features import build_year
from bracketology.sources import bracketmatrix as bm
from bracketology.teams import key
Y = sorted(history.SELECTION_SUNDAY); CUTS = (.3, .5, .7)
res = {}
for h in Y:
    m = model.Model().fit(project.training_rows(exclude={h})); rows = model.prepare(build_year(h)); m.score(rows)
    f, _ = model.choose_field(rows, h, project_autos=False); o = model.assign_lines(f, h); project.confidence(o, h)
    off = {r["key"]: r["seed"] for r in rows if r["in_field"]}; V = {r["key"]: r["line"] for r in o}; C = {r["key"]: r["confidence"] for r in o}
    subs = matrix_full.submissions(h); M = {key(t): l for t, l in subs["MATRIX"].items()} if "MATRIX" in subs else None
    if M is None: print(h, "no MATRIX column", list(subs)[:5]); continue
    s = lambda L: bm.score(L, off)["score"]
    row = {"model": s(V), "consensus": s(M)}
    for c in CUTS:
        row[f"model, conf<{c} -> consensus"] = s({k: (M[k] if k in M and C[k] < c else v) for k, v in V.items()})
        row[f"consensus, conf>={c} -> model"] = s({k: (V[k] if k in V and C[k] >= c else v) for k, v in M.items()})
    res[h] = row; print(h, row, flush=True)
print("\nAverage over seasons, and seasons beating the consensus:")
for n in next(iter(res.values())):
    v = [res[h][n] for h in res]; d = [res[h][n] - res[h]["consensus"] for h in res]
    print(f"  {n:34} {statistics.mean(v):6.1f}   vs consensus {statistics.mean(d):+5.1f}   better {sum(x > 0 for x in d)}, worse {sum(x < 0 for x in d)}")
