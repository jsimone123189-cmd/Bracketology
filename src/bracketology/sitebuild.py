from __future__ import annotations
"""Builds the static site: site/template.html + data -> data/output/site/preview.html (private Artifact) and data/output/public/index.html (Cloudflare).
Run: python -m bracketology.sitebuild demo-2026   (held-out 2026 preview). Live seasons get the same data shape from project.py."""
import hashlib, itertools, json, os, statistics, sys, time
from . import checks, early, fieldformat, model, project
from .features import build_year
from .sources import bracketmatrix as bm

ORDER = [(1, 16), (8, 9), (5, 12), (4, 13), (6, 11), (3, 14), (7, 10), (2, 15)]

def assign_regions(order: list[dict]) -> None:
    """Illustrative placement: keep the four regions balanced along the seed list and split conference mates where possible.
    Bracket Matrix scores seed lines only, so this does not affect the score."""
    totals, leagues = [0, 0, 0, 0], [set(), set(), set(), set()]
    lines = {}
    for r in order: lines.setdefault(r["line"], []).append(r)
    for line in sorted(lines):
        rs = lines[line]; games = max(0, len(rs) - 4)        # lines with extra teams hold opening-round games
        singles, low = rs[:4 - games], rs[4 - games:]        # the lowest teams on the line play their seed-list neighbour
        units = [[r] for r in singles] + [low[i:i + 2] for i in range(0, len(low), 2)]
        best, best_cost = None, None
        for perm in itertools.permutations(range(4)):
            cost, t = 0, list(totals)
            for u, g in zip(units, perm):
                t[g] += u[0]["overall"]
                if any(r.get("lg") in leagues[g] for r in u): cost += 1000 if line <= 4 else 100
            cost += max(t) - min(t)
            if best_cost is None or cost < best_cost: best, best_cost = perm, cost
        for u, g in zip(units, best):
            totals[g] += u[0]["overall"]
            for r in u:
                r["region"], r["play_in"] = g, len(u) > 1; leagues[g].add(r.get("lg"))

