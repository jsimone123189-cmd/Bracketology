from __future__ import annotations
"""KenPom and T-Rank ranks from pages the owner saved in his own browser (owner decision 2026-12-08, docs/47).

kenpom.com and barttorvik.com refuse automated clients, and the project never gets around that. The owner saves the ratings
page while logged in and sends the file; `python -m bracketology.sources.owner_ranks add kenpom|torvik FILE` reads the ranks
and writes data/owner_ranks/<season>/<source>_<date>.json (team, rank, capture time, the page's own data date, file hash).
Only ranks are kept: never the saved page, which can carry account details.

The daily run uses the newest file of each source when it is at most MAX_AGE_DAYS old (by capture time), and otherwise keeps
Warren Nolan's copy and says so on the page. Selection Sunday's graded bracket doesn't use the outside ranks (blend weight 0)."""
import glob, hashlib, html as H, json, os, re, sys
from datetime import datetime, timezone
from ..teams import key

SOURCES = {"kenpom": "r_kp", "torvik": "r_trk"}
LABEL = {"kenpom": "KenPom", "torvik": "T-Rank"}
MAX_AGE_DAYS = 2          # Warren Nolan's copies run about a day behind; an older file is no better
MIN_TEAMS = 300
DIR = "data/owner_ranks"
_LINE = re.compile(r"^\s*(\d{1,3})[\s.)]+(.+)$")

def html_to_text(page: str) -> str:
    """One line per table row, cells separated by tabs (works for any HTML table)."""
    rows = re.split(r"<tr\b", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", page))[1:]
    cell = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
    return "\n".join("\t".join(cell(c) for c in re.findall(r"(?is)<t[dh][^>]*>(.*?)(?=<t[dh]\b|</tr|$)", r)) for r in rows)

def parse(text: str, universe: set[str]) -> tuple[dict[str, int], list[str]]:
    """{team key: rank}: each line is a rank, then the longest run of words naming a known team; the rest is ignored."""
    ranks, unknown = {}, []
    for line in (text or "").splitlines():
        m = _LINE.match(line)
        if not m: continue
        rank, words, found = int(m[1]), re.split(r"\s+", m[2].strip()), None
        for n in range(min(len(words), 6), 0, -1):
            k = key(" ".join(words[:n]))
            if k in universe: found = k; break
        if found is None:
            if re.search(r"[A-Za-z]{3}", m[2]): unknown.append(line.strip()[:60])
            continue
        ranks.setdefault(found, rank)
    return ranks, unknown

def through(page: str) -> str | None:
    """The page's own 'data through' note, if it has one (kept for the record; freshness uses the capture time)."""
    m = re.search(r"(?i)(data through[^<]{0,60}|through games? (?:of )?[^<]{0,40}|updated[:\s][^<]{0,40})", H.unescape(page))
    return re.sub(r"\s+", " ", m[1]).strip() if m else None

def add(source: str, path: str, season: int, universe: set[str], captured_at: datetime | None = None, outdir: str = DIR) -> dict:
    if source not in SOURCES: raise SystemExit(f"source must be one of {sorted(SOURCES)}")
    raw = open(path, "rb").read(); page = raw.decode("utf-8", "replace")
    ranks, unknown = parse(html_to_text(page), universe)
    if len(ranks) < MIN_TEAMS or not {1, 2, 3} <= set(ranks.values()):
        raise SystemExit(f"{LABEL[source]}: only {len(ranks)} teams read (need {MIN_TEAMS}, with ranks 1-3). Unmatched rows: {unknown[:10]}")
    at = (captured_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    rec = {"source": source, "season": season, "captured_at": at.strftime("%Y-%m-%dT%H:%M:%SZ"), "page_through": through(page),
           "file_sha256": hashlib.sha256(raw).hexdigest(), "teams": len(ranks), "unmatched": unknown, "ranks": dict(sorted(ranks.items(), key=lambda x: x[1]))}
    os.makedirs(f"{outdir}/{season}", exist_ok=True)
    out = f"{outdir}/{season}/{source}_{at:%Y-%m-%dT%H%MZ}.json"
    with open(out, "w") as f: json.dump(rec, f, indent=0)
    rec["path"] = out
    return rec

def load(season: int, outdir: str = DIR) -> list[dict]:
    out = []
    for p in glob.glob(f"{outdir}/{season}/*.json"):
        try:
            with open(p) as f: out.append(json.load(f))
        except (OSError, ValueError): pass
    return out

def apply(rows: list[dict], records: list[dict], now: datetime | None = None) -> tuple[dict, list[str]]:
    """Replace r_kp / r_trk with the newest fresh file of each source. Returns (info, warnings)."""
    now = now or datetime.now(timezone.utc); info, warn, latest = {}, [], {}
    for r in records:
        s = r.get("source")
        if s in SOURCES and (s not in latest or r["captured_at"] > latest[s]["captured_at"]): latest[s] = r
    for src, col in SOURCES.items():
        info[f"{col}_source"] = "warren_nolan"
        r = latest.get(src)
        if not r: continue
        age = (now - datetime.fromisoformat(r["captured_at"].replace("Z", "+00:00"))).total_seconds() / 86400
        if age > MAX_AGE_DAYS:
            warn.append(f"Your saved {LABEL[src]} page is {age:.0f} days old ({r['captured_at'][:10]}); using Warren Nolan's copy until you send a new one."); continue
        n = 0
        for row in rows:
            k = row.get("key") or key(row["team"])
            if k in r["ranks"]: row[col] = r["ranks"][k]; n += 1
        info.update({f"{col}_source": "owner_page", f"{col}_captured_at": r["captured_at"], f"{col}_teams": n})
        missing = len(rows) - n
        if missing: warn.append(f"{LABEL[src]} from your saved page: {missing} teams weren't on it and keep Warren Nolan's rank.")
    return info, warn

if __name__ == "__main__":      # python -m bracketology.sources.owner_ranks add kenpom|torvik FILE [SEASON]
    if len(sys.argv) < 4 or sys.argv[1] != "add": raise SystemExit(__doc__)
    from . import warrennolan
    season = int(sys.argv[4]) if len(sys.argv) > 4 else 2027
    universe = {key(r["team"]) for r in warrennolan.collect(season)["rows"]}
    rec = add(sys.argv[2], sys.argv[3], season, universe)
    print(f"{rec['path']}: {rec['teams']} teams, page says {rec['page_through']!r}; unmatched {len(rec['unmatched'])}: {rec['unmatched'][:8]}")
    print("top 10:", list(rec["ranks"].items())[:10])
