"""Single, precommitted entry measurement. Replay checks saved rows only."""
from pathlib import Path
from fractions import Fraction as F
import argparse,hashlib,json,platform,resource,subprocess,sys,time,re
from arithmetic import V
DIR=Path(__file__).resolve().parent
CFG=json.loads((DIR/"PLAN_INPUTS.json").read_text())
def dump(path,value):
    with path.open("x") as f:json.dump(value,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n")
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def freeze():
    subprocess.run(["sha256sum","--quiet","-c","ENTRY_SHA256SUMS.txt"],cwd=DIR,check=True)
def worker(n):
    import fields,reader_fields
    x,h,_=CFG["entry"][n];res={}
    for name,mod in (("solver",fields),("reader",reader_fields)):
        start=time.process_time();row,stats=mod.evaluate(V(x),V(h));out={k:v.pack() for k,v in row.items()}
        res[name]={"fields":out,**stats,"cpu":time.process_time()-start}
    print(json.dumps(res,allow_nan=False))
def summary(rows):
    ok=[];times={"solver":[],"reader":[]};cols=CFG["entry_fields"]
    for n,row in enumerate(rows):
        valid=row["point"]==CFG["entry"][n][:2] and row["status"]=="COMPLETE"
        if valid:
            for m in times:
                e=row[m];times[m].append(e["cpu"])
                if e["cpu"]<=0 or e["panels"]<=0 or e["nodes"]!=32*e["panels"]:valid=False
                for k in cols:
                    l,u=map(F,e["fields"][k])
                    valid &= 0<=u-l<=F(CFG["entry_relative_width"])*max(1,abs((u+l)/2))
                    if k=="h-R":valid &= (l>0 if CFG["entry"][n][2]>0 else u<0)
            for k in cols:
                a,b=[list(map(F,row[m]["fields"][k])) for m in times]
                valid &= max(a[0],b[0])<=min(a[1],b[1])
            valid &= sum(row[m]["cpu"] for m in times)<=CFG["per_point_cpu"]
        ok.append(bool(valid))
    cost=CFG["resource_estimate"]
    t=(cost["fixed_seconds"]+cost["factor"]*sum(cost[m+"_calls"]*max(times[m]) for m in times)) if all(len(t)==4 for t in times.values()) else None
    return {"passes":ok,"estimated_seconds":t,"solver_max_cpu":max(times["solver"],default=None),
            "reader_max_cpu":max(times["reader"],default=None),"gate":"PASS" if len(ok)==4 and all(ok) and t is not None and t<=cost["cpu_budget"] else "STOP",
            "grade":CFG["grade"]}
def readgate(out):
    freeze()
    meta=json.loads((out/"identity.json").read_text())
    if meta["entry_manifest"]!=digest(DIR/"ENTRY_SHA256SUMS.txt"):raise ValueError("source mismatch")
    rows=[json.loads((out/f"point_{i}.json").read_text()) for i in range(len(CFG["entry"]))]
    s=summary(rows)
    if s!=json.loads((out/"summary.json").read_text()):raise ValueError("summary mismatch")
    return s
def main():
    ap=argparse.ArgumentParser();ap.add_argument("action",choices=("measure","verify","worker"));ap.add_argument("arg");ap.add_argument("--freeze")
    a=ap.parse_args()
    if a.action=="worker":
        worker(int(a.arg));return
    out=Path(a.arg)
    if a.action=="verify":print(json.dumps(readgate(out)));return
    if not re.fullmatch("[0-9a-f]{40}",a.freeze or ""):ap.error("entry source commit required")
    freeze();out.mkdir(exist_ok=False)
    import numpy
    dump(out/"identity.json",{"code":a.freeze,"entry_manifest":digest(DIR/"ENTRY_SHA256SUMS.txt"),
         "python":sys.version,"numpy":numpy.__version__,"platform":platform.platform(),"machine":platform.machine(),
         "cpu":next((l.split(":",1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name")),"unknown")})
    rows=[]
    for i,(x,h,_) in enumerate(CFG["entry"]):
        t=time.monotonic()
        def limit():resource.setrlimit(resource.RLIMIT_CPU,(CFG["per_point_cpu"],CFG["per_point_cpu"]))
        try:
            p=subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"worker",str(i)],capture_output=True,
                text=True,preexec_fn=limit,timeout=CFG["per_point_wall"])
            raw=json.loads(p.stdout) if p.returncode==0 else {"reason":p.stderr[-1200:],"code":p.returncode}
            state="COMPLETE" if p.returncode==0 else "FAILED"
        except subprocess.TimeoutExpired:raw={};state="TIMEOUT"
        row={"point":[x,h],"wall":time.monotonic()-t,"status":state,**raw};dump(out/f"point_{i}.json",row);rows.append(row)
    report=summary(rows);dump(out/"summary.json",report);print(json.dumps(report))
if __name__=="__main__":main()
