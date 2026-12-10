"""Manufactured height diagrams, conjugate roots and consistent corruptions of producer claims."""
import argparse
from collections import defaultdict
from copy import deepcopy
from fractions import Fraction as Q
from pathlib import Path
from unittest.mock import patch
import sympy as sp
from sympy.polys.fields import field
import forward
import reverse
from atlas import point_summary
from campaign import run
from entry import assess
from exact import CFG,X,Equation,Meter,Unresolved,add,box,mul,neg,poly,power,require,save

ENDS=(("negative","negative"),("zero","zero"),("negative","negative"),("negative","negative"))
TASKS=["global","2/3","1/2","1"]


class ToyForward:
    solve_chart=staticmethod(forward.solve_chart)
    @staticmethod
    def equation(piece,level):
        _,x=field("X",sp.QQ)
        f=1-64*(x-sp.QQ(5,8))**2 if piece==1 else x-2
        with patch.object(forward,"profile",return_value=(x,f,0*x)):
            return forward.equation(piece,level)
    @staticmethod
    def height(v,piece):
        if piece==1:
            return add(box(1),mul(box(-64),power(add(v,box(Q(-5,8))),2)))
        return add(v,box(-2))


class ToyReverse:
    solve_chart=staticmethod(reverse.solve_chart)
    @staticmethod
    def equation(piece,level):
        f=poly(1-(8*X-3)**2) if piece==1 else poly(-1-X)
        with patch.object(reverse,"profile",return_value=(f,poly(0),poly(1))):
            return reverse.equation(piece,level)
    @staticmethod
    def height(w,piece):
        if piece==1:
            return add(box(1),neg(power(add(mul(box(8),w),box(-3)),2)))
        return add(box(-1),neg(w))


def group(rows):
    out=defaultdict(list)
    for row in rows:
        out[row["task"]].append(row)
    return out


def tests():
    runs={}
    for cap in CFG["synthetic_caps"]:
        trace=[]
        result=run(ToyForward,TASKS,cap,trace.append,ends=ENDS)
        runs[f"solver_{cap}"]={"result":result,"trace":trace}
    good=runs["solver_10000"]
    require(good["result"]["status"]=="COVERED" and runs["solver_2"]["result"]["status"]=="BUDGET","toy producer")
    def check(cap,source,rows):
        trace=[]
        result=run(ToyReverse,TASKS,cap,trace.append,True,source,group(rows),ENDS)
        return {"result":result,"trace":trace}
    for cap in CFG["synthetic_caps"]:
        runs[f"reader_{cap}"]=check(cap,good["result"],good["trace"])
    cert=runs["reader_10000"]["result"]
    require(cert["status"]=="VERIFIED" and runs["reader_2"]["result"]["status"]=="BUDGET","toy reader")
    require([e["total"] for e in cert["tasks"]["global"]["leaves"]]==[1,6,3,0],"known answer at every level")
    require([cert["tasks"][t]["total"] for t in TASKS[1:]]==[6,3,1],"manufactured point counts")

    corrupt={}
    for defect in ("wrong_count","shifted_fold","axis_swap","missing_leaf"):
        result=deepcopy(good["result"])
        records=deepcopy(good["trace"])
        task="global" if defect in ("wrong_count","shifted_fold") else "2/3"
        val=result["tasks"][task]
        rows=[r for r in records if r["task"]==task]
        if defect=="wrong_count":
            val["leaves"][2]["total"]+=3
        elif defect=="shifted_fold":
            root=val["roots"][1][0]
            root.update(mu=["1/3","1/3"],beta=["2","2"])
        elif defect=="axis_swap":
            val["roots"][1][0]["location"]="off_axis"
        else:
            del records[next(i for i,r in enumerate(records) if r["task"]==task and
                             r["kind"]=="candidate" and r["tag"]=="physical")]
        for r in rows:
            if r["kind"]=="task_result":
                r["value"]=val
            if r["kind"]=="candidate" and r.get("root"):
                for z in val["roots"][r["piece"]]:
                    if z["v"]==r["root"]["v"]:
                        r["root"]=z
        rec=check(10000,result,records)
        require(rec["result"]["status"]=="UNCONFIRMED",defect)
        corrupt[defect]={"status":rec["result"]["status"],"failures":rec["result"]["failures"]}

    trace=[]
    try:
        eq=Equation(poly((8*X-3)*(5*X-2)),poly(0),True)
        reverse.solve_chart(eq,1,Q(0),Meter(1000),trace.append,max_depth=4)
    except Unresolved:
        require(any(e.get("tag")=="physical" for e in trace),"one recovered child")
    else:
        raise AssertionError("unfinished child certified")
    corrupt["partial_child"]={"status":"UNRESOLVED","trace":trace}

    # Manufactured algebraic value with one actual and one conjugate candidate.
    eq=Equation(poly(100*X-63),poly(1),False)
    log=[]
    roots=forward.solve_chart(eq,1,Q(0),Meter(1000),log.append)
    require(len(roots)==1 and any(e.get("tag")=="conjugate" for e in log),"conjugate filter")
    rev_eq=Equation(poly(37-100*X),poly(1),True)
    rev_log=[]
    rev_roots=reverse.solve_chart(rev_eq,1,Q(0),Meter(1000),rev_log.append)
    require(len(rev_roots)==1 and any(e.get("tag")=="conjugate" for e in rev_log),"reader conjugate")
    require(max(Q(roots[0]["v"][0]),Q(rev_roots[0]["v"][0]))<=min(Q(roots[0]["v"][1]),Q(rev_roots[0]["v"][1])),
            "artificial conjugate location")
    fake=[]
    for mu in CFG["entry"]:
        a=point_summary([[],[],[],[]],Q(mu))
        fake.append({"mu":mu,"status":"COMPLETE","wall_ns":0,
                     **{k:{"answer":deepcopy(a),"cpu_ns":0} for k in ("solver","reader")}})
    gates={"zero_cpu":assess(fake)}
    for tag in ("wrong_total","cpu_upper","wall_upper"):
        rows=deepcopy(fake)
        if tag=="wrong_total":
            rows[0]["reader"]["answer"]["total"]+=1
        elif tag=="cpu_upper":
            rows[0]["solver"]["cpu_ns"]=CFG["entry_limits"]["each_cpu"]*10**9+1
        else:
            rows[0]["wall_ns"]=CFG["entry_limits"]["pair_wall"]*10**9+1
        gates[tag]=assess(rows)
    require(gates["zero_cpu"]["status"]=="PASS" and all(v["status"]=="STOP" for k,v in gates.items() if k!="zero_cpu"),
            "synthetic entry")
    return {"status":"PASS","runs":runs,"corruptions":corrupt,"artificial_conjugates":{"solver":log,"reader":rev_log},"entry":gates}


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("out",type=Path)
    out=ap.parse_args().out
    record=tests()
    save(out,record)
    print({k:(v["result"]["status"],v["result"]["calls"]) for k,v in record["runs"].items()})
