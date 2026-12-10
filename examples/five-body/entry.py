"""Once-only actual point gate. Verification reads stored root records without solving."""
import argparse
import json
import platform
import re
import subprocess
import sys
import time
from datetime import datetime,timezone
from fractions import Fraction as Q
from exact import CFG,ROOT,Meter,digest,manifest,read,require,save
from atlas import compare,point_summary
from campaign import one

ROLES=("solver","reader")
LIMIT=CFG["entry_limits"]


def assess(rows):
    require(len(rows)==len(CFG["entry"]),"entry row length")
    times={role:[] for role in ROLES}
    decisions=[]
    for row,mu in zip(rows,CFG["entry"]):
        try:
            require(row["mu"]==mu and row["status"]=="COMPLETE","failed or misplaced entry")
            for role in ROLES:
                times[role].append(row[role]["cpu_ns"])
            a,b=[row[role]["answer"] for role in ROLES]
            for answer in (a,b):
                require(point_summary(answer["roots"],Q(mu))==answer,"point summary disagrees with roots")
            compare(a,b,False)
            require(all(row[role]["cpu_ns"]<=LIMIT["each_cpu"]*10**9 for role in ROLES),"CPU upper limit")
            require(row["wall_ns"]<=LIMIT["pair_wall"]*10**9,"wall upper limit")
            decisions.append({"pass":True,"reason":None})
        except (TypeError,KeyError,ValueError,ArithmeticError) as exc:
            decisions.append({"pass":False,"reason":str(exc)})
    maximum={role:max(v,default=None) for role,v in times.items()}
    complete=all(len(v)==len(rows) for v in times.values())
    forecast=LIMIT["forecast_base"]*10**9+LIMIT["forecast_factor"]*sum(maximum.values()) if complete else None
    ok=all(d["pass"] for d in decisions) and forecast is not None and forecast<=LIMIT["forecast_limit"]*10**9
    return {"status":"PASS" if ok else "STOP","decisions":decisions,"cpu_max_ns":maximum,
            "forecast_ns":forecast,"grade":CFG["grade"]}


def worker(mu):
    import forward,reverse
    result={}
    for role,model in zip(ROLES,(forward,reverse)):
        meter=Meter(CFG["caps"][role])
        trace=[]
        start=time.process_time_ns()
        try:
            answer=one(model,mu,meter,trace.append,role=="reader")
            result[role]={"cpu_ns":time.process_time_ns()-start,"answer":answer,"calls":meter.used,"trace":trace}
        except Exception as exc:
            result[role]={"cpu_ns":time.process_time_ns()-start,"error":str(exc),"exception":type(exc).__name__,
                          "calls":meter.used,"where":meter.where,"trace":trace}
    print(json.dumps(result,allow_nan=False))


def measure(commit):
    require(re.fullmatch("[a-f0-9]{40}",commit or ""),"code freeze commit")
    manifest("FROZEN.sha256")
    out=ROOT/"entry_results"
    out.mkdir(exist_ok=False)
    import sympy
    save(out/"identity.json",{"code_commit":commit,"frozen_sha256":digest(ROOT/"FROZEN.sha256"),
         "python":sys.version,"sympy":sympy.__version__,"platform":platform.platform(),
         "utc":datetime.now(timezone.utc).isoformat()})
    rows=[]
    for i,mu in enumerate(CFG["entry"]):
        row={"mu":mu}
        start=time.monotonic_ns()
        try:
            proc=subprocess.run(["env","--default-signal=INT",sys.executable,"-B",str(ROOT/"entry.py"),
                                 "worker",str(i)],capture_output=True,text=True,timeout=LIMIT["pair_wall"])
            row["wall_ns"]=time.monotonic_ns()-start
            row["status"]="FAILED"
            if proc.returncode==0:
                row.update(json.loads(proc.stdout))
                if all("answer" in row[r] for r in ROLES):
                    row["status"]="COMPLETE"
            else:
                row.update(stderr=proc.stderr,exit=proc.returncode)
        except subprocess.TimeoutExpired:
            row.update(wall_ns=time.monotonic_ns()-start,status="TIMEOUT")
        save(out/f"point_{i}.json",row)
        rows.append(row)
    summary=assess(rows)
    save(out/"summary.json",summary)
    return summary


def verify():
    out=ROOT/"entry_results"
    manifest("FROZEN.sha256")
    require(read(out/"identity.json")["frozen_sha256"]==digest(ROOT/"FROZEN.sha256"),"frozen input mismatch")
    summary=assess([read(out/f"point_{i}.json") for i in range(len(CFG["entry"]))])
    require(summary==read(out/"summary.json"),"saved summary mismatch")
    return summary


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("action",choices=["worker","measure","verify"])
    ap.add_argument("arg",nargs="?")
    args=ap.parse_args()
    if args.action=="worker":
        worker(CFG["entry"][int(args.arg)])
    else:
        result=measure(args.arg) if args.action=="measure" else verify()
        print(json.dumps(result))
        raise SystemExit(0 if result["status"]=="PASS" else 2)
