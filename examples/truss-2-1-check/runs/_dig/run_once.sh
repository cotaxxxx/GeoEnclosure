#!/bin/bash
set -euo pipefail
export GIT_TERMINAL_PROMPT=0 LC_ALL=C PYTHONDONTWRITEBYTECODE=1
ROOT="$HOME/TRUSS_2_1_MUSE_CHECK_EXECUTION_20261213_522d3ce"
PY="$HOME/COORBITAL_N8_N9_PRIMARY_EXECUTION_20261212_b83dfe8/runtime/bin/python"
BASE=f9ab37fa01f419e31d4e1148b0fd988708a3f937
APPROVAL=522d3ced76433f6f79ce6fcb334f1b8a25f18674
ENV_APPROVAL=2e1b6f571b5ed6eb847fcaeb441a29d9672752bf
BRANCH=muse/truss-2-1-check-20261213
SRC="$ROOT/fresh/truss-2-1-check"
REC="$ROOT/run_records"
trap 'rc=$?; printf "%s exit=%s\n" "$(date -Is)" "$rc" > "$ROOT/operator.exit"; printf "operator_exit=%s\n" "$rc"' EXIT
test "$(cat "$ROOT/preflight.exitcode")" = 0
test "$(git -C "$ROOT/repo" rev-parse HEAD)" = "$BASE"
test -z "$(git -C "$ROOT/repo" status --porcelain)"
test ! -e "$ROOT/repo/examples/truss-2-1-check"
cd "$SRC"
for f in solver_case1.jsonl solver_case2.jsonl reader_case1.jsonl reader_case2.jsonl map_case1.svg map_case2.svg; do test ! -e "$f"; done
mkdir "$REC"
{
  date -Is
  hostname
  uname -srmo
  lscpu || true
  free -h || true
  df -h "$ROOT" || true
  systemd-run --version || true
  "$PY" -B -c 'import sys,numpy; print("python executable:",sys.executable); print("python:",sys.version); print("numpy:",numpy.__version__); print("numpy path:",numpy.__file__); assert sys.version_info[:3]==(3,12,16) and numpy.__version__=="2.3.5"'
} > "$REC/machine.txt"
"$PY" -B - <<'PYCODE' > "$REC/python_environment.json"
import json,sys,numpy
print(json.dumps({"python_path":sys.executable,"python_version":sys.version,"numpy_version":numpy.__version__,"numpy_path":numpy.__file__,"prefix":sys.prefix,"installed_or_modified":False},indent=2))
PYCODE
mkdir "$ROOT/execution.once"
date -Is > "$REC/start.txt"
date +%s%N > "$REC/start_ns.txt"
printf 'START %s\n' "$(cat "$REC/start.txt")"
printf 'stage\tstart_jst\tend_jst\telapsed_ns\texitcode\n' > "$REC/stages.tsv"
run_stage() {
  local stage="$1" unit rc started ended ns0 ns1
  shift
  unit="geoenclosure-truss-2-1-muse-$stage-522d3ce.scope"
  local -a cmd=(systemd-run --user --scope --unit="$unit" -p MemoryMax=8G -p MemorySwapMax=0 /usr/bin/time -v -o "$REC/$stage.time.txt" "$PY" -B "$@")
  printf '%q ' "${cmd[@]}" > "$REC/$stage.command.txt"
  printf '\n' >> "$REC/$stage.command.txt"
  started=$(date -Is)
  ns0=$(date +%s%N)
  printf 'STAGE_START %s %s\n' "$stage" "$started"
  if "${cmd[@]}" > "$REC/$stage.stdout.log" 2> "$REC/$stage.stderr.log"; then rc=0; else rc=$?; fi
  ended=$(date -Is)
  ns1=$(date +%s%N)
  printf '%s\n' "$rc" > "$REC/$stage.exitcode"
  printf '%s\t%s\t%s\t%s\t%s\n' "$stage" "$started" "$ended" "$((ns1-ns0))" "$rc" >> "$REC/stages.tsv"
  printf 'STAGE_END %s %s exit=%s\n' "$stage" "$ended" "$rc"
  return "$rc"
}
rc=0
if run_stage solver_case1 solver.py --case 1 --out solver_case1.jsonl &&
   run_stage solver_case2 solver.py --case 2 --out solver_case2.jsonl &&
   run_stage reader_case1 reader.py --case 1 --out reader_case1.jsonl &&
   run_stage reader_case2 reader.py --case 2 --out reader_case2.jsonl &&
   run_stage compare_case1 compare.py solver_case1.jsonl reader_case1.jsonl map_case1.svg &&
   run_stage compare_case2 compare.py solver_case2.jsonl reader_case2.jsonl map_case2.svg; then
  rc=0
