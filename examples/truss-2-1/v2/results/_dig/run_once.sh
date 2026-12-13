#!/bin/bash
set -euo pipefail
export LC_ALL=C GIT_TERMINAL_PROMPT=0 PYTHONDONTWRITEBYTECODE=1
ROOT="$HOME/TRUSS_2_1_V2_PRIMARY_EXECUTION_20261213_1082357"
BASE=132c3cf8a1123a6e15f826121e43fb89062d3b99
APPROVAL=1082357c8900b131a0d8a2136394d0bfb1b03c9f
FIRST=a71642d68cad768a0e8bc37264026062db03ec0b
FIRST_REPO="$HOME/TRUSS_2_1_PRIMARY_EXECUTION_20261213_892d440/repo"
BRANCH=dig/truss-2-1-v2-result-20261213
REC="$ROOT/run_records"
SRC="$ROOT/fresh-truss-v2"
trap 'rc=$?; printf "%s exit=%s\n" "$(date -Is)" "$rc" > "$ROOT/operator.exit"; printf "operator_exit=%s\n" "$rc"' EXIT
test "$(cat "$ROOT/preflight.exitcode")" = 0
test "$(git -C "$ROOT/repo" rev-parse HEAD)" = "$BASE"
test -z "$(git -C "$ROOT/repo" status --porcelain)"
test ! -e "$SRC/results"
test ! -e "$ROOT/repo/examples/truss-2-1/v2/results"
mkdir "$REC"
{
 date -Is
 hostname
 uname -srmo
 lscpu || true
 free -h
 df -h "$ROOT"
 python3 --version
 g++ --version
 systemd-run --version
 sha256sum "$SRC/build/primary"
} > "$REC/machine.txt"
cd "$SRC"
mkdir "$ROOT/execution.once"
date -Is > "$REC/start.txt"
date +%s%N > "$REC/start_ns.txt"
printf 'stage\tstart_jst\tend_jst\telapsed_ns\texitcode\n' > "$REC/stages.tsv"
run_stage() {
 local stage="$1" unit start end ns0 ns1 rc
 shift
 unit="geoenclosure-truss-2-1-v2-$stage-1082357.scope"
 local -a cmd=(systemd-run --user --scope --unit="$unit" -p MemoryMax=8G -p MemorySwapMax=0 /usr/bin/time -v -o "$REC/$stage.time.txt" "$@")
 printf '%q ' "${cmd[@]}" > "$REC/$stage.command.txt"
 printf '\n' >> "$REC/$stage.command.txt"
 start=$(date -Is)
 ns0=$(date +%s%N)
 printf 'STAGE_START %s %s\n' "$stage" "$start"
 if "${cmd[@]}" > "$REC/$stage.stdout.log" 2> "$REC/$stage.stderr.log"; then rc=0; else rc=$?; fi
 end=$(date -Is)
 ns1=$(date +%s%N)
 printf '%s\n' "$rc" > "$REC/$stage.exitcode"
 printf '%s\t%s\t%s\t%s\t%s\n' "$stage" "$start" "$end" "$((ns1-ns0))" "$rc" >> "$REC/stages.tsv"
 printf 'STAGE_END %s %s exit=%s\n' "$stage" "$end" "$rc"
 return "$rc"
}
if run_stage production python3 -B pc.py results --judge-execution "$APPROVAL"; then prod_rc=0; else prod_rc=$?; fi
printf '%s\n' "$prod_rc" > "$ROOT/production.exitcode"
# Read only the accepted first-round commit, after the production stage.
compare_rc=not_started
if [ "$prod_rc" = 0 ] && [ -f results/RESULT.json ]; then
  printf 'FIRST_SNAPSHOT_START %s\n' "$(date -Is)"
  if (
    set -euo pipefail
    test "$(git -C "$FIRST_REPO" rev-parse HEAD)" = "$FIRST"
    mkdir "$ROOT/first_snapshot"
    git -C "$FIRST_REPO" archive "$FIRST" examples/truss-2-1/results | tar -xf - -C "$ROOT/first_snapshot"
    printf '%s\n' "$FIRST" > "$REC/first_commit.txt"
    chmod -R a-w "$ROOT/first_snapshot"
  ); then
    FIRST_RESULTS="$ROOT/first_snapshot/examples/truss-2-1/results"
    export FIRST_RESULTS
    if run_stage comparison python3 -B compare_v1.py "$FIRST_RESULTS" results results/v1_to_v2.json; then compare_rc=0; else compare_rc=$?; fi
  else
    compare_rc=snapshot_failed
  fi
