"""Follow-up to docs/49: should the December outside-rank blend also pick the at-large field, not just the order?
Live code (model.choose_field) picks at-larges by v2.0 p_in; docs/49 scored at-large misses from the blended order.
Same archived December inputs as docs/49. Scored against the real Selection Sunday at-large field (auto bids removed)."""
import statistics, sys
sys.path.insert(0, "research")
from blend_test import PRIMARY, SECONDARY, asof_rows, truth
from bracketology import model, project

def misses(order, atl, champs):
    pool = [k for k in order if k not in champs]
    return len(atl - set(pool[:len(atl)]))

cache, tot = {}, {}
for season, stamp in {**PRIMARY, **SECONDARY}.items():
    rows, day = asof_rows(season, stamp)
    cache[season] = model.Model().fit(project.training_rows(exclude=(season,)))
    model.prepare(rows); cache[season].score(rows)
    for i, r in enumerate(sorted(rows, key=lambda r: -r["rank_score"])): r["model_pos"] = i + 1
    line, atl, champs, slots = truth(season)
    orders = {}
    orders["field by p_in (live now)"] = [r["key"] for r in sorted(rows, key=lambda r: -r["p_in"])]
    orders["field by model order"] = [r["key"] for r in sorted(rows, key=lambda r: r["model_pos"])]
    for r in rows:
        vals = [r[c] for c in ("r_net", "r_bpi", "r_kp", "r_trk", "r_wab") if c in r]
        r["_b"] = 0.2 * r["model_pos"] + 0.8 * (statistics.median(vals) if vals else r["model_pos"])
    orders["field by 80/20 blend"] = [r["key"] for r in sorted(rows, key=lambda r: (r["_b"], r["model_pos"]))]
    print(f"{season} as of {day}: {len(atl)} real at-larges")
    for n, o in orders.items():
        m = misses(o, atl, champs); print(f"   {n:28} misses {m}")
        if season in PRIMARY: tot[n] = tot.get(n, 0) + m
print("PRIMARY totals (4 seasons):", tot)
