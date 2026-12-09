"""Record both readers on the one registered solver ledger, in an exclusive directory."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from entry import dump
from reader_sources import ROOT, SOURCE_COMMIT, REGISTERED, registered_inputs, sha

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    run, out = args.run.resolve(), args.out.resolve()
    if out.is_relative_to(run):
        ap.error("place the new output outside the original run")
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS.txt"], cwd=ROOT, check=True)
    registered_inputs(run)
    out.mkdir(exist_ok=False)
    summaries = {}
    for name in ("reader0", "reader1"):
        report_path = out / (name+".json")
        rc = subprocess.run([sys.executable, "-B", str(ROOT/(name+".py")), str(run), str(report_path)]).returncode
        if report_path.is_file():
            data = report_path.read_bytes()
            row = json.loads(data)
            summaries[name] = {k: row[k] for k in ("status", "reason", "cpu", "reader_calls") if k in row}
            summaries[name]["report_sha256"] = sha(data)
        else:
            summaries[name] = {"status": "ERROR", "reason": "reader exited without a report"}
        summaries[name]["exit_code"] = rc
    registered_inputs(run)
    dump(out/"comparison.json", {"source_commit": SOURCE_COMMIT, "inputs": REGISTERED,
         "readers": summaries, "grade": "DIAGNOSTIC_ONLY"})
    baseline, amended = summaries["reader0"], summaries["reader1"]
    return 0 if (baseline["exit_code"] == 2 and baseline["status"] == "UNCONFIRMED"
                 and baseline.get("reason") == "reader did not certify RISING"
                 and amended["exit_code"] == 0 and amended["status"] == "VERIFIED") else 2

if __name__ == "__main__":
    sys.exit(main())
