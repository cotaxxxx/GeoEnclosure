"""Manufactured six-gap family; both searches and readers, complete traces and tampering."""
import argparse
import gzip
import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from campaign import Meter, make, check, replay_leaf
from geometry import CHART
from interval import CFG,S
from io_record import encode,save


def ensure(test,why):
    if not test:
        raise ValueError(why)


def run():
    trials={}
    corrupt={}
    traces=[]
    for mode in ("naive","geo"):
        for cap in CFG["synthetic_caps"]:
            rows=[]
            producer=make(mode,True,cap,rows.append)
            reader=check(mode,True,cap,producer,rows)
            trials[mode+"_"+str(cap)]={"solver":producer,"reader":reader}
            traces.extend({"mode":mode,"cap":cap,"row":r} for r in rows)
            if cap==2:
                ensure(producer["status"]=="BUDGET" and reader["status"]=="BUDGET","small budget")
                continue
            ensure(producer["status"]=="COVERED" and reader["status"]=="VERIFIED" and reader["count"]==1,"linear family")
            for mutation in ("count","class","missing","false_exclusion"):
                altered=deepcopy(rows)
                claim=deepcopy(producer)
                k=next(i for i,r in enumerate(altered) if r.get("tag")=="R")
                if mutation=="count":
                    claim["count"]=2
                elif mutation=="missing":
                    del altered[k]
                elif mutation=="class":
                    altered[k]["tag"]="C"
                else:
                    # All R leaves are changed; at least one contains the actual regular root.
                    for row in altered:
                        if row.get("tag")=="R":
                            row["tag"]="NO"
                    claim["nodes"]["NO"]+=claim["nodes"].pop("R")
                out=check(mode,True,cap,claim,altered)
                ensure(out["status"]=="UNCONFIRMED",mutation)
                corrupt[mode+"_"+mutation]=out
    # Manufactured leaf predicates check both siblings in the reader's fallback.
    X=((0,S),)
    def children_ok(ch,box,*args):
        return None if box==X else "NO"
    def right_open(ch,box,*args):
        return "NO" if box[0][1]<=S//2 else None
    extra={}
    for key,test in [("both",children_ok),("right_unresolved",right_open)]:
        meter=Meter(20)
        with patch("campaign.classify",test):
            ok=replay_leaf(CHART["A"],X,"NO",True,{},meter,1)
        extra[key]={"verified":ok,"calls":meter.used}
    ensure(extra["both"]["verified"] and not extra["right_unresolved"]["verified"],"reader siblings")
    return {"status":"PASS","family":"successive gap differences","runs":trials,"tamper":corrupt,
            "reader_children":extra},traces


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    dest=p.parse_args().out
    dest.mkdir(exist_ok=False)
    result,trace=run()
    save(dest/"results.json",result)
    with (dest/"ledger.jsonl.gz").open("xb") as raw:
        with gzip.GzipFile(filename="",fileobj=raw,mode="wb",mtime=0) as f:
            for row in trace:
                f.write((encode(row)+"\n").encode())
    print({k:(v["solver"]["status"],v["solver"]["calls"],v["reader"]["status"]) for k,v in result["runs"].items()})
