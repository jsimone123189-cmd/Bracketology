import json
from datetime import datetime, timezone, timedelta
import pytest
from bracketology.sources import owner_ranks as orr
from bracketology.teams import key

NAMES = ["Duke", "Houston", "Texas A&M", "Texas", "Saint Mary's", "Iowa St.", "North Carolina"] + [f"Team{chr(65+i//26)}{chr(65+i%26)}" for i in range(320)]
U = {key(n) for n in NAMES}
NOW = datetime(2027, 2, 1, 12, tzinfo=timezone.utc)

def page(order, kp=True):
    head = '<html><body><p>Data through games of Saturday, January 31</p><script>var x="1 Duke";</script><table><thead><tr><th>Rk</th><th>Team</th><th>Conf</th></tr></thead><tbody>'
    rows = "".join(f'<tr class="tier"><td class="hard_left">{i}</td><td class="next_left"><a href="team.php?team={n}">{n}</a> <span class="seed">{1 if i < 5 else ""}</span></td><td><a>ACC</a></td><td>20-3</td><td>+30.1</td></tr>'
                   + ('<tr class="thead2"><th>Rk</th><th>Team</th></tr>' if i % 40 == 0 else "") for i, n in enumerate(order, 1))
    return head + rows + "</tbody></table><div>Signed in as someone@example.com</div></body></html>"

def test_reads_saved_page_longest_name_and_keeps_only_ranks(tmp_path):
    order = ["Houston", "Texas A&M", "Texas", "Duke"] + NAMES[4:]
    f = tmp_path / "kp.html"; f.write_text(page(order))
    rec = orr.add("kenpom", str(f), 2027, U, NOW, outdir=str(tmp_path / "out"))
    r = rec["ranks"]
    assert r[key("Houston")] == 1 and r[key("Texas A&M")] == 2 and r[key("Texas")] == 3 and r[key("Duke")] == 4 and rec["teams"] == len(NAMES)
    assert "January 31" in rec["page_through"]
    saved = open(rec["path"]).read()
    assert "example.com" not in saved and "<" not in saved          # never the page itself

def test_short_page_is_refused(tmp_path):
    f = tmp_path / "kp.html"; f.write_text(page(NAMES[:40]))
    with pytest.raises(SystemExit): orr.add("kenpom", str(f), 2027, U, NOW, outdir=str(tmp_path))

def rows():
    return [{"team": n, "key": key(n), "r_kp": 99, "r_trk": 98} for n in NAMES]

def rec(src, order, age_h=3):
    return {"source": src, "captured_at": (NOW - timedelta(hours=age_h)).strftime("%Y-%m-%dT%H:%M:%SZ"), "ranks": {key(n): i for i, n in enumerate(order, 1)}}

def test_fresh_file_replaces_warren_nolan_only_for_its_source():
    r = rows(); info, warn = orr.apply(r, [rec("kenpom", NAMES)], NOW)
    assert r[0]["r_kp"] == 1 and r[0]["r_trk"] == 98 and info["r_kp_source"] == "owner_page" and info["r_trk_source"] == "warren_nolan" and not warn

def test_stale_file_is_not_used_and_says_so():
    r = rows(); info, warn = orr.apply(r, [rec("torvik", NAMES, age_h=72)], NOW)
    assert r[0]["r_trk"] == 98 and "days old" in warn[0]

def test_newest_file_wins_and_missing_teams_are_reported():
    r = rows(); info, warn = orr.apply(r, [rec("kenpom", list(reversed(NAMES)), 20), rec("kenpom", NAMES[1:], 1)], NOW)
    assert r[1]["r_kp"] == 1 and r[0]["r_kp"] == 99 and "1 teams" in warn[0]

def test_no_files_changes_nothing():
    r = rows(); info, warn = orr.apply(r, [], NOW)
    assert r[0]["r_kp"] == 99 and not warn