fi
printf '%s\n' "$compare_rc" > "$ROOT/comparison.exitcode"
date -Is > "$REC/end.txt"
date +%s%N > "$REC/end_ns.txt"
printf 'PRODUCTION_EXIT %s COMPARISON_EXIT %s\n' "$prod_rc" "$compare_rc"
# Preserve even partial output. Do not rerun either stage.
export ROOT BASE APPROVAL FIRST BRANCH REC SRC
python3 -B - <<'PY'
import os,json,pathlib,shutil,hashlib,csv,re
root=pathlib.Path(os.environ["ROOT"])
src=pathlib.Path(os.environ["SRC"])/"results"
rec=pathlib.Path(os.environ["REC"])
dst=root/"repo"/"examples"/"truss-2-1"/"v2"/"results"
dst.mkdir(exist_ok=False)
op=dst/"_dig"
op.mkdir()
omitted=[]
for p in sorted(src.rglob("*")) if src.is_dir() else []:
    rel=p.relative_to(src)
    q=dst/rel
    if p.is_symlink(): raise RuntimeError(f"unexpected symlink: {rel}")
    if p.is_dir(): q.mkdir(parents=True,exist_ok=True); continue
    if not p.is_file(): raise RuntimeError(f"unexpected file: {rel}")
    n=p.stat().st_size
    if p.name=="ledger.bin" and n>100_000_000:
        with p.open("rb") as f: h=hashlib.file_digest(f,"sha256").hexdigest()
        count=None
        for mode in ("solver","reader"):
            summary=p.parent/mode/"summary.json"
            if summary.exists():
                count=json.loads(summary.read_text()).get("nodes")
                if count is not None: break
        complete=count is not None
        if count is None:
            idx=p.parent/"solver"/"cells.csv"
            if idx.is_file():
                try:
                    with idx.open(newline="") as f: count=sum(int(r["nodes"]) for r in csv.DictReader(f) if r.get("nodes"))
                except (ValueError,KeyError,TypeError,csv.Error): count=None
        omitted.append({"path":str(rel),"sha256":h,"bytes":n,"decision_count":count,"decision_count_complete":complete})
        continue
    q.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(p,q)
for p in rec.iterdir():
    if p.is_file(): shutil.copy2(p,op/p.name)
for name in ("preflight.log","preflight.exitcode","run_once.sh","production.exitcode","comparison.exitcode"):
    shutil.copy2(root/name,op/name)
stages=[]
with (rec/"stages.tsv").open(newline="") as f:
    for row in csv.DictReader(f,delimiter="\t"):
        s=row["stage"]
        tf=rec/f"{s}.time.txt"
        m=re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)",tf.read_text()) if tf.is_file() else None
        stages.append(dict(stage=s,command=(rec/f"{s}.command.txt").read_text().strip(),start_jst=row["start_jst"],end_jst=row["end_jst"],elapsed_seconds=int(row["elapsed_ns"])/1e9,exitcode=int(row["exitcode"]),maximum_resident_set_size_kib=int(m[1]) if m else None,attempts=1,memory_limit_bytes=8589934592,swap_limit_bytes=0))
prod=int((root/"production.exitcode").read_text())
compare=(root/"comparison.exitcode").read_text().strip()
expected=[f"{r}_{s}/{m}/summary.json" for r in ("physical","global") for s in ("naive","domain","geo") for m in ("solver","reader")]+["RUN.json","RESULT.json","v1_to_v2.json","physical_map.svg","global_map.svg","physical_comparison.json","global_comparison.json"]
missing=[p for p in expected if not (dst/p).is_file()]
receipt=dict(grade="DIAGNOSTIC_ONLY",judge_execution=os.environ["APPROVAL"],source_commit=os.environ["BASE"],archive_sha256="ce6a7031f10a3f65f96cbcf1818072d13d460090f6cae94cd25545d694c196f5",first_result_commit=os.environ["FIRST"],first_round_read_only=True,registration_branch=os.environ["BRANCH"],start_jst=(rec/"start.txt").read_text().strip(),end_jst=(rec/"end.txt").read_text().strip(),elapsed_seconds=(int((rec/"end_ns.txt").read_text())-int((rec/"start_ns.txt").read_text()))/1e9,production_exitcode=prod,comparison_exitcode=compare,stages=stages,retried=False,entry_remeasured=False,large_ledgers_local=omitted,missing_expected_outputs=missing,status="COMPLETED" if prod==0 and compare=="0" and not missing else "HOLD")
(op/"EXECUTION_RECEIPT.json").write_text(json.dumps(receipt,indent=2)+"\n")
if omitted: (op/"LEDGERS_LOCAL.json").write_text(json.dumps(omitted,indent=2)+"\n")
if receipt["status"]!="COMPLETED": (op/"OPERATOR_HOLD.json").write_text(json.dumps({"status":"HOLD","production_exitcode":prod,"comparison_exitcode":compare,"missing_expected_outputs":missing},indent=2)+"\n")
print("PRESERVED status="+receipt["status"])
oversized=[str(p.relative_to(dst)) for p in dst.rglob("*") if p.is_file() and p.stat().st_size>100_000_000]
if oversized:
    (op/"REGISTRATION_BLOCKED.json").write_text(json.dumps({"reason":"oversized non-ledger file; preserved locally","files":oversized},indent=2)+"\n")
    raise RuntimeError("oversized non-ledger file")
PY
cd "$ROOT/repo"
test "$(git rev-parse HEAD)" = "$BASE"
if git ls-remote --exit-code --heads origin "refs/heads/$BRANCH" > "$ROOT/registration_branch_check.txt" 2>&1; then
 echo "STOP: branch already exists"; exit 1
else
 check_rc=$?
fi
test "$check_rc" = 2
git switch -c "$BRANCH"
git add -f -- examples/truss-2-1/v2/results
git diff --cached --stat > "$ROOT/registration_stat.txt"
git -c user.name=Dig -c user.email=154295364+cotaxxxx@users.noreply.github.com commit -m "Experiment 2-1 v2: preserve one-shot rematch and first-round comparison (Dig)" > "$ROOT/commit.log" 2>&1
git rev-parse HEAD > "$ROOT/result.commit"
if git push origin "HEAD:refs/heads/$BRANCH" > "$ROOT/push.log" 2>&1; then push_rc=0; else push_rc=$?; fi
printf '%s\n' "$push_rc" > "$ROOT/push.exitcode"
printf 'REGISTRATION_EXIT %s commit=%s\n' "$push_rc" "$(cat "$ROOT/result.commit")"
exit "$push_rc"

