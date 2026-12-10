"""One fixed, local measurement. Verify mode never evaluates a force or witness."""
import argparse
import platform
import re
import subprocess
import sys
import time
import json
import mpmath
import numpy
from interval import CFG,ROOT,S,exact,tick
from geometry import CHART,affine,candidates
from certify import witness
from forces import values
from io_record import digest,manifest,read,save

LABELS=[s["id"] for s in CFG["classes"]]
CASES=LABELS+[s["chart"] for s in CFG["probes"]]


def observe(case,reader):
    if case in LABELS:
        center=dict(candidates(False))[case]
        trials=[]
        for b in CFG["radius_bits"]:
            v=witness(case,center,b,False,reader)
            trials.append({"bits":b,"value":v})
            if v:
                break
        return {"trials":trials}
    spec=next(s for s in CFG["probes"] if s["chart"]==case)
    ch=CHART[case]
    X=tuple(exact(tick(t)) for t in spec["turns"])
    F,_=values(ch,X,False,reader)
    positions=[affine(f,X)[0] for f in ch.pos]
    full,_=values(CHART["A"],tuple(exact(x-positions[0]) for x in positions[1:]),False,reader)
    return {"chart_force":F,"full_force":full}


def assess(rows,wall):
    checks=[]
    for reader in (False,True):
        gaps=[]
        for case in CASES:
            try:
                row=rows[str(int(reader))+"/"+case]
                if row.get("error"):
                    raise ValueError(row["error"])
                if row["cpu_ns"]>CFG["entry_cpu_s"]*10**9:
                    raise ValueError("CPU upper")
                if case in LABELS:
                    data=row["trials"][-1]["value"]
                    if not data or data["id"]!=case or not (len(data["K"])==len(data["X"])==CHART["A"].n and 0<=data["q"]<S and
                         all(a<c<=d<b for (a,b),(c,d) in zip(data["X"],data["K"]))):
                        raise ValueError("root witness")
                    gaps.append(data["max_gap"])
                else:
                    a,b=row["chart_force"],row["full_force"]
                    if len(a)!=CFG["n_satellites"] or len(b)!=CFG["n_satellites"] or not all(max(l,m)<=min(h,n) for (l,h),(m,n) in zip(a,b)):
                        raise ValueError("inconsistent force")
                    if not all(any(l>0 or h<0 for l,h in f) for f in (a,b)):
                        raise ValueError("undecided sign")
                checks.append([int(reader),case,"PASS"])
            except (TypeError,ValueError,KeyError,IndexError) as exc:
                checks.append([int(reader),case,"STOP "+str(exc)])
        gaps.sort()
        checks.append([int(reader),"separation","PASS" if len(gaps)==len(LABELS) and
                       all(x[1]<y[0] for x,y in zip(gaps,gaps[1:])) else "STOP"])
    ok=all(r[-1]=="PASS" for r in checks) and wall<=CFG["entry_wall_s"]*10**9
    return {"status":"PASS" if ok else "STOP","checks":checks,"wall_ns":wall,"grade":CFG["grade"]}


def measure(commit):
    if not re.fullmatch("[0-9a-f]{40}",commit or ""):
        raise ValueError("code commit required")
    manifest("FROZEN.sha256")
    out=ROOT/"entry_results"
    out.mkdir(exist_ok=False)
    save(out/"identity.json",{"code_commit":commit,"frozen_sha256":digest(ROOT/"FROZEN.sha256"),
         "python":platform.python_version(),"mpmath":mpmath.__version__,"numpy":numpy.__version__})
    start=time.monotonic_ns()
    rows={}
    for r in (0,1):
        for case in CASES:
            key=str(r)+"/"+case
            remaining=CFG["entry_wall_s"]-(time.monotonic_ns()-start)*1e-9
            row={"error":"wall upper; not started"}
            if remaining>0:
                try:
                    p=subprocess.run(["env","--default-signal=INT",sys.executable,"-B",str(ROOT/"entry.py"),
                                      "worker",str(r),case],capture_output=True,text=True,timeout=remaining)
                    row=json.loads(p.stdout) if p.returncode==0 else {"error":p.stderr,"exit":p.returncode}
                except subprocess.TimeoutExpired:
                    row={"error":"wall upper"}
            rows[key]=row
            save(out/(str(r)+"_"+case+".json"),row)
    wall=time.monotonic_ns()-start
    save(out/"elapsed.json",{"wall_ns":wall})
    result=assess(rows,wall)
    save(out/"summary.json",result)
    return result


def verify():
    manifest("FROZEN.sha256")
    out=ROOT/"entry_results"
    if read(out/"identity.json")["frozen_sha256"]!=digest(ROOT/"FROZEN.sha256"):
        raise ValueError("identity mismatch")
    rows={str(r)+"/"+c:read(out/(str(r)+"_"+c+".json")) for r in (0,1) for c in CASES}
    result=assess(rows,read(out/"elapsed.json")["wall_ns"])
    if result!=read(out/"summary.json"):
        raise ValueError("summary mismatch")
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["measure","worker","verify"])
    p.add_argument("args",nargs="*")
    a=p.parse_args()
    if a.action=="worker":
        r,case=a.args
        t=time.process_time_ns()
        try:
            o=observe(case,bool(int(r)))
        except Exception as exc:
            o={"error":repr(exc)}
        o["cpu_ns"]=time.process_time_ns()-t
        print(json.dumps(o))
    else:
        o=measure(a.args[0]) if a.action=="measure" else verify()
        print(json.dumps(o))
        raise SystemExit(0 if o["status"]=="PASS" else 2)
