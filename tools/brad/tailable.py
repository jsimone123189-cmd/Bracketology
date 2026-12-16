"""Brad's record split into the bets worth tailing and the rest.

Usage: python3 -I tools/brad/tailable.py BRAD_DOC.json [...]
Tail-able = straight bets (pregame or live) and live parlays. Pregame parlays,
same-game parlays and boosted bets are tracked as "skip".
"""
import json, sys, collections

def kind(x):
    live = bool(x.get("live")) or "live" in x.get("d", "").lower()
    boost = "boost" in json.dumps(x).lower()
    k = x.get("k") or "?"
    if boost: return "skip: boosted"
    if k == "straight": return "TAIL: straight " + ("live" if live else "pregame")
    if k == "parlay" and live: return "TAIL: live parlay"
    return f"skip: {k} {'live' if live else 'pregame'}"

agg = collections.defaultdict(lambda: [0, 0, 0.0, 0.0])
for path in sys.argv[1:]:
    doc = json.load(open(path)); doc = doc.get("data", doc)
    for x in doc["bets"].values():
        if x.get("orig") or x.get("r") not in ("WIN", "LOSS"): continue
        for key in (kind(x), kind(x).split(":")[0]):
            a = agg[key]; a[0] += x["r"] == "WIN"; a[1] += x["r"] == "LOSS"; a[2] += x["n"]; a[3] += x["u"]
for k, (w, l, n, u) in sorted(agg.items()):
    print(f"{k:28s} {w}-{l}  {n:+.1f}u  ROI {100 * n / u if u else 0:+.1f}%")
