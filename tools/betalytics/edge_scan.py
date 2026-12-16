"""Walk-forward edge scanner (families: BL spread, BL total, spread, total, team) for NCAAB spreads and totals.

Usage: node tools/betalytics/export_bl.js DB_DIR > bl.json
       python3 -I tools/betalytics/edge_scan.py DB_DIR bl.json [OUT_DIR] [--today YYYY-MM-DD]
       (FAMS="BL spread,team" picks which families go on today's card; PINNED adds single signals)

Every candidate bet is described by features (side, spread size, team form,
Betalytics pick details...). A *signal* is any combination of 1-3 features.
Each day, a signal is "live" only if its record on games BEFORE that day is
good enough (sample size + shrunk win rate + not cold lately). The walk-forward
record is what you would have made betting live signals as you went - the
honest test of "bet what's winning". Today's card is the bets live signals pick now.
"""
import sys, json, glob, os, itertools, collections
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ats_scores import form_of

MIN_N, PRIOR, MIN_RATE, RECENT_N, MIN_RECENT = 40, 20, 0.545, 20, 0.50
WIN_U = 100 / 110  # assume -110
FAMS = set(os.environ.get("FAMS", "BL spread").split(","))  # families allowed on today's card
# Single signals proven on their own walk-forward record; their bets go on the card whatever the family.
PINNED = set(os.environ.get("PINNED", "BL total | act=follow & grade=D,team | matchup=worse by 25+ & dog=dog,team | run=covers75+").split(","))

args = [a for a in sys.argv[1:] if not a.startswith("--")]
db, bl_path = args[0], args[1]
out_dir = args[2] if len(args) > 2 else None
today = None
if "--today" in sys.argv: today = sys.argv[sys.argv.index("--today") + 1]
if not today: today = (datetime.now(timezone.utc) - timedelta(hours=5)).strftime("%Y-%m-%d")

def load(pattern):
    return {os.path.basename(f)[:-5]: json.load(open(f)) for f in glob.glob(pattern)}

lines = load(db + "/lines/*.json"); sc = load(db + "/atsscores/*.json")
if out_dir:
    for k, v in load(out_dir + "/atsscores-*.json").items(): sc[k[10:]] = v
    for k, v in load(out_dir + "/lines-*.json").items(): lines[k[6:]] = v

def et_day(t):
    return (datetime.fromisoformat(t.replace("Z", "+00:00")) - timedelta(hours=5)).strftime("%Y-%m-%d")

def sbucket(s):  # spread from the bet side's view (negative = favorite)
    a = abs(s)
    b = "0-3" if a <= 3 else "3.5-6.5" if a <= 6.5 else "7-9.5" if a <= 9.5 else "10-14.5" if a <= 14.5 else "15-19.5" if a <= 19.5 else "20+"
    return ("fav " if s < 0 else "dog ") + b

def tbucket(t):
    return "<135" if t < 135 else "135-144.5" if t < 145 else "145-154.5" if t < 155 else "155+"

# ---- market universe: every game, both spread sides and both total sides ----
games = []
for d, doc in lines.items():
    s = (sc.get(d) or {}).get("games", {})
    for gid, g in (doc.get("games") or {}).items():
        if g.get("sp") is None: continue
        games.append((g["t"], gid, g, s.get(gid)))
