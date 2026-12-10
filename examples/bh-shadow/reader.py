"""Rebuild the cover and check each leaf on independent children if necessary."""
import argparse
import json
from fractions import Fraction as Q
from pathlib import Path
import vertical
from protocol import (CFG, ROOT, EXPECTED_TABLE, Counter, Stop, classification, digest, load, manifest,
                      pack, publish, require, samples, unpack)


def audit(model, points, source, rows, cap, depth, emit):
    budget = Counter(cap)
    leaves = seen = splits = deepest = consumed = 0
    stream = iter(rows)
    try:
        require(source["status"]=="COVERED","producer incomplete")
        budget.visit("identities")
        proof = model.derive()
        algebra = next(stream,None)
        consumed += 1
        require(algebra and algebra["kind"]=="algebra" and algebra["identities"],"algebra record missing")
        emit({"kind":"independent_algebra","identities":proof})
        claim = model.table()
        require(claim==EXPECTED_TABLE,"independent branch table")
        stack = [("",Q(0),Q(1))]
        while stack:
            path,l,h = stack.pop()
            budget.where = "producer box "+path
            row = next(stream,None)
            consumed += 1
            require(row and (row["kind"],row["path"],row["v"])==("box",path,pack((l,h))),
                    "missing or displaced producer box")
            source_low,source_high = unpack(row["weight"])
            if row["action"]=="SPLIT":
                budget.visit(budget.where)
                require(len(path)<CFG["depth"]["solver"],"source depth")
                mid = (l+h)/2
                stack.extend([(path+"1",mid,h),(path+"0",l,mid)])
                continue
            require(row["action"]=="LEAF" and row["claim"]==claim,"incorrect count or mask")
            require(source_low>0,"unsigned producer leaf")
            todo = [("",l,h)]
            while todo:
                sub,left,right = todo.pop()
                budget.visit(f"source {path} reader {sub}")
                deepest = max(deepest,len(sub))
                low,high = model.bounds(left,right)
                require(low<=high,"independent interval")
                if not sub:
                    require(source_low<=high and low<=source_high,"disjoint weights")
                meta = {"kind":"reader_box","source":path,"sub":sub,"v":pack((left,right)),
                        "independent_weight":pack((low,high))}
                if low>0:
                    emit({**meta,"action":"PROVED"})
                elif len(sub)>=depth:
                    emit({**meta,"action":"UNRESOLVED"})
                    raise Stop("UNRESOLVED")
                else:
                    emit({**meta,"action":"SPLIT"})
                    splits += 1
                    mid = (left+right)/2
                    todo.extend([(sub+"1",mid,right),(sub+"0",left,mid)])
            leaves += 1
            emit({"kind":"leaf_verified","source":path,"claim":claim})
        for coord in points:
            budget.visit("point "+",".join(coord))
            original = next(stream,None)
            consumed += 1
            require(original and original["kind"]=="point" and original["coordinates"]==list(coord),
                    "missing or displaced point")
            raw = model.point(*coord)
            emit({"kind":"reader_point","coordinates":list(coord),**raw})
            side,number = classification(raw)
            require(side in claim and number==claim[side] and classification(original)==(side,number),
                    "point classification or root count")
            seen += 1
        require(next(stream,None) is None and consumed==source["calls"]<=source["limit"]<=CFG["calls"]["solver"],
                "source length or budget mismatch")
        require((leaves,seen)==(source["leaves"],source["points"]),"source totals")
        status,reason = "VERIFIED",None
    except Stop as exc:
        status,reason = str(exc),str(exc)
    except (KeyError, TypeError, ValueError, ArithmeticError) as exc:
        status,reason = "UNCONFIRMED",str(exc)
    return {"status":status,"reason":reason,"where":budget.where,"calls":budget.used,"limit":cap,
            "leaves":leaves,"points":seen,"splits":splits,"extra_depth":deepest}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source",type=Path)
    ap.add_argument("out",type=Path)
    args = ap.parse_args()
    require(not args.out.resolve().is_relative_to(args.source.resolve()),"separate reader output")
    manifest("SHA256SUMS.txt")
    def run(emit):
        old = load(args.source/"result.json")
        ledger = args.source/"ledger.jsonl"
        require(load(args.source/"identity.json")["manifest"]==digest(ROOT/"SHA256SUMS.txt"),"source identity")
        require(digest(ledger)==old["ledger_sha256"],"source ledger digest")
        with ledger.open() as f:
            return audit(vertical,samples(),old,map(json.loads,f),CFG["calls"]["reader"],CFG["depth"]["reader"],emit)
    result = publish(args.out,{"source":str(args.source),"manifest":digest(ROOT/"SHA256SUMS.txt")},run)
    return 0 if result["status"]=="VERIFIED" else 2

if __name__=="__main__":
    raise SystemExit(main())
