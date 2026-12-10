#!/usr/bin/env python3
"""Entrance check (PLAN.md): ten zero-width points of the real problem (q = 0), measured once.

Usage:
    python3 -B entrance_check.py --code-commit SHA            (once; writes ENTRANCE_CHECK.json, never overwrites)
    python3 -B entrance_check.py --rehearsal OUT.json         (artificial problem A at other points; any number of times)

Points and criteria are read from PLAN_INPUTS.json and are not changed here.  The criteria are evaluated
for the registered versions (naive, ge) and, separately and identically, for the amended versions
(naive-r1, ge-r1) of AMENDMENT_1.md.
"""
import argparse
import json
import os
import platform
import sys
import time
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_case as rc                    # noqa: E402
import verify_certificate as vc          # noqa: E402

REHEARSAL_POINTS = {"R1": "3/1024", "R2": "1/16", "R3": "5/16", "R4": "7/16", "R5": "1/2"}   # problem A only
REPS = 200


def measure(problem, points, library):
    plan = rc.Plan(os.path.join(HERE, "PLAN_INPUTS.json"), problem, "W")
    kernel = rc.Kernel(library)
    assert kernel.env == 15
    out = {}
    for name, text in points.items():
        mu = Fr(text)
        x = float(mu)
        assert Fr(x) == mu
        form = 1 if mu >= plan.switch else 0
        rec = {"mu": str(mu), "form": "AB"[form]}
        for v in plan.versions:
            base, p2 = plan.variant[v]
            call = (lambda: kernel.naive(plan, x, x, plan.box_cap, p2)) if base == "naive" else \
                   (lambda: kernel.ge(plan, x, x, form, plan.box_cap, p2))
            ok, r = call()
            t0 = time.perf_counter()
            for _ in range(REPS):
                call()
            dt = (time.perf_counter() - t0) / REPS
            r = {k: ([float(z).hex() for z in val] if isinstance(val, list) else
                     (float(val).hex() if isinstance(val, float) else val)) for k, val in r.items()}
            r.update(ok=ok, seconds_per_point=dt, seconds_per_test=dt / r["tests"] if r["tests"] else None)
            rec[v] = r
        t0 = time.perf_counter()
        code, why = vc.read_box(plan.q, mu, mu)
        wok, D = vc.written_check(plan.q, mu)
        rec["reread"] = {"scaled_formulas": code, "as_written_ok": wok,
                         "as_written_differences": [[float(a), float(b)] for a, b in D],
                         "seconds_per_point": time.perf_counter() - t0}
        for nv, gv in (("naive", "ge"), ("naive-r1", "ge-r1")):
            if nv in rec and gv in rec and rec[nv]["ok"] and rec[gv]["ok"]:
                g = rec[gv]
                rec[f"consistent_{nv}_{gv}"] = list(rc.consistent(rec[nv]["D"], [g["form"], g["l12"], g["l34"], g["u34"], g["l23"]], mu, mu))
        out[name] = rec
    return out


def judge(points, crit, nv, gv):
    P = points
    tmax, rmax = crit["T1_seconds_per_test_max"], crit["T1_checker_seconds_per_point_max"]
    res = {}
    res["G1"] = all(p[gv]["ok"] for p in P.values())
    res["G2"] = all(p[gv]["tests"] <= crit["G2_ge_tests_per_point_max"] for p in P.values())
    res["V1"] = all(p["reread"]["scaled_formulas"] == "C" and p["reread"]["as_written_ok"] for p in P.values())
    res["X1"] = all(all(p[f"consistent_{nv}_{gv}"]) for p in P.values() if f"consistent_{nv}_{gv}" in p)
    res["T1"] = all(p[v]["seconds_per_test"] is not None and p[v]["seconds_per_test"] <= tmax for p in P.values()
                    for v in (nv, gv)) and all(p["reread"]["seconds_per_point"] <= rmax for p in P.values())
    res["N1"] = all(P[n][nv]["ok"] for n in crit["N1_points"] if n in P)
    res["N2"] = all(p[nv]["tests"] <= crit["N2_naive_tests_per_point_max"] for p in P.values())
    res["N3"] = all(not P[n][nv]["ok"] for n in crit["N3_points"] if n in P)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code-commit", default="")
    ap.add_argument("--rehearsal", default="")
    ap.add_argument("--library", default=os.path.join(HERE, "build", "liblobe_kernel.so"))
    args = ap.parse_args()
    with open(os.path.join(HERE, "PLAN_INPUTS.json"), encoding="utf-8") as f:
        raw = json.load(f)
    crit = raw["entrance"]["criteria"]
    families = {"registered": ("naive", "ge"), "amended_r1": ("naive-r1", "ge-r1")}
    if args.rehearsal:
        pts = measure("A", REHEARSAL_POINTS, args.library)
        rec = {"rehearsal": True, "problem": "A", "points": pts,
               "criteria": {k: judge(pts, crit, *f) for k, f in families.items()}}
        with open(args.rehearsal, "w", encoding="utf-8") as f:
            json.dump(rec, f, indent=1)
            f.write("\n")
        print(json.dumps(rec["criteria"]))
        return
    if not args.code_commit:
        sys.exit("give --code-commit SHA (the commit of the code being measured), or --rehearsal OUT.json")
    path = os.path.join(HERE, "ENTRANCE_CHECK.json")
    with open(path, "x", encoding="utf-8") as f:       # measured once: never overwritten
        pts = measure("real", raw["entrance"]["points"], args.library)
        cr = {k: judge(pts, crit, *fam) for k, fam in families.items()}
        stop = crit["stop_if_fails"]
        rec = {"schema": 1, "state": "DIAGNOSTIC_ONLY", "what": "entrance check, measured once",
               "code_commit": args.code_commit, "measured": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
               "inputs_sha256": rc.sha_file(os.path.join(HERE, "PLAN_INPUTS.json")),
               "kernel_sha256": rc.sha_file(args.library),
               "platform": platform.platform(), "python": platform.python_version(),
               "problem": raw["problem"], "points": pts, "criteria": cr,
               "stop_if_fails": stop, "record_only": crit["record_only"],
               "proceed": all(c[k] for c in cr.values() for k in stop)}
        json.dump(rec, f, indent=1)
        f.write("\n")
    print(json.dumps({"criteria": cr, "proceed": rec["proceed"]}))


if __name__ == "__main__":
    main()