games.sort(key=lambda x: (x[0], x[1]))
hist, ou = {}, {}  # team -> list of cover margins / over margins
TEAMS = {}  # bet key -> (home, away) names, to spot the same game across sources
cands = []  # (day, betkey, label, features, result W/L/None)
for t, gid, g, s in games:
    day = et_day(t)
    tot = g.get("tot")
    TEAMS[gid + ":sp"] = TEAMS[gid + ":tot"] = (g["h"], g["a"])
    for team, opp, sign, ha in ((g["h"], g["a"], 1, "home"), (g["a"], g["h"], -1, "away")):
        spv = g["sp"] * sign
        grp, _ = form_of(hist.get(team, []))
        m = hist.get(team, [])
        rate = (sum(x > 0 for x in m) / len(m)) if len(m) >= 6 else None
        f = {"mkt": "spread", "side": ha, "size": sbucket(spv),
             "form": ",".join(sorted(set(grp) & {"cold4", "hot4", "bad", "big"})) or "none",
             "teamats": "hotteam" if rate is not None and rate >= .65 else "coldteam" if rate is not None and rate <= .35 else "mid"}
        oo = hist.get(opp, []); orate = (sum(x > 0 for x in oo) / len(oo)) if len(oo) >= 6 else None
        f["oppats"] = "opphot" if orate is not None and orate >= .65 else "oppcold" if orate is not None and orate <= .35 else "oppmid"
        res = None
        if s: mm = ((s["hs"] - s["as"]) + g["sp"]) * sign; res = None if mm == 0 else ("W" if mm > 0 else "L")
        cands.append((day, gid + ":sp", f"{team} {spv:+g}", f, res, t))
        # head-to-head: this team's season cover rate vs its opponent's (both 5+ games)
        if len(m) >= 5 and len(oo) >= 5:
            r1 = sum(x > 0 for x in m) / len(m); r2 = sum(x > 0 for x in oo) / len(oo)
            gap = r1 - r2
            mu = "worse by 25+" if gap <= -.25 else "worse by 15+" if gap <= -.15 else "better by 25+" if gap >= .25 else "better by 15+" if gap >= .15 else None
            if mu:
                cands.append((day, gid + ":sp", f"{team} {spv:+g}", {"mkt": "team", "matchup": mu, "dog": "dog" if spv > 0 else "fav",
                              "size": sbucket(spv)}, res, t))
        # team family: a specific team's own cover record this season (pooled, so it can reach a sample)
        if len(m) >= 8:
            run = "covers75+" if rate >= .75 else "covers70+" if rate >= .70 else "fails75+" if rate <= .25 else "fails70+" if rate <= .30 else None
            if run:
                cands.append((day, gid + ":sp", f"{team} {spv:+g}", {"mkt": "team", "run": run, "side": ha,
                              "dog": "dog" if spv > 0 else "fav"}, res, t))
    if tot is not None:
        ho, ao = ou.get(g["h"], []), ou.get(g["a"], [])
        both = ho[-6:] + ao[-6:]
        orate = sum(x > 0 for x in both) / len(both) if len(both) >= 8 else None
        lean = "overteams" if orate is not None and orate >= .62 else "underteams" if orate is not None and orate <= .38 else "mixed"
        for side in ("over", "under"):
            f = {"mkt": "total", "side": side, "size": tbucket(tot), "teams": lean,
                 "fav": "bigfav" if abs(g["sp"]) >= 10 else "close"}
            res = None
            if s:
                diff = (s["hs"] + s["as"]) - tot
                if diff: res = "W" if (diff > 0) == (side == "over") else "L"
            cands.append((day, gid + ":tot", f"{g['a']} @ {g['h']} {side} {tot}", f, res, t))
    if s:
        hm = (s["hs"] - s["as"]) + g["sp"]
        for team, sign in ((g["h"], 1), (g["a"], -1)):
            if hm: hist.setdefault(team, []).append(hm * sign)
        if tot is not None:
            od = (s["hs"] + s["as"]) - tot
            if od:
                for team in (g["h"], g["a"]): ou.setdefault(team, []).append(od)

# ---- Betalytics universe: follow or fade each pick ----
for r in json.load(open(bl_path)):
    day = et_day(r["t"])
    line = r["line"]; key = r["key"]
    TEAMS[r["id"] + ":" + key] = (r["h"] or "", r["a"] or "")
    mv = r["mv"]; move = "none" if mv is None or abs(mv) < 0.5 else ("toward" if mv > 0 else "against")
    for act in ("follow", "fade"):
        if key == "sp":
            spv = line if act == "follow" else -line
            ha = r["side"] if act == "follow" else ("away" if r["side"] == "home" else "home")
            size = sbucket(spv)
        else:
            ha = r["side"] if act == "follow" else ("under" if r["side"] == "over" else "over")
            size = tbucket(line)
        f = {"mkt": "BL " + ("spread" if key == "sp" else "total"), "act": act, "blside": r["side"],
             "size": size, "grade": r["grade"] or "?", "move": move}
        res = r["res"]
        if res in ("W", "L") and act == "fade": res = "L" if res == "W" else "W"
        if res not in ("W", "L"): res = None
        team = (r["h"] if ha == "home" else r["a"]) if key == "sp" else ha
        label = f"BL {act} {team} {spv:+g}" if key == "sp" else f"BL {act} {r['a']} @ {r['h']} {ha} {line}"
        cands.append((day, r["id"] + ":" + ("sp" if key == "sp" else "tot"), label, f, res, r["t"]))

def sigs(f):
    keys = [k for k in f if k != "mkt"]
    for n in (1, 2, 3):
        for combo in itertools.combinations(keys, n):
            yield f["mkt"] + " | " + " & ".join(f"{k}={f[k]}" for k in combo)

# ---- walk forward, one day at a time ----
by_day = collections.defaultdict(list)
for c in cands: by_day[c[0]].append(c)
rec = collections.defaultdict(lambda: [0, 0, collections.deque(maxlen=RECENT_N)])
def live(sk):
    w, l, recent = rec[sk]; n = w + l
    if n < MIN_N: return None
    shrunk = (w + PRIOR * .5) / (n + PRIOR)
    if shrunk < MIN_RATE: return None
    if len(recent) >= RECENT_N and sum(recent) / len(recent) < MIN_RECENT: return None
    return shrunk
