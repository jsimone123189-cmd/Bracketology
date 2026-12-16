"""Team ATS and over/under lists, the walk-forward test of betting them, and today's qualifying games.

Usage: python3 -I tools/betalytics/team_lists.py DB_DIR [OUT_DIR] [--today YYYY-MM-DD] [--min N] [--max-miss K]

A team qualifies once it has MIN decided games (default 8):
  ATS:   K or fewer non-covers (default 3)  -> back the team
  OVER:  K or fewer unders                  -> back the over
  UNDER: K or fewer overs                   -> back the under
Lists are recomputed from every graded game, so teams drop off the moment they stop qualifying.
The walk-forward section shows what betting each list would have done, using only games before each bet.
"""
import sys, os, json, glob, collections
from datetime import datetime, timedelta, timezone

args = [a for a in sys.argv[1:] if not a.startswith("--")]
db = args[0]; out_dir = args[1] if len(args) > 1 else None
opt = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
MIN, MISS = opt("--min", 8), opt("--max-miss", 3)
today = opt("--today", (datetime.now(timezone.utc) - timedelta(hours=5)).strftime("%Y-%m-%d"))

def load(pattern):
    return {os.path.basename(f)[:-5]: json.load(open(f)) for f in glob.glob(pattern)}
lines = load(db + "/lines/*.json"); sc = load(db + "/atsscores/*.json")
if out_dir:
    for k, v in load(out_dir + "/atsscores-*.json").items(): sc[k[10:]] = v
    for k, v in load(out_dir + "/lines-*.json").items(): lines[k[6:]] = v
et = lambda t: datetime.fromisoformat(t.replace("Z", "+00:00")) - timedelta(hours=5)

games = []
for d, doc in lines.items():
    s = (sc.get(d) or {}).get("games", {})
    for gid, g in (doc.get("games") or {}).items():
        if g.get("sp") is None: continue
        games.append((g["t"], gid, g, s.get(gid)))
games.sort(key=lambda x: (x[0], x[1]))

ats = collections.defaultdict(lambda: [0, 0]); ou = collections.defaultdict(lambda: [0, 0])  # [covers, misses] / [overs, unders]
def status(team):
    c, m = ats[team]; o, u = ou[team]; st = []
    if c + m >= MIN and m <= MISS and c > m: st.append("ATS")
    if o + u >= MIN and u <= MISS and o > u: st.append("OVER")
    if o + u >= MIN and o <= MISS and u > o: st.append("UNDER")
    return st
wf = collections.defaultdict(lambda: [0, 0]); upcoming = []
for t, gid, g, s in games:
    h, a, sp, tot = g["h"], g["a"], g["sp"], g.get("tot")
    sh, sa = status(h), status(a)
    bets = []
    if "ATS" in sh and "ATS" not in sa: bets.append(("ATS", h, sp, 1))
    if "ATS" in sa and "ATS" not in sh: bets.append(("ATS", a, -sp, -1))
    if tot is not None:
        ov = ("OVER" in sh) + ("OVER" in sa); un = ("UNDER" in sh) + ("UNDER" in sa)
        if ov and not un: bets.append(("OVER" if ov == 1 else "OVER (both teams)", None, tot, 0))
        if un and not ov: bets.append(("UNDER" if un == 1 else "UNDER (both teams)", None, tot, 0))
    for kind, team, line, sign in bets:
        if s is None:
            if et(t).strftime("%Y-%m-%d") >= today:
                rec = (ats[team] if team else None)
                upcoming.append((t, kind, team, line, h, a, ats[h][:], ats[a][:], ou[h][:], ou[a][:]))
            continue
        if kind == "ATS":
            m = ((s["hs"] - s["as"]) + sp) * sign
        else:
            m = (s["hs"] + s["as"]) - tot
            if kind.startswith("UNDER"): m = -m
        if m: wf[kind][0 if m > 0 else 1] += 1
    if s:
        m = (s["hs"] - s["as"]) + sp
        if m: ats[h][0 if m > 0 else 1] += 1; ats[a][0 if m < 0 else 1] += 1
        if tot is not None:
            d = (s["hs"] + s["as"]) - tot
            if d:
                for tm in (h, a): ou[tm][0 if d > 0 else 1] += 1

fmt = lambda w, l: f"{w}-{l} ({100*w/(w+l):.1f}%, ROI {100*(w*100/110-l)/(w+l):+.1f}%)" if w + l else "0-0"
print(f"WALK-FORWARD: betting each list as it stood before every game (min {MIN} games, {MISS} or fewer misses)")
for k in sorted(wf): print(f"  {k:20s} {fmt(*wf[k])}")
for name, rec, i in (("ATS (back team)", ats, 1), ("OVER", ou, 1), ("UNDER", ou, 0)):
    q = sorted(((r[0], r[1], tm) for tm, r in rec.items() if r[0] + r[1] >= MIN and r[i] <= MISS and r[i] < r[1 - i]), key=lambda x: (-x[1 - i] if i == 0 else x[1], -(x[0] + x[1])))
    print(f"\n{name} LIST NOW ({len(q)} teams):")
    for w, l, tm in q: print(f"  {tm:34s} {w}-{l}")
print(f"\nGAMES {today}+ WITH A LISTED TEAM")
for t, kind, team, line, h, a, ah, aa, oh, oa in sorted(upcoming):
    side = f"{team} {line:+g}" if kind == "ATS" else f"{kind.split()[0].lower()} {line}"
    print(f"  {et(t).strftime('%a %I:%M %p')}  {a} @ {h}: {side}   [ATS {a.split()[0]} {aa[0]}-{aa[1]}, {h.split()[0]} {ah[0]}-{ah[1]}; O/U {a.split()[0]} {oa[0]}-{oa[1]}, {h.split()[0]} {oh[0]}-{oh[1]}]")
