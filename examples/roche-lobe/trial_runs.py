#!/usr/bin/env python3
"""Trial runs on artificial inputs (PLAN.md): every version, budgets from PLAN_INPUTS.json, results as they are.

Usage:  python3 -B trial_runs.py [--jobs N] [--record FILE] WORK_DIRECTORY
Runs problems A, B on cases W, M with all versions for each trial budget, re-reads each run with
verify_certificate.py, and writes a table.  Nothing here touches the real problem (q = 0).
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
    ap.add_argument("work")
    args = ap.parse_args()
    with open(os.path.join(HERE, "PLAN_INPUTS.json"), encoding="utf-8") as f:
        art = json.load(f)["artificial"]
    rows = []
    for problem in art["problems"]:
        for case in art["cases"]:
            for budget in art["trial_budgets"]:
                out = os.path.join(args.work, f"{problem}_{case}_{budget}")
                subprocess.run([sys.executable, "-B", os.path.join(HERE, "run_case.py"), "--problem", problem,
                                "--case", case, "--budget", str(budget), out], check=True, stdout=subprocess.DEVNULL)
                chk = subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "verify_certificate.py"),
                                      "--jobs", str(args.jobs), out], stdout=subprocess.DEVNULL)
                with open(os.path.join(out, "RESULT.json"), encoding="utf-8") as f:
                    res = json.load(f)
                with open(os.path.join(out, "INDEPENDENT_CHECK.json"), encoding="utf-8") as f:
                    ind = json.load(f)
                for v, r in res["versions"].items():
                    rr = ind["versions"][v]["reread"]
                    rows.append({"problem": problem, "case": case, "budget": budget, "version": v,
                                 "status": r["status"], "tests": r["tests"], "read_attempts": r["read_attempts"],
                                 "read_failures": r["read_failures"], "leaves": r["leaves"],
                                 "open_over_not_band": r["open_over_not_band"],
                                 "dec_mu_lower_end_min": r["dec_mu_lower_end_min_float"],
                                 "half_minus_dec_mu_upper_end_max": r["half_minus_dec_mu_upper_end_max_float"],
                                 "mismatch_count": r["mismatch_count"], "cpu_s": round(r["cpu_s"], 1),
                                 "reread": {k: rr[k] for k in rr if k != "seconds"}, "reread_seconds": rr["seconds"],
                                 "reread_problems": ind["versions"][v]["problems"],
                                 "reread_verdict": ind["verdict"], "reread_exit": chk.returncode,
                                 "cross_version": {k: [c["overlapping_dec_pairs"], c["pairs_not_consistent"]]
                                                   for k, c in res["cross_version"].items() if v in k.split("|")}})
                    print(json.dumps(rows[-1]), flush=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.record)), exist_ok=True)
    with open(args.record, "w", encoding="utf-8") as f:
        json.dump({"schema": 1, "state": "DIAGNOSTIC_ONLY", "what": "trial runs on artificial inputs, as they came out",
                   "rows": rows}, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
