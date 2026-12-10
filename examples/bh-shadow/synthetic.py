"""Manufactured positive-half-line quadratic, corrupted certificates and clock fixtures."""
import argparse
from copy import deepcopy
from fractions import Fraction as Q
from pathlib import Path
import sympy as sp
from entry import assess
from polar import positive_roots
from protocol import CFG, require, save
from reader import audit
from solver import campaign
from vertical import query


class ToyProducer:
    @staticmethod
    def derive():
        return {"manufactured":"(y-1)^2=(z-1)(3-z), y>0; constant=(z-2)^2"}

    @staticmethod
    def bounds(l,h):
        return Q(1),Q(1)

    @staticmethod
    def table():
        return {"inside":0,"outside":2,"horizon":1,"rim":None}

    @staticmethod
    def point(z):
        z = Q(z)
        y = sp.Symbol("y")
        p = sp.Poly(y*y-2*y+(z-2)**2,y,domain="QQ")
        d = (z-1)*(3-z)
        side = "rim" if not d else "inside" if d<0 else "horizon" if p.eval(0)==0 else "outside"
        n = positive_roots(p)
        return {"side":side,"count":None if side=="rim" else n,"positive_roots":n}


class ToyReader:
    @staticmethod
    def derive():
        return {"minimum":"value at y=1 is (z-2)^2-1"}

    @staticmethod
    def bounds(l,h):
        # Natural enclosure of u+(1-u) on this toy chart.
        return l+1-h,h+1-l

    @staticmethod
    def table():
        return {"horizon":1,"inside":0,"rim":None,"outside":2}

    @staticmethod
    def point(z):
        z = Q(z)
        value = (z-2)**2
        side = "inside" if value>1 else "rim" if value==1 else "outside" if value else "horizon"
        p = [value,-2,1]
        sign_at_min,trace = query([-1,1],p,Q(0))
        count = 0 if sign_at_min>0 else None if sign_at_min==0 else 1+int(value>0)
        return {"side":side,"count":count,"trace":trace}


class Partial(ToyReader):
    @staticmethod
    def bounds(l,h):
        return (Q(1),Q(1)) if h<=Q(1,2) else (Q(0),Q(2))


def tests():
    points = [(z,) for z in ("0","1/2","1","3/2","2","9/4","5/2")]
    runs = {}
    for cap in CFG["synthetic_caps"]:
        ledger = []
        summary = campaign(ToyProducer,points,cap,6,ledger.append)
        runs[f"solver_{cap}"] = {"summary":summary,"ledger":ledger}
    good = runs["solver_32"]
    require(good["summary"]["status"]=="COVERED" and runs["solver_2"]["summary"]["status"]=="BUDGET",
            "toy producer outcomes")
    def check(ledger,cap=32,model=ToyReader,depth=8):
        trace = []
        result = audit(model,points,good["summary"],ledger,cap,depth,trace.append)
        return {"summary":result,"ledger":trace}
    for cap in CFG["synthetic_caps"]:
        runs[f"reader_{cap}"] = check(good["ledger"],cap)
    accepted = runs["reader_32"]["summary"]
    require(accepted["status"]=="VERIFIED" and accepted["splits"]==1 and accepted["extra_depth"]==1
            and runs["reader_2"]["summary"]["status"]=="BUDGET","reader toy outcomes")
    corruptions = {}
    for defect in ("wrong_count","swapped_sides","horizon_as_outside","missing_leaf","point_change"):
        forged = deepcopy(good["ledger"])
        claim = forged[1]["claim"]
        if defect=="wrong_count":
            claim["outside"]=3
        elif defect=="swapped_sides":
            claim["inside"],claim["outside"]=claim["outside"],claim["inside"]
        elif defect=="horizon_as_outside":
            claim["horizon"]=2
        elif defect=="missing_leaf":
            del forged[1]
        else:
            forged[-1]["side"]="inside"
        bad = check(forged)
        require(bad["summary"]["status"]=="UNCONFIRMED",defect)
        corruptions[defect]=bad
    partial = check(good["ledger"],model=Partial,depth=2)
    require(partial["summary"]["status"]=="UNRESOLVED" and partial["summary"]["leaves"]==0
            and any(row.get("action")=="PROVED" for row in partial["ledger"]),"two children required")
    corruptions["one_child_only"]=partial

    # The receipt schema uses the fixed identifiers; payloads and times are invented.
    fake = []
    for j,alpha,beta,side,count in CFG["entry"]:
        fake.append({"coordinates":[j,alpha,beta],"status":"COMPLETE","wall_ns":0,
                     **{k:{"cpu_ns":0,"raw":{"side":side,"count":count}} for k in ("solver","reader")}})
    gates={"zero_cpu":assess(fake)}
    for name in ("wrong_count","cpu_upper","wall_upper"):
        receipts = deepcopy(fake)
        if name=="wrong_count":
            receipts[0]["reader"]["raw"]["count"]+=1
        elif name=="cpu_upper":
            receipts[0]["solver"]["cpu_ns"]=CFG["entry_limits"]["each_cpu_s"]*10**9+1
        else:
            receipts[0]["wall_ns"]=CFG["entry_limits"]["wall_s"]*10**9+1
        gates[name]=assess(receipts)
    require(gates["zero_cpu"]["status"]=="PASS" and all(row["status"]=="STOP" for key,row in gates.items()
                                                       if key!="zero_cpu"),"manufactured receipts")
    return {"status":"PASS","runs":runs,"corruptions":corruptions,"gate_tests":gates}


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out",type=Path)
    args = ap.parse_args()
    record=tests()
    save(args.out,record)
    print({k:(v["summary"]["status"],v["summary"]["calls"]) for k,v in record["runs"].items()})
