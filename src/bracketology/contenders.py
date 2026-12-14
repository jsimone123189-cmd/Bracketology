from __future__ import annotations
"""National-title contenders and matchup odds from KenPom ratings (docs/48). Research view only: not a model input.

Contenders: each team is compared with what the last champions looked like at the same point of the season
(research/kenpom/champions.json: mid-December copies, and final ratings). A team is a
  "title profile"  if its net, offense and defense ranks are all as good as at least 3 in 4 champions had then,
  "long shot"      if all three are inside the range any champion had then,
and outside the profile otherwise.
Matchups: KenPom's own method. Expected margin = net-rating gap x average tempo / 100, plus home edge if any;
win chance from a normal curve with 11 points of game-to-game spread. Not yet checked on past tournaments here."""
import json, math, statistics, sys
from datetime import datetime, timezone

CHAMPS = "research/kenpom/champions.json"
SPREAD = 11.0
METRICS = (("net", "rank"), ("off", "off_rank"), ("def", "def_rank"))

def profile(when: str, path: str | None = None) -> dict:
    rows = [c for c in json.load(open(path or CHAMPS))["champions"] if c["when"] == when]
    out = {}
    for m, _ in METRICS:
        v = sorted(c[f"{m}_rank"] for c in rows if c[f"{m}_rank"])
        out[m] = {"n": len(v), "q75": statistics.quantiles(v, n=4)[2], "worst": v[-1]}
    return out

def phase(day: datetime) -> str:
    """December copies cover the early season; from February the final ratings are the closer match."""
    return "dec" if day.month in (11, 12, 1) else "final"

def screen(teams: list[dict], when: str) -> list[dict]:
    p = profile(when); out = []
    for t in teams:
        ranks = {m: t[k] for m, k in METRICS}
        tier = ("title profile" if all(ranks[m] <= p[m]["q75"] for m in ranks) else
                "long shot" if all(ranks[m] <= p[m]["worst"] for m in ranks) else None)
        if tier: out.append({**t, "tier": tier})
    return sorted(out, key=lambda t: (t["tier"] != "title profile", t["rank"]))

def win_chance(a: dict, b: dict, home_edge: float = 0.0) -> tuple[float, float]:
    """(expected margin for a, chance a wins). Neutral site unless home_edge is given."""
    margin = (a["net"] - b["net"]) * (a["tempo"] + b["tempo"]) / 200 + home_edge
    return margin, 0.5 * (1 + math.erf(margin / (SPREAD * math.sqrt(2))))

def payload(data: dict) -> dict:
    """What the private review page shows: the screen, the thresholds it used, and every team's rating for the matchup picker."""
    day = datetime.fromisoformat(data["captured_at"]); when = phase(day); p = profile(when)
    keep = ("rank", "team", "net", "off", "off_rank", "def", "def_rank", "tempo", "sos_rank")
    return {"captured_at": data["captured_at"], "stale": data.get("stale", False), "age_days": data.get("age_days"),
            "compared_with": "mid-December" if when == "dec" else "final", "profile": p, "spread": SPREAD,
            "contenders": [{**{k: t[k] for k in keep}, "tier": t["tier"]} for t in screen(data["teams"], when)],
            "ratings": [{k: t[k] for k in ("team", "net", "tempo", "rank")} for t in data["teams"]]}

def report(data: dict) -> str:
    day = datetime.fromisoformat(data["captured_at"]); when = phase(day); p = profile(when)
    lab = "mid-December" if when == "dec" else "final"
    lines = [f"KenPom as archived {day:%b %d %H:%M} UTC" + (" (STALE)" if data.get("stale") else ""),
             f"Compared with past champions' {lab} ratings: title profile = net top {p['net']['q75']:.0f}, offense top {p['off']['q75']:.0f}, defense top {p['def']['q75']:.0f};"
             f" long shot = net top {p['net']['worst']}, offense top {p['off']['worst']}, defense top {p['def']['worst']}.", ""]
    for t in screen(data["teams"], when):
        lines.append(f"{t['tier']:14} {t['rank']:>3} {t['team']:<18} net {t['net']:+6.2f}  off {t['off']:5.1f} ({t['off_rank']})  def {t['def']:5.1f} ({t['def_rank']})  SOS {t['sos_rank']}")
    return "\n".join(lines)

if __name__ == "__main__":
    from .sources import kenpom_archive
    d = kenpom_archive.collect()
    if len(sys.argv) == 3:
        by = {t["team"].lower(): t for t in d["teams"]}
        a, b = by[sys.argv[1].lower()], by[sys.argv[2].lower()]
        m, pr = win_chance(a, b)
        print(f"{a['team']} vs {b['team']} (neutral): {a['team']} by {m:.1f}, wins {pr:.0%}")
    else: print(report(d))
