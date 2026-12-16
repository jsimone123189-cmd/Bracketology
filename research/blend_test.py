"""docs/49: which in-season outside-rank blend best predicts the committee's Selection Sunday S-curve?
Run: PYTHONPATH=src .venv/bin/python research/blend_test.py
Inputs: archived Warren Nolan pages in private/research/blend_test/wn (existing Internet Archive copies), cached game logs, data/history."""
import glob, json, os, statistics
from datetime import datetime
import numpy as np
from bracketology import fieldformat, metrics, model, project
from bracketology.sources import torvik, warrennolan
from bracketology.teams import key

WN = "private/research/blend_test/wn"
PRIMARY = {2023: "20221208191432", 2024: "20231204055913", 2025: "20250117180029", 2026: "20251202220245"}
SECONDARY = {2022: "20220218165048"}
POWER = ("ACC", "B12", "BE", "B10", "SEC")
CAND = {
    "A current (NET BPI KP TRK WAB)": ("r_net", "r_bpi", "r_kp", "r_trk", "r_wab"),
    "B all seven": ("r_net", "r_kpi", "r_sor", "r_wab", "r_bpi", "r_kp", "r_trk"),
    "C swap BPI->SOR": ("r_net", "r_sor", "r_kp", "r_trk", "r_wab"),
    "x resume (NET KPI SOR WAB)": ("r_net", "r_kpi", "r_sor", "r_wab"),
    "x predictive (BPI KP TRK)": ("r_bpi", "r_kp", "r_trk"),
    "x NET only": ("r_net",),
    "x WAB only (2026-12-15 owner question)": ("r_wab",),
    "x A with WAB counted twice": ("r_net", "r_bpi", "r_kp", "r_trk", "r_wab", "r_wab"),
    "x NET + WAB": ("r_net", "r_wab"),
}

def asof_rows(season, stamp):
    day = datetime.strptime(stamp[:8], "%Y%m%d").strftime("%Y-%m-%d")
    wn = {key(r["team"]): r for r in warrennolan.parse(open(f"{WN}/{season}_{stamp}.html", encoding="utf-8", errors="replace").read())}
    games = torvik.collect_games(season, ttl=10**10)["rows"]          # cached copy only (ttl never expires): no new request
    for g in games:
        g["team_key"], g["opp_key"] = key(g["team"]), key(g["opp"]); m, d, y = g["date"].split("/")
        g["date_iso"] = f"20{y}-{int(m):02d}-{int(d):02d}"
    universe = set(wn)
    first = metrics.compute(games, {k: 100 for k in universe}, day)
    ranks = {k: wn[k].get("r_net") or first[k]["rating_rank"] for k in universe}
    M = metrics.compute(games, ranks, day)
    rec, lg = {}, {}
    for g in metrics._games(games, {k: 0 for k in universe}, day):
        for t, won in ((g["team_key"], g["win"]), (g["opp_key"], not g["win"])):
            w, l = rec.get(t, (0, 0)); rec[t] = (w + won, l + (not won))
    for g in games:
        if g["team_key"] in universe and g["date_iso"] <= day: lg.setdefault(g["team_key"], g["conf"])
    rows = []
    for k in universe:
        w, l = rec.get(k, (0, 0))
        rows.append({"key": k, "team": wn[k]["team"], "year": season, "net": ranks[k], "w": w, "l": l, "lg": lg.get(k, ""), "champ": False,
                     "is_power": 1.0 if lg.get(k) in POWER else 0.0, **M[k], **{c: v for c, v in wn[k].items() if c.startswith("r_")}})
    return rows, day

def truth(season):
    F = {r["key"]: r for r in json.load(open(f"data/features/{season}.json"))}
    seq = json.load(open("data/history/scurve.json"))[str(season)]
    if F.get(seq[-1], {}).get("seed", 99) <= 2: seq = [seq[-1]] + seq[:-1]
    slots = fieldformat.format_for(season).slots
    line = {k: slots[i] for i, k in enumerate(seq)}
    atl = {k for k, r in F.items() if r.get("in_field") and not r.get("champ")}
    champs = {k for k, r in F.items() if r.get("champ")}
    return line, atl, champs, slots

