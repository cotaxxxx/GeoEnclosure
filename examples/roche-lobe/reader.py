"""Verify original coverage and re-prove each leaf with independent distance bounds."""
import argparse
import json
from pathlib import Path
from fractions import Fraction as Q
import distance
from protocol import (Budget, CFG, HOME, LIMITS, STRATA, Stop, check_manifest, compare_points,
                      digest, load, pack, publish_run, require, unpack)


def run(model, points, source, records, cap, depth, emit):
    budget = Budget(cap)
    leaves = count = splits = source_rows = deepest = 0
    rows = iter(records)
    try:
        require(source["status"]=="COVERED","producer incomplete")
        for name,a,b in STRATA:
            frontier = [("",a,b)]
            while frontier:
                path,l,h = frontier.pop()
                budget.position = f"source {name}:{path}"
                row = next(rows,None)
                source_rows += 1
                require(row and (row["kind"],row["stratum"],row["path"],row["mass"]) ==
                        ("box",name,path,pack((l,h))), "missing or displaced box")
                margins = list(map(unpack,row["margins"]))
                require(len(margins)==3, "three producer margins")
                if row["action"]=="SPLIT":
                    budget.visit(budget.position)
                    require(l<h and len(path)<CFG["depth"]["solver"],"invalid split")
                    mid = (l+h)/2
                    frontier.extend([(path+"1",mid,h),(path+"0",l,mid)])
                    continue
                order = [">","=" if name=="atom" else ">",">","="]
                require(row["action"]=="LEAF" and row["claim"]=={"order":order,"normalized_lower":CFG["lower"]},
                        "order, equality or normalized constants")
                require(all(lo>0 for lo,hi in margins),"unsigned producer margin")
                own = [("",l,h)]
                while own:
                    sub,left,right = own.pop()
                    budget.visit(f"{name}:{path}/{sub}")
                    deepest = max(deepest,len(sub))
                    bounds = model.lower_bounds(left,right)
                    event = {"kind":"reader_box","stratum":name,"source":path,"sub":sub,
                             "mass":pack((left,right)),"own_lower":list(map(str,bounds))}
                    if all(x>y for x,y in zip(bounds,LIMITS,strict=True)):
                        emit({**event,"action":"PROVED"})
                    elif left==right or len(sub)>=depth:
                        emit({**event,"action":"UNRESOLVED"})
                        raise Stop("UNRESOLVED")
                    else:
                        emit({**event,"action":"SPLIT"})
                        splits += 1
                        mid = (left+right)/2
                        own.extend([(sub+"1",mid,right),(sub+"0",left,mid)])
                leaves += 1
                emit({"kind":"leaf_verified","stratum":name,"source":path,"order":order})
        for token in points:
            budget.visit("point "+token)
            row = next(rows,None)
            source_rows += 1
            require(row and row["kind"]=="point" and row["mass"]==token,"missing or displaced point")
            own = model.point(Q(token))
            emit({"kind":"reader_point","mass":token,**own})
            compare_points(Q(token), row, own)
            count += 1
        require(next(rows,None) is None and source_rows==source["calls"]<=source["limit"]<=CFG["calls"]["solver"],
                "extra rows or producer budget")
        require((leaves,count)==(source["leaves"],source["points"]),"producer totals")
        status, reason = "VERIFIED", None
    except Stop as exc:
        status, reason = exc.status,str(exc)
    except (ValueError, KeyError, TypeError, IndexError, ArithmeticError) as exc:
        status, reason = "UNCONFIRMED",str(exc)
    return {"status":status,"reason":reason,"calls":budget.used,"limit":cap,"leaves":leaves,
            "points":count,"extra_splits":splits,"extra_depth":deepest,"position":budget.position}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    require(not args.out.resolve().is_relative_to(args.source.resolve()),"separate output")
    check_manifest("SHA256SUMS.txt")
    def execute(emit):
        res = load(args.source/"result.json")
        ledger = args.source/"ledger.jsonl"
        require(load(args.source/"identity.json")["manifest"]==digest(HOME/"SHA256SUMS.txt"),"source identity")
        require(digest(ledger)==res["ledger_sha256"],"source ledger SHA-256")
        with ledger.open() as stream:
            return run(distance, CFG["points"],res,map(json.loads,stream),CFG["calls"]["reader"],
                       CFG["depth"]["reader"],emit)
    result = publish_run(args.out,execute,{"source":str(args.source),"manifest":digest(HOME/"SHA256SUMS.txt")})
    return 0 if result["status"]=="VERIFIED" else 2

if __name__=="__main__":
    raise SystemExit(main())
