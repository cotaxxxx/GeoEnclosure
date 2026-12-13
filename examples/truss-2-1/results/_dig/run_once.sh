#!/bin/bash
set -euo pipefail
export GIT_TERMINAL_PROMPT=0 LC_ALL=C
ROOT="$HOME/TRUSS_2_1_PRIMARY_EXECUTION_20261213_892d440"
BASE=95a664ceec0067f681579716567653e68bd7a839
APPROVAL=892d4406640adbbf3108ffb06ee97094ca88b955
BRANCH=dig/truss-2-1-primary-result-20261213
UNIT=geoenclosure-truss-2-1-892d440.scope
trap 'rc=$?; printf "%s exit=%s\n" "$(date -Is)" "$rc" > "$ROOT/operator.exit"; printf "operator_exit=%s\n" "$rc"' EXIT
test "$(cat "$ROOT/preflight.exitcode")" = 0
test "$(git -C "$ROOT/repo" rev-parse HEAD)" = "$BASE"
test -z "$(git -C "$ROOT/repo" status --porcelain)"
cd "$ROOT/fresh-truss-2-1"
test ! -e results
mkdir "$ROOT/execution.once"
{
  date -Is
  hostname
  uname -srmo
  lscpu
  free -h
  df -h "$ROOT"
  python3 --version
  g++ --version
  systemd-run --version | head -1
} > "$ROOT/machine.txt"
RUN=(systemd-run --user --scope --unit="$UNIT" -p MemoryMax=8G -p MemorySwapMax=0 /usr/bin/time -v -o "$ROOT/time.txt" python3 -B pc.py results --judge-execution "$APPROVAL")
printf '%q ' "${RUN[@]}" > "$ROOT/command.txt"
printf '\n' >> "$ROOT/command.txt"
date -Is > "$ROOT/start.txt"
date +%s%N > "$ROOT/start_ns.txt"
printf 'START %s\n' "$(cat "$ROOT/start.txt")"
cat "$ROOT/command.txt"
set +e
"${RUN[@]}" > "$ROOT/production.log" 2>&1
rc=$?
set -e
date -Is > "$ROOT/end.txt"
date +%s%N > "$ROOT/end_ns.txt"
printf '%s\n' "$rc" > "$ROOT/production.exitcode"
printf 'PRODUCTION_EXIT %s at %s\n' "$rc" "$(cat "$ROOT/end.txt")"
# Only preserve existing outputs; never resume or re-run the producer.
export ROOT BASE APPROVAL BRANCH UNIT
python3 -B - <<'PY'
import os, json, pathlib, shutil, hashlib, csv, re
root=pathlib.Path(os.environ["ROOT"])
src=root/"fresh-truss-2-1"/"results"
dst=root/"repo"/"examples"/"truss-2-1"/"results"
dst.mkdir(exist_ok=False)
op=dst/"_dig"
op.mkdir()
shutil.copytree(root/"prelaunch_stop_092036",op/"prelaunch_stop")
excluded=[]
for p in sorted(src.rglob("*")) if src.is_dir() else []:
    rel=p.relative_to(src)
    q=dst/rel
    if p.is_symlink(): raise RuntimeError(f"unexpected result symlink: {rel}")
    if p.is_dir(): q.mkdir(parents=True,exist_ok=True); continue
    if not p.is_file(): raise RuntimeError(f"unexpected non-file: {rel}")
    n=p.stat().st_size
    if p.name=="ledger.bin" and n>100_000_000:
        with p.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
        count=None
        for mode in ("solver","reader"):
            summary=p.parent/mode/"summary.json"
            if summary.exists():
                count=json.loads(summary.read_text()).get("nodes")
                if count is not None: break
        count_complete=count is not None
        if count is None:
            idx=p.parent/"solver"/"cells.csv"
            if idx.exists():
                try:
                    with idx.open(newline="") as f:
                        rows=list(csv.DictReader(f))
                    count=sum(int(r["nodes"]) for r in rows if r.get("nodes"))
                except (ValueError,KeyError,TypeError,csv.Error): count=None
        excluded.append(dict(path=str(rel),sha256=digest,bytes=n,decision_count=count,decision_count_complete=count_complete))
        continue
    if n>100_000_000: raise RuntimeError(f"unexpected large non-ledger: {rel} ({n} bytes)")
    q.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(p,q)
for name in ("preflight.log","preflight.exitcode","machine.txt","command.txt","start.txt","end.txt","start_ns.txt","end_ns.txt","production.exitcode","production.log","time.txt","run_once.sh"):
    p=root/name
    if p.is_file(): shutil.copy2(p,op/name)
def read(name): return (root/name).read_text().strip()
timing=(root/"time.txt").read_text() if (root/"time.txt").exists() else ""
m=re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)",timing)
receipt=dict(grade="DIAGNOSTIC_ONLY",judge_execution=os.environ["APPROVAL"],source_commit=os.environ["BASE"],archive_sha256="52b177dbbac7614cb7c5f3420e62324c1e968e1beb2145ee53368afa09982208",result_branch=os.environ["BRANCH"],command=read("command.txt"),memory_control="systemd-run --user --scope; MemoryMax=8G; MemorySwapMax=0",scope=os.environ["UNIT"],start_jst=read("start.txt"),end_jst=read("end.txt"),elapsed_seconds=(int(read("end_ns.txt"))-int(read("start_ns.txt")))/1e9,exitcode=int(read("production.exitcode")),maximum_resident_set_size_kib=int(m[1]) if m else None,attempts=1,retried=False,results_directory_present=src.is_dir(),result_json_present=(src/"RESULT.json").exists(),stop_json_present=(src/"STOP.json").exists(),ledger_threshold_bytes=100_000_000,large_ledgers_kept_on_research_pc=excluded)
(op/"EXECUTION_RECEIPT.json").write_text(json.dumps(receipt,indent=2)+"\n")
if excluded: (op/"LEDGERS_LOCAL.json").write_text(json.dumps(excluded,indent=2)+"\n")
PY
cd "$ROOT/repo"
test "$(git rev-parse HEAD)" = "$BASE"
# Require the requested remote branch to be new; no force and no retries.
set +e
git ls-remote --exit-code --heads origin "refs/heads/$BRANCH" > "$ROOT/registration_branch_check.txt" 2>&1
check_rc=$?
set -e
test "$check_rc" = 2
git switch -c "$BRANCH"
git add -- examples/truss-2-1/results
git diff --cached --stat > "$ROOT/registration_stat.txt"
git -c user.name=Dig -c user.email=154295364+cotaxxxx@users.noreply.github.com commit -m "Experiment 2-1: preserve one-shot primary execution results (Dig)" > "$ROOT/commit.log" 2>&1
git rev-parse HEAD > "$ROOT/result.commit"
set +e
git push origin "HEAD:refs/heads/$BRANCH" > "$ROOT/push.log" 2>&1
push_rc=$?
set -e
printf '%s\n' "$push_rc" > "$ROOT/push.exitcode"
printf 'REGISTRATION_EXIT %s commit=%s\n' "$push_rc" "$(cat "$ROOT/result.commit")"
exit "$push_rc"

