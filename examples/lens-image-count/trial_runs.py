#!/usr/bin/env python3
"""Trial runs on artificial inputs (PLAN.md): every version, budgets from PLAN_INPUTS.json, results as they are.

Usage:  python3 -B trial_runs.py [--jobs N] [--record TRIAL_RECORD.json] WORK_DIRECTORY
Runs cases A, B, TA with both versions for each trial budget, re-reads each run with
verify_certificate.py, and writes a table.  Nothing here touches the lens problem (u, v) = (1, 1).
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--record", default=os.path.join(HERE, "build", "TRIAL_RECORD.local.json"))
    ap.add_argument("--inputs", default=os.path.join(HERE, "PLAN_INPUTS.json"))
    ap.add_argument("--cases", default="A,B,TA")
    ap.add_argument("--budgets", default="")
    ap.add_argument("work")
    args = ap.parse_args()
    with open(args.inputs, encoding="utf-8") as f:
        plan = json.load(f)
    budgets = [int(b) for b in args.budgets.split(",")] if args.budgets else plan["artificial"]["trial_budgets"]
    rows = []
    for case in args.cases.split(","):
        for budget in budgets:
            out = os.path.join(args.work, f"{case}_{budget}")
            subprocess.run([sys.executable, "-B", os.path.join(HERE, "run_case.py"), "--inputs", args.inputs,
                            "--case", case, "--budget", str(budget), out], check=True)
            chk = subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "verify_certificate.py"),
                                  "--jobs", str(args.jobs), out])
            with open(os.path.join(out, "RESULT.json"), encoding="utf-8") as f:
                res = json.load(f)
            with open(os.path.join(out, "INDEPENDENT_CHECK.json"), encoding="utf-8") as f:
                ind = json.load(f)
            for v, r in res["versions"].items():
                d = ind["versions"][v]["dec_leaves"]
                rows.append({"case": case, "budget": budget, "version": v, "status": r["status"], "tests": r["tests"],
                             "count_attempts": r["count_attempts"], "count_failures": r["count_failures"],
                             "leaves": r["leaves"], "dec_leaves_by_N": r["dec_leaves_by_N"],
                             "depth_max": r["depth_max"],
                             "open_over_not_band": r["volume_fraction"]["open_over_not_band"],
                             "three_images": r["three_images"], "mismatch_count": r["mismatch_count"],
                             "cpu_s": round(r["cpu_s"], 1),
                             "reread": {k: d[k] for k in ("count", "confirmed", "different_count", "unread",
                                                          "equation_as_written_not_confirmed", "table_value_differs",
                                                          "leaves_bisected_here", "seconds")},
                             "reread_verdict": ind["verdict"], "reread_exit": chk.returncode,
                             "cross_version": res.get("cross_version")})
                print(json.dumps(rows[-1]), flush=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.record)), exist_ok=True)
    with open(args.record, "w", encoding="utf-8") as f:
        json.dump({"schema": 1, "state": "DIAGNOSTIC_ONLY", "what": "trial runs on artificial inputs, as they came out",
                   "rows": rows}, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
