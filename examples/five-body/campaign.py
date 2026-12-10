"""Task ledger and runner; model construction and root isolation live in separate modules."""
import json
from fractions import Fraction as Q
from exact import CFG,Budget,Meter,Unresolved,require
from atlas import ENDS,compare,point_summary,predicted,producer_atlas,reader_atlas


def one(model,task,meter,emit,reverse=False,ends=ENDS):
    mu=None if task=="global" else Q(task)
    level=None if mu is None else 1/mu-1
    groups=[]
    for piece in range(4):
        meter.visit(f"{task} J{piece} equation")
        equation=model.equation(piece,level)
        group=model.solve_chart(equation,piece,level,meter,emit,model.height)
        groups.append(group)
    if mu is None:
        return (reader_atlas if reverse else producer_atlas)(groups,ends)
    return point_summary(groups,mu)


def source_task(rows,task,expected,ends):
    subset=rows.get(task,[])
    require([e["piece"] for e in subset if e["kind"]=="equation"]==list(range(4)),"missing source equations")
    groups=[[] for _ in range(4)]
    for e in subset:
        if e["kind"]=="candidate":
            if e["tag"]=="physical":
                r=e["root"]
                require(r["piece"]==e["piece"] and e["native"]==r["v"],"wrong source leaf coordinate")
                groups[e["piece"]].append(r)
            else:
                require(e["root"] is None and e["tag"] in ("conjugate","other_chart"),"invalid source rejection")
    reconstruction=producer_atlas(groups,ends) if task=="global" else point_summary(groups,Q(task))
    require(reconstruction==expected,"source summary disagrees with its leaves")
    result=[e for e in subset if e["kind"]=="task_result"]
    require(len(result)==1 and groups==expected["roots"] and result[0]["value"]==expected,"source leaf or result missing")


def run(model,tasks,cap,emit,reverse=False,source=None,source_rows=None,ends=ENDS):
    meter=Meter(cap)
    done={}
    failures={}
    for task in tasks:
        def log(row):
            emit({"task":task,**row})
        try:
            val=one(model,task,meter,log,reverse,ends)
            if reverse:
                require(task in source["tasks"],"source incomplete for this task")
                orig=source["tasks"][task]
                source_task(source_rows,task,orig,ends)
                compare(orig,val,task=="global")
            done[task]=val
            log({"kind":"task_result","value":val})
        except (ValueError,KeyError,ArithmeticError,TypeError,Budget,Unresolved) as exc:
            failures[task]={"type":type(exc).__name__,"reason":str(exc),"position":meter.where}
            log({"kind":"task_failure",**failures[task]})
    if "global" in done:
        for task,val in done.items():
            if task=="global":
                continue
            try:
                require(predicted(done["global"],Q(task))==val["total"],"fixed count versus global leaf")
            except (ValueError,Unresolved) as exc:
                failures["crosscheck "+task]={"type":type(exc).__name__,"reason":str(exc)}
    status="VERIFIED" if reverse else "COVERED"
    if failures:
        types={x["type"] for x in failures.values()}
        status="BUDGET" if "Budget" in types else "UNRESOLVED" if "Unresolved" in types else "UNCONFIRMED"
    if reverse and source.get("status")!="COVERED" and not failures:
        status="UNCONFIRMED"
    return {"status":status,"tasks":done,"failures":failures,"calls":meter.used,"limit":cap}