else
  rc=$?
fi
date -Is > "$REC/end.txt"
date +%s%N > "$REC/end_ns.txt"
printf '%s\n' "$rc" > "$ROOT/production.exitcode"
printf 'PRODUCTION_EXIT %s %s\n' "$rc" "$(cat "$REC/end.txt")"
# Preserve outputs even on a nonzero stage exit. Never re-run a stage.
export ROOT PY BASE APPROVAL ENV_APPROVAL BRANCH SRC REC
"$PY" -B - <<'PYCODE'
import csv, hashlib, json, os, pathlib, re, shutil, zipfile
root=pathlib.Path(os.environ["ROOT"])
src=pathlib.Path(os.environ["SRC"])
rec=pathlib.Path(os.environ["REC"])
dst=root/"repo"/"examples"/"truss-2-1-check"
dst.mkdir(exist_ok=False)
runs=dst/"runs"
runs.mkdir()
op=runs/"_dig"
op.mkdir()
arc=root/"archives"
zipname="truss-2-1-check-20261213-fix1.zip"
original={}
with zipfile.ZipFile(arc/zipname) as z:
    for item in z.infolist():
        if not item.is_dir():
            p=pathlib.PurePosixPath(item.filename)
            rel=pathlib.Path(*p.parts[1:])
            original[rel]=hashlib.sha256(z.read(item)).hexdigest()
def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()
modified=[]
for rel,h in original.items():
    p=src/rel
    if not p.is_file() or digest(p)!=h:
        modified.append(str(rel))
    q=dst/rel
    q.parent.mkdir(parents=True,exist_ok=True)
    if p.is_file(): shutil.copy2(p,q)
for p in sorted(src.rglob("*")):
    rel=p.relative_to(src)
    if p.is_symlink(): raise RuntimeError(f"unexpected symlink {rel}")
    if p.is_file() and rel not in original:
        q=runs/rel
        q.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(p,q)
for p in sorted(arc.iterdir()):
    if p.is_file(): shutil.copy2(p,dst/p.name)
for p in sorted(rec.iterdir()):
    if p.is_file(): shutil.copy2(p,op/p.name)
for name in ("preflight.log","preflight.exitcode","run_once.sh","production.exitcode"):
    p=root/name
    if p.is_file(): shutil.copy2(p,op/name)
for i in (1,2):
    p=rec/f"compare_case{i}.stdout.log"
    if p.is_file():
        # Preserve stdout exactly, with a JSON extension only if parseable.
        try: json.loads(p.read_text())
        except (ValueError,UnicodeError): pass
        else: shutil.copy2(p,runs/f"compare_case{i}.json")
stages=[]
with (rec/"stages.tsv").open(newline="") as f:
    for row in csv.DictReader(f,delimiter="\t"):
        name=row["stage"]
        t=rec/f"{name}.time.txt"
        m=re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)",t.read_text()) if t.exists() else None
        stages.append(dict(stage=name,command=(rec/f"{name}.command.txt").read_text().strip(),start_jst=row["start_jst"],end_jst=row["end_jst"],elapsed_seconds=int(row["elapsed_ns"])/1e9,exitcode=int(row["exitcode"]),maximum_resident_set_size_kib=int(m[1]) if m else None,attempts=1,memory_limit_bytes=8589934592,swap_limit_bytes=0))