wf = collections.defaultdict(lambda: [0, 0]); wf_days = collections.defaultdict(lambda: [0, 0])
picks_today = []
for day in sorted(by_day):
    chosen = {}  # betkey -> list of (shrunk, sig, cand)
    for c in by_day[day]:
        best = None
        for sk in sigs(c[3]):
            s = live(sk)
            if not s: continue
            n = rec[sk][0] + rec[sk][1]
            score = (s - .5) * n ** .5   # favor big, simple samples over narrow lucky combos
            if best is None or score > best[2]: best = (s, sk, score)
        if best: chosen.setdefault(c[1], []).append((best[2], best[1], c))
    for bk, opts in chosen.items():
        labels = {o[2][2] for o in opts}
        # skip a game-market where live signals back both sides
        sides = {o[2][3].get("side") if "side" in o[2][3] else None for o in opts}
        if len(opts) > 1 and len({(o[2][3].get("side"), o[2][3].get("act")) for o in opts}) > 1:
            fam = {o[2][3]["mkt"].split()[0] for o in opts}
        opts.sort(key=lambda o: -o[0]); s, sk, c = opts[0]
        conflict = any(o[2][4] is not None and c[4] is not None and o[2][4] != c[4] for o in opts[1:])
        if conflict: continue
        if day >= today and c[4] is None:
            pin = [k for k in sigs(c[3]) if k in PINNED and live(k)]
            if pin: sk = pin[0]
            if c[3]["mkt"] in FAMS or pin: picks_today.append((c[5], c[2], sk, live(sk), rec[sk][0], rec[sk][1], c[1].split(":")[0] + ":" + c[1].split(":")[-1]))
        elif c[4]:
            fam = c[3]["mkt"]; wf[fam][0 if c[4] == "W" else 1] += 1
            wf_days[day][0 if c[4] == "W" else 1] += 1
    for c in by_day[day]:
        if c[4] is None: continue
        for sk in sigs(c[3]):
            r = rec[sk]; r[0 if c[4] == "W" else 1] += 1; r[2].append(1 if c[4] == "W" else 0)

def fmt(w, l):
    n = w + l; u = w * WIN_U - l
    return f"{w}-{l} ({100*w/n:.1f}%, {u:+.1f}u, ROI {100*u/n:+.1f}%)" if n else "0-0"
print("WALK-FORWARD (bets made only from signals that were already winning before each day)")
tw = tl = 0
for fam, (w, l) in sorted(wf.items()): print(f"  {fam:12s} {fmt(w, l)}"); tw += w; tl += l
print(f"  {'ALL':12s} {fmt(tw, tl)}")
recent_days = sorted(wf_days)[-7:]
rw = sum(wf_days[d][0] for d in recent_days); rl = sum(wf_days[d][1] for d in recent_days)
print(f"  last 7 betting days: {fmt(rw, rl)}")
print("\nSTRONGEST LIVE SIGNALS NOW (n>=%d)" % MIN_N)
top = sorted(((live(k), k) for k in list(rec) if live(k)), reverse=True)[:15]
for s, k in top: print(f"  {s:.3f}  {k}  [{rec[k][0]}-{rec[k][1]}]")
# A game where card signals back both sides is a pass.
def toks(name):
    stop = {"st", "state", "university", "the", "of", "college", "u"}
    return {w for w in name.lower().replace(".", "").replace("'", "").split() if w not in stop and len(w) > 2}
def same_game(a, b):
    if a[0] != b[0] or a[6].split(":")[-1] != b[6].split(":")[-1]: return False
    ta, tb = TEAMS.get(a[6], ("", "")), TEAMS.get(b[6], ("", ""))
    return bool(toks(ta[0]) & toks(tb[0])) and bool(toks(ta[1]) & toks(tb[1]))
def side_of(p):  # first word of the backed team (spreads) or over/under (totals)
    lab = p[1].replace("BL follow ", "").replace("BL fade ", "")
    return lab.split()[-2] if p[6].endswith(":tot") else (lab.split()[0].lower())
drop = set()
for i, a in enumerate(picks_today):
    for j, b in enumerate(picks_today):
        if i < j and same_game(a, b) and side_of(a) != side_of(b): drop |= {i, j}
picks_today = [p for i, p in enumerate(picks_today) if i not in drop]
print("\nTODAY (%s) - bets picked by live signals" % today)
for t, label, sk, s, w, l, _ in sorted(picks_today):
    et = (datetime.fromisoformat(t.replace("Z", "+00:00")) - timedelta(hours=5)).strftime("%I:%M %p")
    print(f"  {et}  {label:45s} via {sk}  [{w}-{l}, shrunk {s:.3f}]")
