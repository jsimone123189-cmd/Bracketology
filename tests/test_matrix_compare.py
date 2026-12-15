from bracketology import matrix_compare as mc

HTML = """<p>Updated December 12</p><table>
<tr><td>1</td><td>Houston</td><td>Big 12</td><td>1.00</td><td>4</td><td></td><td>1</td><td>1</td><td>1</td><td>1</td></tr>
<tr><td>5</td><td>St. John's</td><td>Big East</td><td>2.75</td><td>4</td><td></td><td>2</td><td>3</td><td>3</td><td>3</td></tr>
<tr><td>Gonzaga</td><td>WCC</td><td>8.50</td><td>4</td><td>8</td><td>9</td><td>8</td><td>9</td><td>Gonzaga</td></tr>
<tr><td>Colgate</td><td>Patriot</td><td>16.00</td><td>1</td><td>16</td><td>Colgate</td></tr></table>"""

def test_parse_and_compare():
    mx = mc.parse(HTML)
    assert mx["updated"] == "December 12" and mx["n_brackets"] == 4
    assert mx["teams"]["stjohns"]["avg"] == 2.75 and mx["teams"]["gonzaga"]["lo"] == 8
    rv = {"brackets": {"B3_manual": {"houston": 1, "stjohns": 5, "colgate": 16}},
          "teams": [{"key": "houston", "team": "Houston", "confidence": .9}, {"key": "stjohns", "team": "St. John's (NY)", "confidence": .3},
                    {"key": "colgate", "team": "Colgate", "confidence": .8}], "outside": [{"key": "gonzaga", "team": "Gonzaga", "p_in": .4}], "all_info": {}}
    kinds = {r["key"]: r["kind"] for r in mc.compare(rv, mx)["rows"]}
    assert kinds == {"stjohns": "lower", "gonzaga": "only_them", "colgate": "minority"}
