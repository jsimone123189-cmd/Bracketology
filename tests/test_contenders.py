import json

ROW = "<tr><td>{r}</td><td>{t} 1</td><td>B10</td><td>10-1</td><td>{n}</td><td>120.0</td><td>{o}</td><td>90.0</td><td>{d}</td><td>70.0</td><td>50</td><td>+.010</td><td>100</td><td>+5.00</td><td>60</td><td>110.0</td><td>70</td><td>105.0</td><td>80</td><td>+2.00</td><td>90</td></tr>"

def test_parse_reads_ranks_and_strips_seed():
    from bracketology.sources.kenpom_archive import parse
    t = parse("<table><tr><th>Rk</th></tr>" + ROW.format(r=1, t="Illinois", n="+39.04", o=1, d=13) + "</table>")[0]
    assert t["team"] == "Illinois" and t["net"] == 39.04 and (t["off_rank"], t["def_rank"], t["sos_rank"], t["opp_off_rank"]) == (1, 13, 60, 70)

def test_screen_tiers(tmp_path):
    from bracketology import contenders as c
    p = tmp_path / "ch.json"
    p.write_text(json.dumps({"champions": [{"when": "dec", "net_rank": n, "off_rank": n, "def_rank": n} for n in (1, 2, 3, 4, 10)]}))
    real = c.CHAMPS; c.CHAMPS = str(p)
    try:
        prof = c.profile("dec", str(p)); assert prof["net"]["worst"] == 10
        teams = [{"rank": 2, "off_rank": 2, "def_rank": 2}, {"rank": 9, "off_rank": 2, "def_rank": 2}, {"rank": 11, "off_rank": 1, "def_rank": 1}]
        got = c.screen(teams, "dec")
        assert [t["tier"] for t in got] == ["title profile", "long shot"]      # the rank-11 team is outside every champion's range
    finally: c.CHAMPS = real

def test_win_chance_is_symmetric():
    from bracketology.contenders import win_chance
    a = {"net": 30.0, "tempo": 70.0}; b = {"net": 20.0, "tempo": 66.0}
    m, p = win_chance(a, b); m2, p2 = win_chance(b, a)
    assert round(m, 2) == 6.8 and abs(p + p2 - 1) < 1e-9 and 0.7 < p < 0.8
