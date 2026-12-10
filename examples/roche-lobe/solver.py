"""Generate a two-stratum cover and independently reproducible point witnesses."""
import argparse
import re
from pathlib import Path
from fractions import Fraction as Q
import barycentric
from protocol import (CFG, HOME, STRATA, Budget, Stop, check_manifest, digest, inspect_point,
                      label, pack, publish_run, require)


def run(model, points, cap, depth, emit):
    budget = Budget(cap)
    leaves = count = 0
    try:
        for name, a, b in STRATA:
            stack = [("",a,b)]
            while stack:
                path,l,h = stack.pop()
                budget.visit(f"{name}:{path}")
                bounds = model.boxes(l,h)
                row = {"kind":"box","stratum":name,"path":path,"mass":pack((l,h)),
                       "margins":[pack(pair) for pair in bounds]}
                if all(lo > 0 for lo,hi in bounds):
                    emit({**row,"action":"LEAF","claim":label(name)})
                    leaves += 1
                elif l == h or len(path) >= depth:
                    emit({**row,"action":"UNRESOLVED"})
                    raise Stop("UNRESOLVED")
                else:
                    emit({**row,"action":"SPLIT"})
                    mid = (l+h)/2
                    stack.extend([(path+"1",mid,h),(path+"0",l,mid)])
        for token in points:
            budget.visit("point "+token)
            m = Q(token)
            data = model.point(m)
            emit({"kind":"point","mass":token,**data})
            inspect_point(m,data)
            count += 1
        status, reason = "COVERED", None
    except Stop as exc:
        status, reason = exc.status, str(exc)
    except (ValueError, ArithmeticError) as exc:
        status, reason = "UNCONFIRMED", str(exc)
    return {"status":status,"reason":reason,"calls":budget.used,"limit":cap,
            "leaves":leaves,"points":count,"position":budget.position}


def main():
    from entry import verify
    parser = argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--execution-approval",required=True)
    args = parser.parse_args()
    require(re.fullmatch("[0-9a-f]{40}",args.execution_approval) and
            args.execution_approval != CFG["ruling"], "separate Judge execution approval required")
    check_manifest("SHA256SUMS.txt")
    require(verify()["status"]=="PASS","entry gate")
    result = publish_run(args.out, lambda emit: run(barycentric, CFG["points"], CFG["calls"]["solver"],
                         CFG["depth"]["solver"], emit), {"approval":args.execution_approval,
                         "manifest":digest(HOME/"SHA256SUMS.txt")})
    return 0 if result["status"]=="COVERED" else 2

if __name__=="__main__":
    raise SystemExit(main())
