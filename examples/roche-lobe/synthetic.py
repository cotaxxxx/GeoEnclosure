"""Invented ordered levels exercise both workflows without evaluating the physical model."""
import argparse
import copy
from pathlib import Path
from fractions import Fraction as Q
import reader
import solver
from entry import assess
from protocol import CFG, pack, require, save

class Made:
    @staticmethod
    def boxes(l,h):
        return [(Q(1),Q(1))]*3

    @staticmethod
    def point(u):
        d = 3-u*(1-u)
        levels = [d,d]
        for gap in (u,u*(1-2*u),u):
            levels.insert(0,levels[0]+gap)
        return {"C":[pack((v,v)) for v in levels]}

class Independent:
    @staticmethod
    def lower_bounds(l,h):
        # Natural enclosure of (1-2u)+2u, which is identically one.
        return (1-2*h+2*l,)*3

    @staticmethod
    def point(u):
        d = 3-u+u*u
        return {"C":[pack((v,v)) for v in (3+2*u-u*u,3+u-u*u,3+u*u,d,d)]}

class Partial(Independent):
    @staticmethod
    def lower_bounds(l,h):
        return (Q(1) if h<=Q(1,4) else Q(0),)*3


def tests():
    tokens = ["1/8","1/4","1/2"]
    runs = {}
    for cap in CFG["synthetic_caps"]:
        log = []
        result = solver.run(Made,tokens,cap,8,log.append)
        runs[f"solver_{cap}"] = {"summary":result,"ledger":log}
    good = runs["solver_32"]
    require(good["summary"]["status"]=="COVERED" and runs["solver_2"]["summary"]["status"]=="BUDGET",
            "producer toy outcomes")

    def audit(rows,cap=32,model=Independent,depth=8):
        log = []
        result = reader.run(model,tokens,good["summary"],rows,cap,depth,log.append)
        return {"summary":result,"ledger":log}
    for cap in CFG["synthetic_caps"]:
        runs[f"reader_{cap}"] = audit(good["ledger"],cap)
    independent = runs["reader_32"]["summary"]
    require(independent["status"]=="VERIFIED" and independent["extra_splits"]==1 and
            runs["reader_2"]["summary"]["status"]=="BUDGET","reader toy outcomes")
    corruptions = {}
    for name in ("swap_order","endpoint_equality","missing_leaf","missing_point","wrong_value"):
        rows = copy.deepcopy(good["ledger"])
        if name=="swap_order":
            rows[0]["claim"]["order"][0]="<"
        elif name=="endpoint_equality":
            rows[1]["claim"]["order"][1]=">"
        elif name=="missing_leaf":
            del rows[0]
        elif name=="missing_point":
            rows.pop()
        else:
            rows[-1]["C"][0]=["-1","-1"]
        check = audit(rows)
        require(check["summary"]["status"]=="UNCONFIRMED",name)
        corruptions[name]=check
    partial = audit(good["ledger"],model=Partial,depth=2)
    require(partial["summary"]["status"]=="UNRESOLVED" and partial["summary"]["leaves"]==0
            and any(e.get("action")=="PROVED" for e in partial["ledger"]),"both children required")
    corruptions["one_child_only"]=partial

    fake = [{"mass":token,"status":"COMPLETE","wall_ns":0,
             "solver":{"cpu_ns":0,"data":Made.point(Q(token))},
             "reader":{"cpu_ns":0,"data":Independent.point(Q(token))}} for token in CFG["entry"]]
    gates = {"zero_cpu":assess(fake)}
    for name in ("cpu_upper","wall_upper","wrong_order","forecast_upper"):
        rows = copy.deepcopy(fake)
        if name=="cpu_upper":
            rows[0]["reader"]["cpu_ns"]=2_000_000_001
        elif name=="wall_upper":
            rows[0]["wall_ns"]=20_000_000_001
        elif name=="forecast_upper":
            for role in ("solver","reader"):
                rows[0][role]["cpu_ns"]=2_000_000_000
        else:
            rows[0]["reader"]["data"]["C"][:2]=reversed(rows[0]["reader"]["data"]["C"][:2])
        gates[name]=assess(rows)
    require(gates["zero_cpu"]["status"]=="PASS" and all(v["status"]=="STOP" for k,v in gates.items()
            if k!="zero_cpu"),"manufactured entry criteria")
    return {"status":"PASS","model":"polynomial levels with consecutive gaps u, u(1-2u), u, 0",
            "runs":runs,"corruptions":corruptions,"entry_tests":gates}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    result=tests()
    save(args.out,result)
    print({k:(v["summary"]["status"],v["summary"]["calls"]) for k,v in result["runs"].items()})
