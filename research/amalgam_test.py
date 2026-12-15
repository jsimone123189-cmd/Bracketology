"""Retrospective research only (Bracket Matrix brackets are never a model input): do the consistently best Bracket Matrix
entries stay best, and does blending a few top entries beat any one of them?
Top entries for season Y are chosen ONLY from seasons before Y (no future information). Scored with the Matrix formula.
Inputs: final Matrix pages already cached in data/raw (2019, 2021-26)."""
import re, statistics
from bracketology import fieldformat
from bracketology.sources import bracketmatrix as bm

SEASONS = [2019, 2021, 2022, 2023, 2024, 2025, 2026]

def load(y):
    t = open(f"data/raw/matrix_{y}.html", encoding="utf-8", errors="replace").read()
    d = bm.parse(t); rows = [bm._cells(r) for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)]
    hdr = next(r for r in rows if len(r) > 10 and "RESULTS" in r[1]); sites = {i: n for i, n in enumerate(hdr) if i >= 5 and n and n != "MATRIX"}
    picks = {n: {} for n in sites.values()}
    for r in rows:   # every listed team, including OTHER AT-LARGES / OTHER AUTOMATIC QUALIFIERS (wrong picks count too)
        if len(r) > 6 and r[1] and re.fullmatch(r"\d+\.\d+", r[3] or ""):
            for i, n in sites.items():
                if i < len(r) and re.fullmatch(r"\d{1,2}", r[i] or ""): picks[n][r[1]] = int(r[i])
    picks = {n: p for n, p in picks.items() if len(p) >= 60}
    return picks, d["official"]

def pct(score, all_scores): return sum(s < score for s in all_scores) / len(all_scores)

def amalgam(brackets, y):
    slots = fieldformat.format_for(y).slots; N = len(slots); k = len(brackets); agg = {}
    for b in brackets:
        for team, s in b.items(): agg.setdefault(team, []).append(s)
    order = sorted(agg, key=lambda t: (-len(agg[t]) / k, statistics.mean(agg[t])))[:N]
    order.sort(key=lambda t: statistics.mean(agg[t]))
    return {t: slots[i] for i, t in enumerate(order)}

data = {y: load(y) for y in SEASONS}
scores = {y: {n: bm.score(p, data[y][1])["score"] for n, p in data[y][0].items()} for y in SEASONS}
P = {y: {n: pct(s, list(scores[y].values())) for n, s in scores[y].items()} for y in SEASONS}
for y in SEASONS: print(f"{y}: {len(scores[y])} entries, best {max(scores[y].values())}, median {statistics.median(scores[y].values())}")

print("\n== Do top entries stay top? (percentile this season vs mean percentile in all earlier seasons, entries with 2+ earlier) ==")
for i, y in enumerate(SEASONS[2:], 2):
    prior = SEASONS[:i]; xs, ys = [], []
    for n in scores[y]:
        h = [P[p][n] for p in prior if n in P[p]]
        if len(h) >= 2: xs.append(statistics.mean(h)); ys.append(P[y][n])
    print(f"  {y}: {len(xs)} entries, correlation {float(__import__('numpy').corrcoef(xs, ys)[0, 1]):.2f}")

print("\n== Out-of-sample blends: top-k chosen from earlier seasons only (2+ earlier seasons, entered this season) ==")
print("   cells = score (percentile among this season's entries)")
K = (1, 3, 5, 9, 15)
res = {k: [] for k in K}; res["each of top-5 alone (avg)"] = []; res["all entries blended"] = []; res["best entry (hindsight)"] = []; res["median entry"] = []
for i, y in enumerate(SEASONS[2:], 2):
    prior = SEASONS[:i]; cand = []
    for n in scores[y]:
        h = [P[p][n] for p in prior if n in P[p]]
        if len(h) >= 2: cand.append((statistics.mean(h), n))
    cand.sort(reverse=True); allsc = list(scores[y].values()); line = [f"{y}:"]
    for k in K:
        s = bm.score(amalgam([data[y][0][n] for _, n in cand[:k]], y), data[y][1])["score"]; res[k].append((s, pct(s, allsc)))
        line.append(f"top{k} {s} ({pct(s, allsc):.0%})")
    avg5 = statistics.mean(scores[y][n] for _, n in cand[:5]); res["each of top-5 alone (avg)"].append((avg5, pct(avg5, allsc)))
    s = bm.score(amalgam(list(data[y][0].values()), y), data[y][1])["score"]; res["all entries blended"].append((s, pct(s, allsc)))
    res["best entry (hindsight)"].append((max(allsc), 1.0)); res["median entry"].append((statistics.median(allsc), 0.5))
    line += [f"top5-alone avg {avg5:.1f}", f"all-blend {s}", f"best {max(allsc)}", f"top5 picked: {', '.join(n for _, n in cand[:5])}"]
    print("  " + "  ".join(line))
print("\n== Averages over 2022-2026 ==")
for k, v in res.items():
    print(f"  {('blend of top ' + str(k)) if isinstance(k, int) else k:30} score {statistics.mean(s for s, _ in v):6.1f}   percentile {statistics.mean(p for _, p in v):.0%}")
