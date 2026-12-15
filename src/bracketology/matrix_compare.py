from __future__ import annotations
"""Private comparison with today's Bracket Matrix (owner request 2026-12-15). Review page only.
Comparison, never an input: nothing here touches the model, the field, a line, or the public site. It lists where the owner's
board sits 2+ lines from the Matrix average (or in/out disagrees), with our confidence, so the owner can decide for himself.
Backtest (research/confidence_edge_test.py): on Selection Sunday, overriding the consensus wherever v2.0 was confident lost
2-14 points a season, so a big gap here is a reason to look, not evidence we're right."""
import html, re
from .http import fetch
from .teams import key

URL = "https://bracketmatrix.com/"
ALIAS = {"massachusettslowell": "umasslowell"}

def k(name: str) -> str:
    x = key(name); return ALIAS.get(x, x)

def parse(text: str) -> dict:
    teams = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", text, re.S):
        c = [html.unescape(re.sub(r"<[^>]+>|&nbsp;|\s+", " ", x)).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        for i in range(2, len(c) - 2):
            if re.fullmatch(r"\d+\.\d\d", c[i]) and re.fullmatch(r"\d+", c[i + 1]):
                picks = [int(x) for x in c[i + 2:] if re.fullmatch(r"\d{1,2}", x)]
                teams[k(c[i - 2])] = {"team": c[i - 2], "avg": float(c[i]), "n": int(c[i + 1]), "lo": min(picks, default=None), "hi": max(picks, default=None)}
                break
    m = re.search(r"Updated\s+([A-Z][a-z]+\s+\d{1,2})", text)
    return {"updated": m.group(1) if m else None, "n_brackets": max((t["n"] for t in teams.values()), default=0), "teams": teams}

def compare(rv: dict, mx: dict, gap: float = 2.0) -> dict:
    """rv = a built review. Uses the owner's current board (B3: model plus his logged edits)."""
    T = mx["teams"]; N = mx["n_brackets"] or 1; ours = rv["brackets"]["B3_manual"]; info = {t["key"]: t for t in rv["teams"]}
    out_info = {t["key"]: t for t in rv.get("outside", [])}; rows = []
    for tk, line in ours.items():
        t = info.get(tk) or {}; m = T.get(tk); name = t.get("team") or rv["all_info"].get(tk, {}).get("team", tk)
        conf = t.get("confidence")
        if not m or m["n"] < N / 2:
            rows.append({"key": tk, "team": name, "kind": "only_us" if not m or not m["n"] else "minority", "our_line": line, "matrix_avg": m and m["avg"], "matrix_n": m["n"] if m else 0, "confidence": conf})
        elif abs(line - m["avg"]) >= gap:
            rows.append({"key": tk, "team": name, "kind": "higher" if line < m["avg"] else "lower", "our_line": line, "matrix_avg": m["avg"], "matrix_n": m["n"],
                         "matrix_range": [m["lo"], m["hi"]], "outside_range": not (m["lo"] <= line <= m["hi"]), "confidence": conf})
    for tk, m in T.items():
        if tk not in ours and m["n"] >= N / 2:
            o = out_info.get(tk, {})
            rows.append({"key": tk, "team": o.get("team") or m["team"], "kind": "only_them", "our_line": None, "matrix_avg": m["avg"], "matrix_n": m["n"],
                         "confidence": None, "p_in": o.get("p_in")})
    rows.sort(key=lambda r: -(abs((r["our_line"] or 17) - (r["matrix_avg"] or 17))))
    return {"updated": mx["updated"], "n_brackets": N, "gap": gap, "rows": rows, "matrix": T,
            "note": "Comparison only, never an input. In backtests, overriding the consensus where our confidence was high still lost points on Selection Sunday."}

def collect() -> dict:
    return parse(fetch(URL, ttl=6 * 3600))
