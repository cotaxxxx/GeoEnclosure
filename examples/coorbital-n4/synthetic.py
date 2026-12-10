"""Manufactured four-gap family; both searches and readers, complete traces and tampering."""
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
                ensure(producer["status"]=="BUDGET" and reader["status"]=="UNCONFIRMED" and reader["reason"]=="source incomplete: BUDGET","incomplete source")
                continue
            ensure(producer["status"]=="COVERED" and reader["status"]=="VERIFIED" and reader["count"]==1,"linear family")
            small_reader=check(mode,True,2,producer,rows)
            ensure(small_reader["status"]=="BUDGET","reader limit on complete source")
            trials[mode+"_reader_2_full_source"]={"reader":small_reader}
            for mutation in ("count","class","missing","false_exclusion"):
                altered=deepcopy(rows)
                claim=deepcopy(producer)
                k=next(i for i,r in enumerate(altered) if r.get("tag")=="E3")
                if mutation=="count":
                    claim["count"]=2
                elif mutation=="missing":
                    del altered[k]
                elif mutation=="class":
                    altered[k]["tag"]="E2"
                else:
                    # All E3 leaves are changed; at least one contains the actual regular root.
                    for row in altered:
                        if row.get("tag")=="E3":
                            row["tag"]="NO"
                    claim["nodes"]["NO"]+=claim["nodes"].pop("E3")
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
    # Two valid artificial class names, both supported by a genuine simple root
    # of the manufactured polynomial (x-1/4)(x-3/4).
    known={"left":S//4,"right":3*S//4}
    def named_roots(ch,box,*args):
        lo,hi=box[0]
        labels=[name for name,x in known.items() if lo<=x<=hi]
        return labels[0] if len(labels)==1 else None if labels else "NO"
    swapped={}
    with patch("campaign.classify",named_roots):
        for name,x in known.items():
            domain=((x-S//16,x+S//16),)
            for claim in known:
                ok=replay_leaf(CHART["A"],domain,claim,True,known,Meter(100),4)
                ensure(ok==(name==claim),"two registered artificial names")
                swapped[name+"_"+claim]=ok
    return {"status":"PASS","two_class_labels":swapped,"family":"successive gap differences","runs":trials,"tamper":corrupt,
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
    print({k:{role:(record["status"],record["calls"]) for role,record in v.items()} for k,v in result["runs"].items()})