def evaluate(order, line, atl, champs, slots):
    field = [k for k in order if k in line]
    seed_err = statistics.mean(abs(slots[i] - line[k]) for i, k in enumerate(field))
    pool = [k for k in order if k not in champs]
    missed = len(atl - set(pool[:len(atl)]))
    lost = len(set(line) - set(order))
    return seed_err, missed, lost

def run(season, stamp, mdl_cache):
    rows, day = asof_rows(season, stamp)
    if season not in mdl_cache:
        mdl_cache[season] = model.Model().fit(project.training_rows(exclude=(season,)))
    model.prepare(rows); mdl_cache[season].score(rows)
    by_model = sorted(rows, key=lambda r: -r["rank_score"])
    for i, r in enumerate(by_model): r["model_pos"] = i + 1
    for i, r in enumerate(sorted(rows, key=lambda r: -r["wab"])): r["own_wab_rank"] = i + 1
    line, atl, champs, slots = truth(season)
    have = {c for c in ("r_net", "r_kpi", "r_sor", "r_wab", "r_bpi", "r_kp", "r_trk") if any(c in r for r in rows)}
    res = {}
    for name, cols in CAND.items():
        for w in ((0.8,) if not name.startswith("A") else (0.8, 0.5, 0.0, 1.0)):
            for r in rows:
                vals = [r[c] for c in cols if c in r] + ([r["own_wab_rank"]] if "r_wab" in cols and "r_wab" not in have else [])
                o = statistics.median(vals) if vals else r["model_pos"]
                r["_b"] = (1 - w) * r["model_pos"] + w * o
            order = [r["key"] for r in sorted(rows, key=lambda r: (r["_b"], r["model_pos"]))]
            res[name if w == 0.8 else f"x A with model weight {1 - w:.1f}"] = evaluate(order, line, atl, champs, slots)
    return day, sorted(have), res

if __name__ == "__main__":
    cache, table = {}, {}
    for group, seasons in (("PRIMARY", PRIMARY), ("SECONDARY", SECONDARY)):
        print(f"\n===== {group} =====")
        for season, stamp in seasons.items():
            day, have, res = run(season, stamp, cache)
            print(f"\n{season} as of {day}  columns on page: {', '.join(c[2:] for c in have)}" + ("" if "r_wab" in have else "  (WAB = model's own WAB rank)"))
            print(f"  {'candidate':38} {'seed-line error':>15} {'at-large misses':>16} {'field teams unranked':>21}")
            for name, (e, m, l) in res.items():
                print(f"  {name:38} {e:15.3f} {m:16d} {l:21d}")
            if group == "PRIMARY": table[season] = res
    print("\n===== PRIMARY SUMMARY (pass rule, docs/49) =====")
    names = list(next(iter(table.values())))
    A = names[0]
    for n in names:
        errs = [table[s][n][0] for s in table]; miss = sum(table[s][n][1] for s in table)
        better = sum(table[s][n][0] < table[s][A][0] for s in table)
        print(f"  {n:38} avg error {statistics.mean(errs):.3f}  per season {' '.join(f'{e:.2f}' for e in errs)}  misses {miss:2d}  better than A in {better}/4")
    for n in [x for x in names if x.startswith(('B ', 'C '))]:
        errs = [table[s][n][0] for s in table]; ok = (statistics.mean(errs) < statistics.mean(table[s][A][0] for s in table)
              and sum(table[s][n][0] < table[s][A][0] for s in table) >= 3 and sum(table[s][n][1] for s in table) <= sum(table[s][A][1] for s in table))
        print(f"  PASS RULE {n}: {'PASS' if ok else 'fail'}")

