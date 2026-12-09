import os,sys,json,time,hashlib,shutil,subprocess,traceback
from pathlib import Path
from datetime import datetime,timezone
R=Path(__file__).resolve().parent
A="79361ac21d7613bbf7b3842c3adc3d179469e832"
B="151f1f02c23f8879e7fd6db21fc83e2ffd1894fe"
OLD="73d5b756fe31c9410c3104e3f466f809c16948ad"
H="7295e5d6841fe4dd0fa2020228f289bd62c4367f8c4573e856de60327a1db911"
BR="dig/roche-limit-check-result-20261209"
URL="https://github.com/cotaxxxx/GeoEnclosure.git"
PY="/home/daybreak/v60env/bin/python3"
ENV=dict(os.environ,PATH=str(Path(PY).parent)+":"+os.environ["PATH"],GIT_TERMINAL_PROMPT="0")
REPO=R/"fixed_checkout"; X=R/"extract"; O=R/"output"; LOG=R/"logs"; REG=R/"registration_checkout"
I=Path("/home/daybreak/ROCHE_EXECUTION_20261209_2e60038/check/output")
DEST=Path("examples/roche-limit/results/readers_20261209_79361ac")
INPUTS={"identity.json":"6755c61771e3f96fe97660899741e7022ab365e2aeed42271b0f02c0fb77a14b","ledger.jsonl":"8a8276543be40935a1f962755ff167be3adabea820e162b74ce4c4b5b24f92ce","result.json":"3a10c77a8ecba6b3d4678553b1c4c613f210dc235154545c0c351a40f074ac76"}
S={"approval":A,"approval_name":"ROCHE_CHECK_READER_RUN_APPROVAL","bundle_commit":B,"source_commit":OLD,"bundle_sha256_expected":H,"result_branch":BR,"registration_path":str(DEST),"grade":"DIAGNOSTIC_ONLY","scientific_judgment":"PENDING_CHAT_AND_JUDGE","automatic_retry":False,"solver_launched":False,"entry_measurement_launched":False,"readers_launched":False,"status":"RUNNING","pid":os.getpid(),"process_start_ticks":int(Path("/proc/self/stat").read_text().rsplit(")",1)[1].split()[19]),"steps":[],"problems":[],"input_directory":str(I),"python":sys.version,"preflight":"No competing heavy research computation found in process listing."}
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
def step(stage,argv,cwd):
    log=LOG/(stage+".log");r={"stage":stage,"argv":list(map(str,argv)),"cwd":str(cwd),"started_utc":now(),"log":str(log)}
    S["steps"].append(r);S["stage"]=stage;save();t=time.monotonic()
    try:
        with log.open("xb") as f:
            p=subprocess.Popen(r["argv"],cwd=cwd,stdout=f,stderr=subprocess.STDOUT,env=ENV,start_new_session=True)
            r["pid"]=p.pid;save();rc=p.wait()
        r["returncode"]=rc
    except Exception as e:r["error"]=repr(e);rc=-1;r["returncode"]=rc
    r["wall_seconds"]=time.monotonic()-t;r["finished_utc"]=now();save();return rc,log
def must(stage,argv,cwd):
    rc,log=step(stage,argv,cwd)
    if rc!=0:raise RuntimeError(stage+" rc="+str(rc))
    return log
