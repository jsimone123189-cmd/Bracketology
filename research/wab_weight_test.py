"""2026-12-24 owner question: heavier WAB weight in the early board? Run: PYTHONPATH=src .venv/bin/python research/wab_weight_test.py"""
import statistics, sys
sys.path.insert(0,'research'); sys.path.insert(0,'src')
import blend_test as bt
from bracketology import model, project
seasons={**bt.PRIMARY, **bt.SECONDARY}
A=(0,0.2,0.33,0.5,0.67)
res={}
for season,stamp in seasons.items():
    rows,day=bt.asof_rows(season,stamp)
    m=model.Model().fit(project.training_rows(exclude=(season,)))
    model.prepare(rows); m.score(rows)
    for i,r in enumerate(sorted(rows,key=lambda r:-r["rank_score"])): r["mp"]=i+1
    for i,r in enumerate(sorted(rows,key=lambda r:-r["wab"])): r["ow"]=i+1
    line,atl,champs,slots=bt.truth(season)
    for name in ["current"]+[f"WAB {a:.0%}" for a in A]:
        for r in rows:
            wab=r.get("r_wab") or r["ow"]
            oth=[r[c] for c in ("r_net","r_bpi","r_kp","r_trk") if c in r]
            if name=="current": o=statistics.median(oth+[wab])
            else:
                a=float(name.split()[1].rstrip('%'))/100; o=(1-a)*statistics.median(oth)+a*wab
            r["b"]=0.2*r["mp"]+0.8*o
        order=[r["key"] for r in sorted(rows,key=lambda r:(r["b"],r["mp"]))]
        res.setdefault(name,{})[f"{season}@{day}"]=bt.evaluate(order,line,atl,champs,slots)[:2]
for n,v in res.items():
    prim=[v[k] for k in v if not k.startswith("2022")]
    print(f"{n:10} Dec/Jan avg err {statistics.mean(e for e,_ in prim):.3f} misses {sum(m for _,m in prim):2d} | "+"  ".join(f"{k[:4]} {e:.2f}/{m}" for k,(e,m) in v.items()))
