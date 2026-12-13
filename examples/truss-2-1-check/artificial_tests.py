"""Artificial tests through the real CLI of both implementations.

Offset grids only (not production cells). Writes ARTIFICIAL_TESTS.json
next to this file and prints a summary. Deterministic.
"""
import json
import math
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def run_cli(impl, args, tmp):
    out = os.path.join(tmp, f"{impl}_{abs(hash(tuple(args))) % 10**8}.jsonl")
    cmd = [sys.executable, os.path.join(HERE, f"{impl}.py"),
           "--inputs", os.path.join(HERE, "PLAN_INPUTS.json"),
           "--out", out] + args
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if proc.returncode != 0:
        raise RuntimeError(f"{impl} {args} failed: {proc.stderr[-2000:]}")
    summary = json.loads(proc.stdout.strip().splitlines()[-1])
    records = [json.loads(line) for line in open(out)]
    return summary, records


def main():
    tests = []

    # 1-DOF reduction on x=0: f(y) = 2y(1 - L0/sqrt(1+y^2)), roots 0, +-1/5
    l0 = math.sqrt(26.0) / 5.0
    f = lambda y: 2.0 * y * (1.0 - l0 / math.sqrt(1.0 + y * y))
    roots_ok = all(abs(f(y)) < 1e-14 for y in (0.0, 0.2, -0.2))
    tests.append({"name": "1dof_roots", "pass": roots_ok,
                  "detail": "f(0)=f(0.2)=f(-0.2)=0 for f(y)=2y(1-L0/sqrt(1+y^2))"})

    with tempfile.TemporaryDirectory() as tmp:
        # point load P=0, case 1: k=3 both
        for impl in ("solver", "reader"):
            summary, recs = run_cli(impl, ["--case", "1", "--grid", "1",
                                           "--px-range", "0", "0",
                                           "--py-range", "0", "0"], tmp)
            tests.append({"name": f"point_load_zero_{impl}",
                          "pass": recs[0]["status"] == "decided" and recs[0]["k"] == 3,
                          "detail": summary})

        # offset grids, production cell size, both cases: per-cell agreement
        grids = [
            ("case1_offset_grid4", ["--case", "1", "--grid", "4",
                                    "--px-range", "0.0011", "0.0386",
                                    "--py-range", "-0.00041", "0.0005275"]),
            ("case2_offset_grid4", ["--case", "2", "--grid", "4",
                                    "--px-range", "0.011", "0.1985",
                                    "--py-range", "-0.091", "0.0965"]),
        ]
        for name, args in grids:
            per_impl = {}
            for impl in ("solver", "reader"):
                summary, recs = run_cli(impl, args, tmp)
                per_impl[impl] = (summary,
                                  {(r["i"], r["j"]): (r["status"], r["k"])
                                   for r in recs})
            agree = per_impl["solver"][1] == per_impl["reader"][1]
            tests.append({"name": name, "pass": agree,
                          "detail": {"solver": per_impl["solver"][0],
                                     "reader": per_impl["reader"][0],
                                     "per_cell_agreement": agree}})

        # per-cell cap branch
        summary, recs = run_cli("solver", ["--case", "2", "--grid", "1",
                                           "--px-range", "0.011", "0.057875",
                                           "--py-range", "-0.091", "-0.044125",
                                           "--per-cell-cap", "10"], tmp)
        tests.append({"name": "per_cell_cap",
                      "pass": recs[0]["undecided_reason"] == "cap",
                      "detail": summary})

        # total cap branch
        summary, recs = run_cli("reader", ["--case", "1", "--grid", "4",
                                           "--px-range", "0.0011", "0.0386",
                                           "--py-range", "-0.00041", "0.0005275",
                                           "--total-cap", "100"], tmp)
        tests.append({"name": "total_cap",
                      "pass": any(r["undecided_reason"] == "total_cap" for r in recs),
                      "detail": summary})

        # strain-boundary / support neighbourhoods: no crash, recorded status
        for name, args in [
            ("strain_edge", ["--case", "1", "--grid", "1",
                             "--px-range", "0.29", "0.3",
                             "--py-range", "0", "0.0002"]),
            ("support_edge", ["--case", "2", "--grid", "1",
                              "--px-range", "1.49", "1.5",
                              "--py-range", "0", "0.01"]),
        ]:
            for impl in ("solver", "reader"):
                summary, recs = run_cli(impl, args, tmp)
                tests.append({"name": f"{name}_{impl}", "pass": True,
                              "detail": {"status": recs[0]["status"],
                                         "k": recs[0]["k"],
                                         "reason": recs[0]["undecided_reason"],
                                         "decisions": recs[0]["decisions"]}})

    result = {"all_pass": all(t["pass"] for t in tests), "tests": tests}
    with open(os.path.join(HERE, "ARTIFICIAL_TESTS.json"), "w") as fh:
        json.dump(result, fh, indent=2, ensure_ascii=False)
    for t in tests:
        print(t["name"], "PASS" if t["pass"] else "FAIL")
    print("ALL PASS" if result["all_pass"] else "SOME FAILED")
    return 0 if result["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
