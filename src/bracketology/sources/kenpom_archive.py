from __future__ import annotations
"""KenPom ratings from the Internet Archive's copies of kenpom.com's public front page.
kenpom.com answers this project's requests with 403. The owner approved reading archived copies (2026-12-13, docs/48).
We never ask the archive to make a new copy, and never use the owner's login. The archive saves the page most days;
a copy older than MAX_AGE_DAYS is reported as stale, never shown as current."""
import html as H, json, re
from datetime import datetime, timezone
from ..http import fetch

MAX_AGE_DAYS = 3
CDX = "https://web.archive.org/cdx/search/cdx?url=kenpom.com/&output=json&fl=timestamp&filter=statuscode:200&from={frm}&to={to}"

def latest_capture(on_or_before: datetime, look_back_days: int = 14) -> str | None:
    frm = (on_or_before.timestamp() - look_back_days * 86400)
    f = datetime.fromtimestamp(frm, timezone.utc).strftime("%Y%m%d"); t = on_or_before.strftime("%Y%m%d%H%M%S")
    rows = json.loads(fetch(CDX.format(frm=f, to=t), ttl=1800) or "[]")[1:]
    return rows[-1][0] if rows else None

def _rows(page: str) -> list[list[str]]:
    page = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", "", page)
    out = []
    for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", page):
        out.append([H.unescape(re.sub(r"\s+", " ", re.sub("<[^>]+>", "", c))).strip() for c in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", tr)])
    return out

def parse(page: str) -> list[dict]:
    """Current layout: Rk Team Conf W-L NetRtg ORtg (rk) DRtg (rk) AdjT (rk) Luck (rk) SOS-NetRtg (rk) OppO (rk) OppD (rk) NCSOS (rk)."""
    teams = []
    for r in _rows(page):
        if len(r) < 21 or not r[0].isdigit() or r[4][:1] not in "+-": continue
        try:
            teams.append({"rank": int(r[0]), "team": re.sub(r"\s+\d+$", "", r[1]), "conf": r[2], "record": r[3], "net": float(r[4]),
                          "off": float(r[5]), "off_rank": int(r[6]), "def": float(r[7]), "def_rank": int(r[8]), "tempo": float(r[9]),
                          "sos_rank": int(r[14]), "opp_off_rank": int(r[16])})
        except ValueError: continue
    return teams

def collect(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    ts = latest_capture(now)
    if not ts: raise RuntimeError("no archived copy of kenpom.com in the last 14 days")
    raw = fetch(f"https://web.archive.org/web/{ts}id_/https://kenpom.com/", ttl=86400 * 30)
    teams = parse(raw)
    if len(teams) < 300: raise RuntimeError(f"archived copy {ts} lists only {len(teams)} teams")
    cap = datetime.strptime(ts, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    age = (now - cap).total_seconds() / 86400
    return {"source": "kenpom_archive", "captured_at": cap.isoformat(), "age_days": round(age, 1), "stale": age > MAX_AGE_DAYS, "teams": teams}