def matrix_check():
    """Scoring only: how well did the Bracket Matrix's December consensus predict the final seeds? Never an input."""
    from bracketology.sources import bracketmatrix as bm
    print("\n===== Bracket Matrix December consensus, same metric (scoring only, not an input) =====")
    for season, f in sorted((int(os.path.basename(p)[:4]), p) for p in glob.glob("private/research/blend_test/bm/*.html")):
        import html as H, re
        t = open(f, encoding="utf-8", errors="replace").read(); raw = {}
        for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
            c = [H.unescape(re.sub(r"<[^>]+>|&nbsp;|\s+", " ", x)).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
            if len(c) > 5 and re.match(r"^\d+$", c[0] or "") and re.match(r"^[\d.]+$", c[3] or "") and re.match(r"^\d+$", c[4] or ""):
                raw[c[1]] = (float(c[3]), int(c[4]))
        n = max(v[1] for v in raw.values()); mx = {"n_brackets": n}
        cons = {key(t): avg * (c / n) + 17.0 * (1 - c / n) for t, (avg, c) in raw.items()}
        line, atl, champs, slots = truth(season)
        F = {r["key"] for r in json.load(open(f"data/features/{season}.json"))}
        order = sorted(F | set(cons), key=lambda k: cons.get(k, 17.5))
        field = [k for k in order if k in line]
        e = statistics.mean(abs(slots[i] - line[k]) for i, k in enumerate(field))
        print(f"  {season} ({os.path.basename(f)[5:13]}, {mx['n_brackets']} brackets): seed-line error {e:.3f}   teams matched {len(set(cons) & set(line))}/68")

if __name__ == "__main__":
    matrix_check()

def fair_check():
    """Same teams only: final-field teams that the December Matrix also listed. Both orders rank just those teams."""
    import html as H, re
    print("\n===== Fair comparison: teams in both the December Matrix field and the real field (Matrix = scoring only) =====")
    cache = {}
    stamps = dict(PRIMARY)
    for season, f in sorted((int(os.path.basename(p)[:4]), p) for p in glob.glob("private/research/blend_test/bm/*.html")):
        t = open(f, encoding="utf-8", errors="replace").read(); raw = {}
        for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
            c = [H.unescape(re.sub(r"<[^>]+>|&nbsp;|\s+", " ", x)).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
            if len(c) > 5 and re.match(r"^\d+$", c[0] or "") and re.match(r"^[\d.]+$", c[3] or "") and re.match(r"^\d+$", c[4] or ""):
                raw[key(c[1])] = float(c[3])
        line, atl, champs, slots = truth(season)
        common = [k for k in line if k in raw]
        # real lines among the common teams, re-dealt in real S-curve order so both are judged on the same slots
        real_order = sorted(common, key=lambda k: (line[k], json.load(open("data/history/scurve.json"))[str(season)].index(k) if k in json.load(open("data/history/scurve.json"))[str(season)] else 99))
        rl = {k: line[k] for k in common}
        def err(order): 
            o = [k for k in order if k in rl]
            target = sorted(rl.values())
            return statistics.mean(abs(target[i] - rl[k]) for i, k in enumerate(o))
        rows, day = asof_rows(season, stamps[season])
        if season not in cache: cache[season] = model.Model().fit(project.training_rows(exclude=(season,)))
        model.prepare(rows); cache[season].score(rows)
        for i, r in enumerate(sorted(rows, key=lambda r: -r["rank_score"])): r["model_pos"] = i + 1
        for i, r in enumerate(sorted(rows, key=lambda r: -r["wab"])): r["own_wab_rank"] = i + 1
        have = {c for c in ("r_wab",) if any(c in r for r in rows)}
        for r in rows:
            v = [r[c] for c in CAND["A current (NET BPI KP TRK WAB)"] if c in r] + ([r["own_wab_rank"]] if not have else [])
            r["_b"] = 0.2 * r["model_pos"] + 0.8 * statistics.median(v)
        ours = [r["key"] for r in sorted(rows, key=lambda r: r["_b"])]
        mtx = sorted(common, key=lambda k: raw[k])
        print(f"  {season}: {len(common)} teams | our blend A (as of {day}) {err(ours):.3f} | Matrix (page {os.path.basename(f)[5:13]}) {err(mtx):.3f}")

if __name__ == "__main__":
    fair_check()
