"""Single authorized point measurement, plus a read-only verifier of the stored receipts."""
import argparse
import json
import platform
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from protocol import CFG, ROOT, classification, digest, load, manifest, require, save

LIMIT = CFG["entry_limits"]
ROLES = ("solver","reader")


def assess(rows):
    require(len(rows)==len(CFG["entry"]),"number of entry rows")
    decisions = []
    times = {role:[] for role in ROLES}
    for row,plan in zip(rows,CFG["entry"]):
        try:
            require(row["coordinates"]==plan[:3] and row["status"]=="COMPLETE","incomplete or displaced point")
            for role in ROLES:
                times[role].append(row[role]["cpu_ns"])
            for role in ROLES:
                require(classification(row[role]["raw"])==tuple(plan[3:]),role+" classification/count")
                require(row[role]["cpu_ns"]<=LIMIT["each_cpu_s"]*10**9,role+" CPU upper limit")
            require(row["wall_ns"]<=LIMIT["wall_s"]*10**9,"wall upper limit")
            decisions.append({"pass":True,"reason":None})
        except (ValueError, KeyError, TypeError) as exc:
            decisions.append({"pass":False,"reason":str(exc)})
    maxima = {role:max(ts,default=None) for role,ts in times.items()}
    complete = all(len(ts)==len(rows) for ts in times.values())
    forecast = (LIMIT["forecast_base_s"]*10**9 + sum(CFG["calls"][r]*maxima[r] for r in ROLES)
                if complete else None)
    ok = all(row["pass"] for row in decisions) and forecast is not None and forecast<=LIMIT["forecast_s"]*10**9
    return {"status":"PASS" if ok else "STOP","decisions":decisions,"cpu_max_ns":maxima,
            "forecast_ns":forecast,"grade":CFG["grade"]}


def worker(i):
    import polar
    import vertical
    coord = CFG["entry"][i][:3]
    payload = {}
    for role,model in zip(ROLES,(polar,vertical)):
        start = time.process_time_ns()
        raw = model.point(*coord)
        payload[role] = {"raw":raw,"cpu_ns":time.process_time_ns()-start}
    print(json.dumps(payload,allow_nan=False))


def measure(freeze):
    require(re.fullmatch("[a-f0-9]{40}",freeze or ""),"implementation commit")
    manifest("FROZEN.sha256")
    out = ROOT/"entry_results"
    out.mkdir(exist_ok=False)
    import sympy
    save(out/"identity.json",{"code_commit":freeze,"frozen_sha256":digest(ROOT/"FROZEN.sha256"),
         "python":sys.version,"sympy":sympy.__version__,"platform":platform.platform(),
         "clock":str(time.get_clock_info("process_time")),"utc":datetime.now(timezone.utc).isoformat()})
    rows = []
    for i,plan in enumerate(CFG["entry"]):
        row = {"coordinates":plan[:3]}
        start = time.monotonic_ns()
        try:
            done = subprocess.run(["env","--default-signal=INT",sys.executable,"-B",str(ROOT/"entry.py"),
                                   "worker",str(i)],timeout=LIMIT["wall_s"],text=True,capture_output=True)
            row.update(wall_ns=time.monotonic_ns()-start,status="COMPLETE" if done.returncode==0 else "FAILED")
            if done.returncode==0:
                row.update(json.loads(done.stdout))
            else:
                row.update(exit=done.returncode,error=done.stderr)
        except subprocess.TimeoutExpired:
            row.update(wall_ns=time.monotonic_ns()-start,status="TIMEOUT")
        save(out/f"point_{i}.json",row)
        rows.append(row)
    result = assess(rows)
    save(out/"summary.json",result)
    return result


def verify():
    manifest("FROZEN.sha256")
    out = ROOT/"entry_results"
    require(load(out/"identity.json")["frozen_sha256"]==digest(ROOT/"FROZEN.sha256"),"saved source identity")
    result = assess([load(out/f"point_{i}.json") for i in range(len(CFG["entry"]))])
    require(result==load(out/"summary.json"),"saved verdict")
    return result


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("action",choices=("worker","measure","verify"))
    ap.add_argument("arg",nargs="?")
    args = ap.parse_args()
    if args.action=="worker":
        worker(int(args.arg))
    else:
        result = measure(args.arg) if args.action=="measure" else verify()
        print(json.dumps(result,sort_keys=True))
        raise SystemExit(0 if result["status"]=="PASS" else 2)