exitcode=int((root/"production.exitcode").read_text())
expected=["solver_case1","solver_case2","reader_case1","reader_case2","compare_case1","compare_case2"]
files_expected=[f"{s}.jsonl" for s in expected[:4]]+[f"{s}.jsonl.summary.json" for s in expected[:4]]+["map_case1.svg","map_case2.svg","compare_case1.json","compare_case2.json"]
missing=[x for x in files_expected if not (runs/x).is_file()]
receipt=dict(grade="DIAGNOSTIC_ONLY",source_commit=os.environ["APPROVAL"],environment_approval=os.environ["ENV_APPROVAL"],fix1_sha256=digest(arc/zipname),old_zip_sha256=digest(arc/"truss-2-1-check-20261213.zip"),registration_base=os.environ["BASE"],registration_branch=os.environ["BRANCH"],python_environment=json.loads((rec/"python_environment.json").read_text()),prior_preflight_stop={"date_jst":"2026-12-13","reason":"system python3 had no numpy; ModuleNotFoundError","production_invocations":0,"installation_attempted":False,"approval_for_existing_environment":os.environ["APPROVAL"]},start_jst=(rec/"start.txt").read_text().strip(),end_jst=(rec/"end.txt").read_text().strip(),elapsed_seconds=(int((rec/"end_ns.txt").read_text())-int((rec/"start_ns.txt").read_text()))/1e9,exitcode=exitcode,stages=stages,retried=False,entrance_executed=False,modified_original_files=modified,missing_expected_outputs=missing,status="COMPLETED" if exitcode==0 and [x["stage"] for x in stages]==expected and not modified and not missing else "HOLD")
(op/"EXECUTION_RECEIPT.json").write_text(json.dumps(receipt,indent=2,ensure_ascii=False)+"\n")
(op/"BUNDLE_VERIFICATION.json").write_text(json.dumps({"original_member_sha256":{str(k):v for k,v in original.items()},"modified_original_files":modified},indent=2)+"\n")
if receipt["status"]!="COMPLETED":
    (op/"STOP.json").write_text(json.dumps({"status":"HOLD","exitcode":exitcode,"modified_original_files":modified,"missing_expected_outputs":missing},indent=2)+"\n")
print("Preserved outputs, bundle files, original archives and stage records; status="+receipt["status"])
oversized=[str(p.relative_to(dst)) for p in dst.rglob("*") if p.is_file() and p.stat().st_size>100_000_000]
if oversized:
    (op/"REGISTRATION_BLOCKED.json").write_text(json.dumps({"reason":"GitHub file size limit; retained locally","files":oversized},indent=2)+"\n")
    raise RuntimeError("oversized result files; no data silently omitted")
PYCODE
cd "$ROOT/repo"
test "$(git rev-parse HEAD)" = "$BASE"
if git ls-remote --exit-code --heads origin "refs/heads/$BRANCH" > "$ROOT/registration_branch_check.txt" 2>&1; then
  echo "STOP: requested branch already exists"; exit 1
else
  check_rc=$?
fi
test "$check_rc" = 2
git switch -c "$BRANCH"
git add -f -- examples/truss-2-1-check
git diff --cached --stat > "$ROOT/registration_stat.txt"
git -c user.name=Dig -c user.email=154295364+cotaxxxx@users.noreply.github.com commit -m "Experiment 2-1: preserve one-shot Muse fix1 check execution (Dig)" > "$ROOT/commit.log" 2>&1
git rev-parse HEAD > "$ROOT/result.commit"
if git push origin "HEAD:refs/heads/$BRANCH" > "$ROOT/push.log" 2>&1; then push_rc=0; else push_rc=$?; fi
printf '%s\n' "$push_rc" > "$ROOT/push.exitcode"
printf 'REGISTRATION_EXIT %s commit=%s\n' "$push_rc" "$(cat "$ROOT/result.commit")"
exit "$push_rc"

