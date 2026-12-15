from datetime import date
from bracketology import early

SS = date(2027, 3, 14)

def rows(n=40, games=4):
    # model loves team 0; outside ranks put it 30th
    out = [{"key": f"t{i}", "w": games, "l": 0, "rank_score": 100 - i, "r_net": i + 1, "r_bpi": i + 1, "r_kp": i + 1, "r_trk": i + 1, "r_wab": i + 1} for i in range(n)]
    out[0].update(r_net=30, r_bpi=30, r_kp=30, r_trk=30, r_wab=30)
    return out

def test_weight_schedule():
    assert early.weight(date(2026, 11, 16), SS) == 0.8
    assert early.weight(date(2027, 3, 13), SS) == 0.8          # heavy all season, no fade
    assert early.weight(SS, SS) == 0 and early.weight(date(2027, 3, 20), SS) == 0
    assert early.weight(date(2026, 11, 16), None) == 0

def test_unmarked_rows_never_change():
    r = rows(); before = [x["rank_score"] for x in r]
    early.stabilize(r)
    assert [x["rank_score"] for x in r] == before

def test_selection_sunday_is_a_no_op():
    r = rows(games=30); early.mark(r, SS, SS); before = [x["rank_score"] for x in r]
    early.stabilize(r)
    assert [x["rank_score"] for x in r] == before

def test_blend_moves_outlier_and_keeps_score_set():
    r = rows(); early.mark(r, date(2027, 2, 1), SS); scores = sorted(x["rank_score"] for x in r)
    early.stabilize(r)
    order = [x["key"] for x in sorted(r, key=lambda x: -x["rank_score"])]
    assert order.index("t0") > 15
    assert sorted(x["rank_score"] for x in r) == scores
    assert r[0]["model_pos"] == 1 and r[0]["outside_rank"] == 30

def test_wab_is_one_of_the_outside_ranks():
    r = rows(); r[0]["r_wab"] = 1; r[0]["r_net"] = 1          # median of 1,30,30,30,1 = 30
    early.mark(r, date(2027, 2, 1), SS); early.stabilize(r)
    assert "r_wab" in early.OUTSIDE and r[0]["outside_rank"] == 30
    r = rows(); r[0]["r_wab"] = 1; r[0]["r_net"] = 1; r[0]["r_kp"] = 1
    early.mark(r, date(2027, 2, 1), SS); early.stabilize(r)
    assert r[0]["outside_rank"] == 1

def test_field_follows_blend():
    r = rows()
    for i, x in enumerate(r): x["p_in"] = 1 - i / 100
    early.mark(r, date(2027, 2, 1), SS); pins = sorted(x["p_in"] for x in r)
    early.stabilize(r)
    assert sorted(x["p_in"] for x in r) == pins                       # same values, re-dealt
    by_p = [x["key"] for x in sorted(r, key=lambda x: -x["p_in"])]
    by_s = [x["key"] for x in sorted(r, key=lambda x: -x["rank_score"])]
    assert by_p == by_s and by_p.index("t0") > 15
