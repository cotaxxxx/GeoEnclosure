"""Measure the preregistered suite once, or only verify the saved raw records."""
import argparse
import json
import platform
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from fractions import Fraction as Q
from protocol import CFG, HOME, check_manifest, compare_points, digest, load, require, save

LIMIT = CFG["entry_limits"]
ROLES = ("solver","reader")


def assess(rows):
    require(len(rows)==len(CFG["entry"]),"entry row count")
    times = {role:[] for role in ROLES}
    decisions = []
    for row,token in zip(rows,CFG["entry"]):
        try:
            require(row["mass"]==token and row["status"]=="COMPLETE","incomplete or misplaced row")
            for role in ROLES:
                times[role].append(row[role]["cpu_ns"])
            compare_points(Q(token),row["solver"]["data"],row["reader"]["data"])
            require(all(row[role]["cpu_ns"] <= LIMIT["cpu_each"]*10**9 for role in ROLES), "per-role CPU upper limit")
            require(row["wall_ns"]<=LIMIT["wall_pair"]*10**9,"wall upper limit")
            decisions.append({"pass":True,"reason":None})
        except (ValueError, ArithmeticError, KeyError, TypeError) as exc:
            decisions.append({"pass":False,"reason":str(exc)})
    maxima = {role:max(value,default=None) for role,value in times.items()}
    complete = all(len(value)==len(rows) for value in times.values())
    forecast = (LIMIT["forecast_base"]*10**9 + sum(CFG["calls"][r]*maxima[r] for r in ROLES)
                if complete else None)
    passed = all(row["pass"] for row in decisions) and forecast is not None and forecast<=LIMIT["forecast_limit"]*10**9
    return {"status":"PASS" if passed else "STOP","rows":decisions,"max_cpu_ns":maxima,
            "forecast_ns":forecast,"grade":CFG["grade"]}


def worker(token):
    import barycentric, distance
    result = {}
    for role,model in zip(ROLES,(barycentric,distance)):
        m = Q(token)
        start = time.process_time_ns()
        raw = model.point(m)
        result[role] = {"cpu_ns":time.process_time_ns()-start,"data":raw}
    print(json.dumps(result,allow_nan=False))


def measure(freeze):
    require(re.fullmatch("[0-9a-f]{40}",freeze or ""),"code freeze SHA required")
    check_manifest("FROZEN.sha256")
    out = HOME/"entry_results"
    out.mkdir(exist_ok=False)
    save(out/"identity.json",{"freeze":freeze,"frozen_manifest":digest(HOME/"FROZEN.sha256"),
         "utc":datetime.now(timezone.utc).isoformat(),"platform":platform.platform(),"python":sys.version,
         "clock":str(time.get_clock_info("process_time")),"grade":CFG["grade"]})
    rows = []
    for i,token in enumerate(CFG["entry"]):
        row = {"mass":token}
        start = time.monotonic_ns()
        try:
            proc = subprocess.run(["env","--default-signal=INT",sys.executable,"-B",str(HOME/"entry.py"),
                                   "worker",str(i)],capture_output=True,text=True,timeout=LIMIT["wall_pair"])
            end = time.monotonic_ns()
            row.update(wall_ns=end-start,status="COMPLETE" if proc.returncode==0 else "FAILED")
            if proc.returncode==0:
                row.update(json.loads(proc.stdout))
            else:
                row.update(error=proc.stderr,exit=proc.returncode)
        except subprocess.TimeoutExpired:
            row.update(wall_ns=time.monotonic_ns()-start,status="TIMEOUT")
        save(out/f"point_{i}.json",row)
        rows.append(row)
    summary = assess(rows)
    save(out/"summary.json",summary)
    return summary


def verify():
    check_manifest("FROZEN.sha256")
    out = HOME/"entry_results"
    require(load(out/"identity.json")["frozen_manifest"]==digest(HOME/"FROZEN.sha256"),"entry identity")
    summary = assess([load(out/f"point_{i}.json") for i in range(len(CFG["entry"]))])
    require(summary==load(out/"summary.json"),"saved entry summary")
    return summary


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("worker","measure","verify"))
    parser.add_argument("arg", nargs="?")
    args = parser.parse_args()
    if args.action=="worker":
        worker(CFG["entry"][int(args.arg)])
    else:
        result = measure(args.arg) if args.action=="measure" else verify()
        print(json.dumps(result,sort_keys=True))
        raise SystemExit(0 if result["status"]=="PASS" else 2)
