import os,sys,json,time,hashlib,shutil,subprocess,signal,traceback
from pathlib import Path
from datetime import datetime,timezone
R=Path(__file__).resolve().parent
A="7325fe71056a6a8e8d6c72c08be2bea0b86d8d65"
B="2e9dbbb202ad6336c91e81cf7824461b56815e39"
OLD="6ff2059ea4dcdf964e44ecf9346d3f5cf52e1ad8"
BR="dig/roche-limit-primary-result-20261209"
URL="https://github.com/cotaxxxx/GeoEnclosure.git"
PY="/home/daybreak/v60env/bin/python3"
ENV=dict(os.environ,PATH=str(Path(PY).parent)+":"+os.environ["PATH"],GIT_TERMINAL_PROMPT="0")
PREFIX=["env","--default-signal=INT",PY]
REPO=R/"fixed_checkout"; P=REPO/"examples/roche-limit"; O=R/"output"; LOG=R/"logs"; REG=R/"registration_checkout"
DEST=Path("examples/roche-limit/results/relaunch_20261209_7325fe7")
S={"approval":A,"approval_name":"ROCHE_PRIMARY_RELAUNCH_APPROVAL","bundle_commit":B,"previous_approval":"2e60038df84721a9bb3233a43f6af4e0e0061065","previous_registered_commit":OLD,"result_branch":BR,"registration_path":str(DEST),"grade":"DIAGNOSTIC_ONLY","scientific_judgment":"PENDING_CHAT_AND_JUDGE","automatic_retry":False,"main_launched":False,"check_bundle_launched":False,"status":"RUNNING","pid":os.getpid(),"process_start_ticks":int(Path("/proc/self/stat").read_text().rsplit(")",1)[1].split()[19]),"steps":[],"problems":[],"previous_launch":{"controller":"nohup /home/daybreak/v60env/bin/python3 -B operator_once.py > controller.log 2>&1 < /dev/null &","subprocess":"subprocess.Popen(..., start_new_session=True)","inherited_SIGINT":"not measured at first launch; asynchronous shell launch could cause SIG_IGN","service":False},"current_launch":"nohup env --default-signal=INT /home/daybreak/v60env/bin/python3 -B operator_once.py > controller.log 2>&1 < /dev/null &","preflight":{"previous_smoke_orphan":"none found in process listing before relaunch","other_heavy_research":"none found in process listing before relaunch","env_default_signal":"tested with existing Python 3.11.16"}}
def now():return datetime.now(timezone.utc).isoformat()
def dump(p,v):
    t=p.with_suffix(p.suffix+".tmp");t.write_text(json.dumps(v,indent=2,ensure_ascii=False)+"\n");os.replace(t,p)
def save():
    S["updated_utc"]=now();dump(R/"STATUS.json",S)
def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b)
    return h.hexdigest()
def step(stage,argv,cwd,limit=None):
    log=LOG/(stage+".log")
    r={"stage":stage,"argv":list(map(str,argv)),"cwd":str(cwd),"started_utc":now(),"log":str(log)}
    S["steps"].append(r);S["stage"]=stage;save();t=time.monotonic()
    try:
        with log.open("xb") as f:
            p=subprocess.Popen(r["argv"],cwd=cwd,stdout=f,stderr=subprocess.STDOUT,env=ENV,start_new_session=True)
            r["pid"]=p.pid;save()
            try:rc=p.wait(timeout=limit)
            except subprocess.TimeoutExpired:
                r["signal"]="SIGINT once at approved 3h limit";save()
                try:os.killpg(p.pid,signal.SIGINT)
                except ProcessLookupError:pass
                rc=p.wait()
        r["returncode"]=rc
    except Exception as e:r["error"]=repr(e);rc=-1;r["returncode"]=rc
    r["wall_seconds"]=time.monotonic()-t;r["finished_utc"]=now();save()
    return rc,log
def must(stage,argv,cwd,**kw):
    rc,log=step(stage,argv,cwd,**kw)
    if rc!=0:raise RuntimeError(stage+" rc="+str(rc))
    return log
