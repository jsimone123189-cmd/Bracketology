"""Follow-up to docs/49 (owner question 2026-12-15, St. John's): median vs mean of the five outside ranks in the December blend.
Same archived inputs and scoring as docs/49 (seed-line error vs the real S-curve, plus at-large misses from the blended order)."""
import statistics, sys
sys.path.insert(0, "research")
from blend_test import PRIMARY, SECONDARY, asof_rows, truth, evaluate
from bracketology import model, project
COLS = ("r_net", "r_bpi", "r_kp", "r_trk", "r_wab")
AGG = {"median (live)": statistics.median, "mean": statistics.mean,
       "trimmed mean (drop hi+lo)": lambda v: statistics.mean(sorted(v)[1:-1]) if len(v) >= 4 else statistics.mean(v),
       "mean of log ranks": lambda v: statistics.mean(__import__("math").log(x) for x in v)}
tot = {}
for season, stamp in {**PRIMARY, **SECONDARY}.items():
    rows, day = asof_rows(season, stamp)
    mdl = model.Model().fit(project.training_rows(exclude=(season,))); model.prepare(rows); mdl.score(rows)
    for i, r in enumerate(sorted(rows, key=lambda r: -r["rank_score"])): r["model_pos"] = i + 1
    for i, r in enumerate(sorted(rows, key=lambda r: -r["wab"])): r["own_wab_rank"] = i + 1
    line, atl, champs, slots = truth(season); print(f"{season} as of {day}")
    for name, f in AGG.items():
        for r in rows:
            v = [r[c] for c in COLS if c in r] or [r["model_pos"]]
            if "r_wab" not in r: v = v + [r["own_wab_rank"]]
            o = f(v)
            if name.startswith("mean of log"):   # back to a rank-like position by ranking the log-mean
                r["_o"] = o
            else: r["_o"] = o
        pos = {r["key"]: i + 1 for i, r in enumerate(sorted(rows, key=lambda r: r["_o"]))}
        for r in rows: r["_b"] = 0.2 * r["model_pos"] + 0.8 * pos[r["key"]]
        e, m, l = evaluate([r["key"] for r in sorted(rows, key=lambda r: (r["_b"], r["model_pos"]))], line, atl, champs, slots)
        print(f"   {name:28} seed-line error {e:.3f}  at-large misses {m}")
        if season in PRIMARY: tot.setdefault(name, []).append((e, m))
print("PRIMARY 4 seasons:")
for n, v in tot.items(): print(f"   {n:28} avg error {statistics.mean(e for e, _ in v):.3f}  misses {sum(m for _, m in v)}  per season {' '.join(f'{e:.2f}' for e, _ in v)}")