def seed_probs(line: int, table: dict, season: int) -> list[dict]:
    last = 16; d = table[str((line - 1) // 4)]; out = {}
    for k, p in d.items():
        l = min(last, max(1, line + int(k))); out[l] = out.get(l, 0) + p
    t = sum(out.values())
    return [{"line": l, "p": round(p / t, 3)} for l, p in sorted(out.items())]

PRIVATE_FIELDS = ("model_line", "override_reason", "p_in")     # never in a live public page or snapshot (docs/44)

def team_record(r: dict, table: dict, season: int, public: bool = False) -> dict:
    """public=True (live season): only the published bracket and résumé facts. Nothing that shows the model's own line, its
    odds, or why the owner changed a team, so the private edits can't be read off the page."""
    d = {k: r.get(k) for k in ("key", "team", "lg", "w", "l", "net", "line", "model_line", "override_reason", "overall", "region", "play_in", "champ", "projected_auto", "seed", "in_field",
                               "q1a_w", "q1a_l", "cq1_w", "cq1_l", "cq2_w", "cq2_l", "cq3_l", "cq4_l", "road_w", "neutral_w", "rating_rank")}
    d.update(p_in=round(r["p_in"], 3), wab=round(r["wab"], 1), sor=round(r["sor"], 2), sos=round(r["sos"], 1), last10=round(r["last10"] * 10))
    if public:
        for k in PRIVATE_FIELDS + ("seed", "in_field"): d.pop(k, None)
    if r.get("line"): d["probs"] = seed_probs(r["line"], table, season)
    return d

def benchmarks(acc: dict) -> dict:
    """Refresh helper, run once a year after the final Matrix posts. Saved in site/accuracy.json so daily runs don't re-download large Matrix pages."""
    out = {"t_rank": [], "median": [], "best": []}
    for y in acc["seasons"]:
        s = bm.collect(y)["reported"]["SCORE"]; v = [int(x) for x in s.values() if x.isdigit()]
        out["t_rank"].append(int(s["T-Rank"])); out["median"].append(int(statistics.median(v))); out["best"].append(max(v))
    return out

def demo(season: int = 2026) -> dict:
    acc = json.load(open("site/accuracy.json")); table = acc["seed_error"]
    m = model.Model().fit(project.training_rows(exclude={season})); rows = model.prepare(build_year(season)); m.score(rows)
    field, rest = model.choose_field(rows, season, project_autos=False); order = model.assign_lines(field, season); assign_regions(order)
    truth = {r["key"]: r["seed"] for r in rows if r["in_field"]}
    score = bm.score({r["key"]: r["line"] for r in order}, truth)
    atl = sorted((r for r in order if not r["champ"]), key=lambda r: r["p_in"])
    officially_in = {r["key"] for r in rows if r["in_field"]}
    return {"mode": "demo", "season": season, "generated": time.strftime("%B %-d, %Y"), "max": fieldformat.max_score(season), "score": score,
            "lines": fieldformat.line_sizes(season), "order": ORDER, "teams": [team_record(r, table, season) for r in order], "out": [team_record(r, table, season) for r in rest[:12]],
            "bubble": {"byes": [r["key"] for r in atl[4:8]], "last_in": [r["key"] for r in atl[:4]], "first_out": [r["key"] for r in rest[:4]], "next_out": [r["key"] for r in rest[4:8]]},
            "missed": [{"team": r["team"], "seed": r["seed"], "net": r["net"], "key": r["key"]} for r in rows if r["in_field"] and r["key"] not in {x["key"] for x in order}],
            "accuracy": acc}

MIN_MEDIAN_GAMES = 8      # owner 2026-12-14: go live mid-December like other bracketologists; early boards lean 80% on outside ranks (early.py)

def published_lines(season: int, path: str | None = None) -> dict | None:
    """The bracket the owner chose, as exported by the private review Worker: {"teams": [{"key", "team", "line"}], ...}.
    Fetched by the daily workflow (approval C in docs/44). Lines only: no reasons, confidence or model comparison."""
    path = path or f"data/output/published_{season}.json"
    return json.load(open(path)) if os.path.exists(path) else None

def apply_published(order: list[dict], rest: list[dict], pub: dict, season: int) -> tuple[list[dict], list[str]]:
    """Rebuilds the field from the published lines. Returns ([], problems) if they don't fit the season's format."""
    by = {r["key"]: r for r in order + rest}; fmt = fieldformat.format_for(season); bad = []
    teams = pub.get("teams") or []
    unknown = [t["key"] for t in teams if t["key"] not in by]
    if unknown: bad.append(f"published bracket has unknown teams: {unknown[:5]}")
    sizes = [sum(1 for t in teams if t["line"] == l) for l in range(1, len(fmt.lines) + 1)]
    if len(teams) != fmt.size or sizes != list(fmt.lines) or len({t["key"] for t in teams}) != len(teams): bad.append(f"published bracket has {len(teams)} teams / line sizes {sizes}")
    if bad: return [], bad
    final = []
    for t in teams:
        r = dict(by[t["key"]]); r["line"] = int(t["line"]); final.append(r)
    return final, []

def live(season: int, fitted: model.Model) -> dict:
    """Live season. The public page shows one bracket: the published lines from the private review Worker when present,
    otherwise the model's. No model line, odds, review list, model bracket or edit ledger is published (docs/44)."""
    acc = json.load(open("site/accuracy.json")); table = acc["seed_error"]
    info = {}; rows, warn = project.live_rows(season, info=info); model.prepare(rows); fitted.score(rows); early.stabilize(rows)
    field, rest = model.choose_field(rows, season); order = model.assign_lines(field, season); project.confidence(order, season)
    fmt = fieldformat.format_for(season); autos = sum(1 for r in field if r["champ"] or r.get("projected_auto"))
    found = info.pop("checks") + checks.autos(autos, fmt.automatic)
    pub = published_lines(season); source = "model"
    final = None
    if pub:
        final, bad = apply_published(order, rest, pub, season)
        if bad: found += [{"level": "alert", "check": "published", "message": m} for m in bad]; final = None
        else: source = pub.get("source", "review")
    if final is None: final = [dict(r) for r in order]
    found += checks.field_size(len(final), fmt.size)
    rank = {r["key"]: i for i, r in enumerate(sorted(order + rest, key=lambda r: -r["rank_score"]))}
    final.sort(key=lambda r: (r["line"], rank[r["key"]]))
    for i, r in enumerate(final): r["overall"] = i + 1
    assign_regions(final)
    ids = {r["key"] for r in final}; rest = [r for r in rest if r["key"] not in ids]
    atl = sorted((r for r in final if not r["champ"] and not r.get("projected_auto")), key=lambda r: r["p_in"])   # order only; the odds aren't published
    return {"mode": "live", "season": season, "generated": time.strftime("%B %-d, %Y"), "max": fieldformat.max_score(season), "lines": fieldformat.line_sizes(season), "order": ORDER,
            "median_games": statistics.median(r["w"] + r["l"] for r in rows), "early_note": time.localtime().tm_mon in (11, 12, 1), "warnings": warn + [c["message"] for c in found], "checks": found,
            "teams": [team_record(r, table, season, public=True) for r in final], "out": [team_record(r, table, season, public=True) for r in rest[:12]],
            "bubble": {"byes": [r["key"] for r in atl[4:8]], "last_in": [r["key"] for r in atl[:4]], "first_out": [r["key"] for r in rest[:4]], "next_out": [r["key"] for r in rest[4:8]]},
            "missed": [], "status": public_status(pub, source),
            "archive": {"sources": info, "published": {"source": source, "sha256": (pub or {}).get("sha256")}}}

def public_status(pub: dict | None, source: str) -> dict:
    """What the page says about the bracket it shows. A final snapshot frozen before every Selection Sunday conference final
    ended is labelled as such, with the games still in progress (never shown silently as a complete final)."""
    if source != "final_freeze": return {"final": False}
    return {"final": True, "complete": bool(pub.get("complete")), "pending": [str(x) for x in (pub.get("pending") or [])][:10], "frozen_at": pub.get("frozen_at")}

def snapshot(data: dict, stamp: time.struct_time, model_path: str = "models/v2.joblib") -> dict:
    """Permanent record of one run. Holds official NET and NCAA-derived figures, never third-party metric columns (r_*).
    With gamecache from the same commit on the snapshots branch, it is enough to rerun the model."""
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", stamp); weights = hashlib.sha256(open(model_path, "rb").read()).hexdigest() if os.path.exists(model_path) else None
    keep = {k: v for k, v in data.items() if k not in ("archive", "accuracy")}
    sid = f"{data['season']}-{time.strftime('%Y%m%dT%H%M%SZ', stamp)}"
    return {"schema": 2, "snapshot_id": sid, "generated_at": ts,
            "model": {"version": model.MODEL_VERSION, "weights_sha256": weights, "weights_match": weights == model.MODEL_SHA256, "code_commit": os.environ.get("GITHUB_SHA")},
            **keep, **data["archive"]}

def load_or_fit(path="models/v2.joblib", season: int = 2027) -> model.Model:
    """CI uses the saved model because training data stays out of the public repo. Refit locally with: python -m bracketology.sitebuild fit"""
    import joblib
    return joblib.load(path) if os.path.exists(path) else model.Model().fit(project.training_rows(exclude={season}))

def render(data: dict, out="data/output/site") -> str:
    t = open("site/template.html", encoding="utf-8").read()
    pub = {k: v for k, v in data.items() if k not in ("warnings", "checks", "median_games", "accuracy", "archive")}   # owner 2026-12-15: no method notes on the public page
    payload = json.dumps(pub, separators=(",", ":")).replace("</", "<\\/")
    page = t.replace("/*DATA*/null", payload)
    os.makedirs(out, exist_ok=True)
    open(f"{out}/preview.html", "w", encoding="utf-8").write(page)
    os.makedirs("data/output/public", exist_ok=True)   # only this folder is uploaded to Cloudflare
    open("data/output/public/index.html", "w", encoding="utf-8").write('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">' + page + "</body></html>")
    return f"{out}/preview.html"

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "demo"
    if cmd == "fit":
        import joblib
        os.makedirs("models", exist_ok=True); joblib.dump(model.Model().fit(project.training_rows()), "models/v2.joblib"); print("saved models/v2.joblib")
    elif cmd == "demo":
        print(render(demo()))
    else:      # live: refuses to build a public page on too few games unless --force
        season = int(cmd); data = live(season, load_or_fit(season=season)); print("\n".join(data["warnings"]))
        os.makedirs("data/output/snapshots", exist_ok=True)     # timestamped history; CI commits these to the snapshots branch, even before the page goes public
        stamp = time.gmtime()     # one file per run, so a second run the same day keeps the first
        json.dump(snapshot(data, stamp), open(f"data/output/snapshots/{season}_{time.strftime('%Y-%m-%dT%H%M%SZ', stamp)}.json", "w"), separators=(",", ":"))
        data.pop("archive")
        alerts = [c["message"] for c in data["checks"] if c["level"] == "alert"] if "--ignore-alerts" not in sys.argv and "--force" not in sys.argv else []
        for m in alerts: print(f"ALERT: {m}")
        if data["median_games"] < MIN_MEDIAN_GAMES and "--force" not in sys.argv:
            print(f"Not publishing: median {data['median_games']} games played, need {MIN_MEDIAN_GAMES}."); sys.exit(4 if alerts else 3)
        if alerts:
            print("Not publishing: data checks raised alerts."); sys.exit(4)
        print(render(data))