def git(stage,cwd,*args):return must(stage,["git",*args],cwd)
def input_hashes():return {n:digest(I/n) for n in INPUTS}
def execute():
    S["input_sha256_before"]=input_hashes()
    if S["input_sha256_before"]!=INPUTS:raise RuntimeError("input hash mismatch")
    REPO.mkdir();git("GIT_INIT",REPO,"init","-q");git("GIT_REMOTE",REPO,"remote","add","origin",URL)
    git("GIT_FETCH",REPO,"fetch","--depth=1","origin",B);git("GIT_CHECKOUT",REPO,"checkout","--detach","FETCH_HEAD")
    if git("GIT_IDENTITY",REPO,"rev-parse","HEAD").read_text().strip()!=B:raise RuntimeError("fixed commit mismatch")
    p=REPO/"examples/roche-limit";X.mkdir()
    for n in ["roche-limit-check.tar.gz","roche-limit-check.tar.gz.sha256"]:shutil.copy2(p/n,X/n)
    S["bundle_sha256"]=digest(X/"roche-limit-check.tar.gz")
    if S["bundle_sha256"]!=H:raise RuntimeError("archive hash mismatch")
    must("ARCHIVE_HASH",["sha256sum","--check","roche-limit-check.tar.gz.sha256"],X)
    must("EXTRACT",["tar","-xzf","roche-limit-check.tar.gz"],X);w=X/"roche-limit-check"
    must("MANIFEST",["sha256sum","--quiet","--check","SHA256SUMS.txt"],w)
    l=must("SYNTHETIC",[PY,"-B","synthetic_campaign_reader1.py"],w)
    j=json.loads(l.read_text().strip().splitlines()[-1]);S["synthetic"]=j
    if j.get("synthetic")!="PASS":raise RuntimeError("synthetic gate not PASS")
    if O.exists():raise RuntimeError("reader output already exists")
    S["readers_launched"]=True;save()
    rc,_=step("RUN_READERS",[PY,"-B","run_readers.py",I,O],w);S["run_readers_exit_code"]=rc
    if rc!=0:S["problems"].append("RUN_READERS rc="+str(rc))
    S["input_sha256_after"]=input_hashes()
    if S["input_sha256_after"]!=INPUTS:raise RuntimeError("input hashes changed")
    S["missing_outputs"]=[n for n in ["reader0.json","reader1.json","comparison.json"] if not (O/n).is_file()]
    if S["missing_outputs"]:S["problems"].append("missing outputs")
def register():
    REG.mkdir();git("REG_INIT",REG,"init","-q");git("REG_REMOTE",REG,"remote","add","origin",URL)
    git("REG_FETCH",REG,"fetch","--depth=1","origin","refs/heads/"+BR);git("REG_CHECKOUT",REG,"checkout","--detach","FETCH_HEAD")
    if git("REG_PARENT",REG,"rev-parse","HEAD").read_text().strip()!=OLD:raise RuntimeError("registration branch advanced; stop")
    p=REG/DEST;p.mkdir(parents=True,exist_ok=False)
    if O.exists():shutil.copytree(O,p/"output")
    shutil.copytree(LOG,p/"logs");shutil.copy2(Path(__file__),p/"operator_once.py");dump(p/"OPERATOR_RESULT.json",S)
    dump(p/"REGISTRATION_FILES.json",[{"path":str(f.relative_to(p)),"bytes":f.stat().st_size,"sha256":digest(f)} for f in sorted(p.rglob("*")) if f.is_file()])
    git("REG_ADD",REG,"add","-f","--",str(DEST))
    lines=git("REG_DIFF",REG,"diff","--cached","--name-status").read_text().splitlines()
    if not lines or any(not l.startswith("A\t"+str(DEST)+"/") for l in lines):raise RuntimeError("registration diff not additive")
    git("REG_COMMIT",REG,"-c","user.name=Dig","-c","user.email=154295364+cotaxxxx@users.noreply.github.com","commit","-m","dig: preserve approved Roche reader0 and reader1 run; DIAGNOSTIC_ONLY","-m","Approval "+A+"; bundle "+B+"; source "+OLD+" preserved; no solver rerun.")
    S["candidate_commit"]=git("REG_ID",REG,"rev-parse","HEAD").read_text().strip();save()
    git("REG_PUSH",REG,"push","origin","HEAD:refs/heads/"+BR)
    if git("REMOTE_VERIFY",REG,"ls-remote","--exit-code","--heads","origin","refs/heads/"+BR).read_text().split()[0]!=S["candidate_commit"]:raise RuntimeError("remote commit mismatch")
    S["registered_commit"]=S["candidate_commit"];S["registration_status"]="REMOTE_VERIFIED"
def main():
    with (R/"STARTED.lock").open("x") as f:f.write(A+"\n")
    LOG.mkdir();S["started_utc"]=now();S["controller_sha256"]=digest(Path(__file__));S["numpy"]=__import__("numpy").__version__;save()
    try:execute()
    except Exception as e:S["problems"].append(repr(e));S["traceback"]=traceback.format_exc()
    S["missing_outputs"]=[n for n in ["reader0.json","reader1.json","comparison.json"] if not (O/n).is_file()]
    S["operator_status"]="PARTIAL" if S["problems"] else "COMPLETED_PENDING_CHAT";S["execution_finished_utc"]=now();save()
    try:register()
    except Exception as e:S["registration_status"]="FAILED";S["registration_error"]=repr(e)
    S["status"]="COMPLETED" if S.get("registration_status")=="REMOTE_VERIFIED" else "PARTIAL";S["status_meaning"]="registration only; scientific judgment pending";S["finished_utc"]=now();save()
if __name__=="__main__":main()
