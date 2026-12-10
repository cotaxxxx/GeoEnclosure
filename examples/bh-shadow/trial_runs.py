#!/usr/bin/env python3
"""Trial runs on the artificial problems (PLAN.md section 9): every version, every budget, every ledger re-read.

  python3 -B trial_runs.py WORK_DIR TRIAL_RECORD.json [--jobs 4]
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verify_certificate as vc          # noqa: E402


def main():
    work, record = sys.argv[1], sys.argv[2]
    jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 4
    inputs = os.path.join(HERE, "PLAN_INPUTS.json")
    with open(inputs, encoding="utf-8") as f:
        plan = json.load(f)
    rows = []
    for problem in plan["artificial"]["problems"]:
        for budget in plan["artificial"]["trial_budgets"]:
            out = os.path.join(work, f"{problem}_{budget}")
            subprocess.run([sys.executable, "-B", os.path.join(HERE, "run_case.py"), "--problem", problem,
                            "--budget", str(budget), out], check=True, stdout=subprocess.DEVNULL)
            with open(os.path.join(out, "RESULT.json"), encoding="utf-8") as f:
                res = json.load(f)
            for v, r in res["versions"].items():
                ver = vc.verify(inputs, problem, os.path.join(out, f"LEDGER_{v}.jsonl.gz"), jobs)
                rows.append({"problem": problem, "q": res["q"], "budget": budget, "version": v, "run": r,
                             "cross_version": res.get("cross_version"), "re_reading": ver})
                print(problem, budget, v, r["status"], r["tests"], ver["verdict"], flush=True)
    with open(record, "w", encoding="utf-8") as f:
        json.dump({"schema": 1, "state": "DIAGNOSTIC_ONLY", "note": "artificial problems only (q != 0)",
                   "rows": rows}, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