def git(stage,cwd,*args):return must(stage,["git",*args],cwd)
def execute():
    REPO.mkdir()
    git("GIT_INIT",REPO,"init","-q")
    git("GIT_REMOTE",REPO,"remote","add","origin",URL)
    git("GIT_FETCH",REPO,"fetch","--depth=1","origin",B)
    git("GIT_CHECKOUT",REPO,"checkout","--detach","FETCH_HEAD")
    if git("GIT_IDENTITY",REPO,"rev-parse","HEAD").read_text().strip()!=B:raise RuntimeError("fixed commit mismatch")
    h=digest(P/"SHA256SUMS.txt");S["bundle_sha256"]=h
    if h!="fe51a295116bfacd92a77c69024e7a5825e206195c5cb04382b2f74f0793fd35":raise RuntimeError("manifest digest mismatch")
    S["source_verified"]=True;save()
    must("BUILD",["bash","build.sh"],P)
    b=json.loads((P/"build/BUILD.json").read_text());S["rk_env"]=b.get("rk_env")
    if b.get("rk_env")!=15:raise RuntimeError("rk_env != 15")
    log=must("SMOKE",PREFIX+["-B","smoke_checks.py"],P)
    txt=log.read_text()
    if txt.strip().splitlines()[-1].strip()!="38/38 checks hold" or "this machine reproduces the ledger contents and K box records of SMOKE_RECORD.json (three versions)" not in txt:raise RuntimeError("smoke final line / reproduction missing")
    S["smoke"]="38/38";S["main_launched"]=True;save()
    rc,_=step("PRIMARY_RUN",PREFIX+["-B","run_case.py","--inputs","PLAN_INPUTS.json","--bundle-commit",B,"--judge-execution",A,O],P,limit=10800)
    if rc!=0:S["problems"].append("PRIMARY_RUN rc="+str(rc))
    if not (O/"RESULT_SHA256SUMS.txt").is_file():raise RuntimeError("missing RESULT_SHA256SUMS.txt; verification not run")
    must("RESULT_HASH",["sha256sum","-c","RESULT_SHA256SUMS.txt"],O)
    rc,_=step("VERIFY_CERTIFICATE",PREFIX+["-I","-B","verify_certificate.py","--jobs","8",O],P)
    if rc!=0:S["problems"].append("VERIFY_CERTIFICATE rc="+str(rc))
def register():
    REG.mkdir()
    git("REG_INIT",REG,"init","-q")
    git("REG_REMOTE",REG,"remote","add","origin",URL)
    git("REG_FETCH",REG,"fetch","--depth=1","origin","refs/heads/"+BR)
    git("REG_CHECKOUT",REG,"checkout","--detach","FETCH_HEAD")
    if git("REG_PARENT",REG,"rev-parse","HEAD").read_text().strip()!=OLD:raise RuntimeError("registration branch advanced; refusing overwrite")
    p=REG/DEST;p.mkdir(parents=True,exist_ok=False)
    if O.exists():shutil.copytree(O,p/"output")
    shutil.copytree(LOG,p/"logs")
    shutil.copy2(Path(__file__),p/"operator_once.py")
    dump(p/"OPERATOR_RESULT.json",S)
    files=[]
    for f in sorted(p.rglob("*")):
        if f.is_file():files.append({"path":str(f.relative_to(p)),"bytes":f.stat().st_size,"sha256":digest(f)})
    dump(p/"REGISTRATION_FILES.json",files)
    git("REG_ADD",REG,"add","-f","--",str(DEST))
    log=git("REG_DIFF",REG,"diff","--cached","--name-status")
    lines=log.read_text().splitlines()
    if not lines or any(not line.startswith("A\t"+str(DEST)+"/") for line in lines):raise RuntimeError("registration diff not additive")
    git("REG_COMMIT",REG,"-c","user.name=Dig","-c","user.email=154295364+cotaxxxx@users.noreply.github.com","commit","-m","dig: preserve Roche primary relaunch originals; DIAGNOSTIC_ONLY","-m","Approval "+A+"; fixed bundle "+B+"; previous result "+OLD+" preserved.")
    S["candidate_commit"]=git("REG_ID",REG,"rev-parse","HEAD").read_text().strip();save()
    git("REG_PUSH",REG,"push","origin","HEAD:refs/heads/"+BR)
    log=git("REMOTE_VERIFY",REG,"ls-remote","--exit-code","--heads","origin","refs/heads/"+BR)
    if log.read_text().split()[0]!=S["candidate_commit"]:raise RuntimeError("remote commit mismatch")
    S["registered_commit"]=S["candidate_commit"];S["registration_status"]="REMOTE_VERIFIED"
def main():
    with (R/"STARTED.lock").open("x") as f:f.write(A+"\n")
    LOG.mkdir();S["started_utc"]=now();S["controller_sha256"]=digest(Path(__file__));S["python"]=sys.version;save()
    try:
        log=must("SIGNAL_ENV",PREFIX+["-B","-c","import signal; assert signal.getsignal(signal.SIGINT) is signal.default_int_handler; print('SIGINT default_int_handler')"],R)
        S["signal_preflight"]="PASS"
        execute()
    except Exception as e:
        S["problems"].append(repr(e));S["traceback"]=traceback.format_exc()
    S["operator_status"]="PARTIAL" if S["problems"] else "COMPLETED_PENDING_CHAT";S["execution_finished_utc"]=now();save()
    try:register()
    except Exception as e:S["registration_status"]="FAILED";S["registration_error"]=repr(e)
    S["status"]="COMPLETED" if S.get("registration_status")=="REMOTE_VERIFIED" else "PARTIAL"
    S["status_meaning"]="registration only; not mathematical acceptance";S["finished_utc"]=now();save()
if __name__=="__main__":
    try:main()
    except Exception as e:
        S["status"]="PARTIAL";S["fatal"]=repr(e);S["traceback"]=traceback.format_exc();save();raise
