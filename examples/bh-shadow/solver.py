"""Producer for universal sign obligations and an exact fixed point sample."""
import argparse
import re
from fractions import Fraction as Q
from pathlib import Path
import polar
from protocol import (CFG, ROOT, EXPECTED_TABLE, Counter, Stop, classification, digest, manifest,
                      pack, publish, require, samples)


def campaign(model, points, cap, depth, emit):
    budget = Counter(cap)
    leaves = seen = 0
    try:
        budget.visit("identities")
        emit({"kind":"algebra","identities":model.derive()})
        claim = model.table()
        require(claim==EXPECTED_TABLE,"branch table")
        stack = [("",Q(0),Q(1))]
        while stack:
            path,l,h = stack.pop()
            budget.visit("box "+path)
            low,high = model.bounds(l,h)
            require(low<=high,"producer interval")
            row = {"kind":"box","path":path,"v":pack((l,h)),"weight":pack((low,high))}
            if low>0:
                emit({**row,"action":"LEAF","claim":claim})
                leaves += 1
            elif len(path)>=depth:
                emit({**row,"action":"UNRESOLVED"})
                raise Stop("UNRESOLVED")
            else:
                emit({**row,"action":"SPLIT"})
                mid = (l+h)/2
                stack.extend([(path+"1",mid,h),(path+"0",l,mid)])
        for coordinates in points:
            budget.visit("point "+",".join(coordinates))
            raw = model.point(*coordinates)
            emit({"kind":"point","coordinates":list(coordinates),**raw})
            side,n = classification(raw)
            require(side in claim and n==claim[side],"point versus branch table")
            seen += 1
        status,reason = "COVERED",None
    except Stop as exc:
        status,reason = str(exc),str(exc)
    except (ValueError, ArithmeticError) as exc:
        status,reason = "UNCONFIRMED",str(exc)
    return {"status":status,"reason":reason,"where":budget.where,"calls":budget.used,"limit":cap,
            "leaves":leaves,"points":seen}


def main():
    from entry import verify
    ap = argparse.ArgumentParser()
    ap.add_argument("out",type=Path)
    ap.add_argument("--execution-approval",required=True)
    args = ap.parse_args()
    require(re.fullmatch("[0-9a-f]{40}",args.execution_approval) and args.execution_approval!=CFG["ruling"],
            "separate Judge execution approval required")
    manifest("SHA256SUMS.txt")
    require(verify()["status"]=="PASS","entry gate")
    result = publish(args.out,{"approval":args.execution_approval,"manifest":digest(ROOT/"SHA256SUMS.txt")},
                     lambda emit: campaign(polar,samples(),CFG["calls"]["solver"],CFG["depth"]["solver"],emit))
    return 0 if result["status"]=="COVERED" else 2

if __name__=="__main__":
    raise SystemExit(main())
