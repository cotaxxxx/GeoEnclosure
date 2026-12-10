#!/usr/bin/env python3
"""Entrance check (PLAN.md section 10): one level-12 cell per point, no bisection.

  python3 -B entrance_check.py --rehearsal A OUT.json     (artificial problem; a is scaled to its range)
  python3 -B entrance_check.py --real ENTRANCE_CHECK.json (the real problem, once; the file is never overwritten)
"""
import json
import os
import sys
import time
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_case as rc                    # noqa: E402
import verify_certificate as vc          # noqa: E402


def cell(plan, dim, x, level):
    lo, hi = plan.root[dim]
    j = int((x - lo) / ((hi - lo) / (1 << level)))
    return (level, min(max(j, 0), (1 << level) - 1))


def timed(fn, repeat=200):
    r = fn()
    t0 = time.perf_counter()
    for _ in range(repeat):
        fn()
    return r, (time.perf_counter() - t0) / repeat


def main():
    mode, out = sys.argv[1], sys.argv[-1]
    inputs = os.path.join(HERE, "PLAN_INPUTS.json")
    if mode == "--real":
        problem, scale = "real", Fr(1)
    elif mode == "--rehearsal":
        problem = sys.argv[2]
    else:
        sys.exit(__doc__)
    plan = rc.Plan(inputs, problem)
    real = rc.Plan(inputs, "real")
    scale = plan.root[0][1] / real.root[0][1]
    kernel = rc.Kernel(os.path.join(HERE, "build", "libshadow_kernel.so"))
    assert kernel.env == 15
    vc.setup(inputs, problem)
    ent = plan.raw["entrance"]
    level = ent["column_levels"]
    points = {}
    for name, p in ent["points"].items():
        a, al, be = Fr(p["a"]) * scale, Fr(p["alpha"]), Fr(p["beta"])
        box = (cell(plan, 0, a, level), cell(plan, 1, al, level), cell(plan, 2, be, level))
        fb = [tuple(float(x) for x in plan.bounds(i, *box[i])) for i in range(3)]
        Xq = plan.bounds(0, *box[0]) + plan.bounds(1, *box[1])
        g, tg = timed(lambda: kernel.ge(plan, fb[0], fb[1]))
        col = rc.close_column(plan, g) if g["returned"] else None
        n, tn = timed(lambda: kernel.naive(plan, fb[0], fb[1], fb[2], plan.box_cap))
        rec = {"note": p["note"], "point": [str(a), str(al), str(be)], "cell": [list(c) for c in box],
               "ge": {"returned": g["returned"], "tests": g["tests"], "L": g["L"], "U": g["U"],
                      "witness": g["witness"], "r_plus": g["r_plus"], "s": g["s"], "bracket": g["bracket"],
                      "column_closed": col is not None, "leaves": col,
                      "seconds_per_call": tg, "microseconds_per_test": 1e6 * tg / max(g["tests"], 1)},
               "naive": {"kind": n["kind"], "reason": n["reason"], "tests": n["tests"], "roots": n["roots"],
                         "side": n["side"], "eta": n["eta"], "mismatch": n["mismatch"],
                         "seconds_per_call": tn, "microseconds_per_test": 1e6 * tn / max(n["tests"], 1)}}
        # re-reading of the leaves that were written
        rr = {}
        if col is not None:
            leaves = [(k, Fr(b1) ** 2, Fr(b2) ** 2, Fr(g["witness"]) if g["witness"] else None) for k, b1, b2 in col]
            t0 = time.perf_counter()
            res, _ = vc.check_group((Xq, leaves))
            rr["ge"] = {"results": [list(x) for x in res], "seconds": time.perf_counter() - t0}
        if n["kind"] is not None:
            b1, b2 = plan.bounds(2, *box[2])
            t0 = time.perf_counter()
            res, _ = vc.check_group((Xq, [(n["kind"], b1 * b1, b2 * b2, Fr(n["witness"]) if n["witness"] else None)]))
            rr["naive"] = {"results": [list(x) for x in res], "seconds": time.perf_counter() - t0}
        rec["re_reading"] = rr
        # the two versions at the same cell
        clash = False
        if col is not None and n["kind"] in ("I", "O"):
            b1, b2 = plan.bounds(2, *box[2])
            for k, c1, c2 in col:
                if (n["kind"] == "I" and k == "O" and b2 > Fr(c1)) or (n["kind"] == "O" and k == "I" and b1 < Fr(c2)):
                    clash = True
        rec["versions_clash"] = clash
        points[name] = rec
    names = list(points)
    tmax = ent["time_per_test_max_microseconds"]
    crit = {
        "G1_ge_returns_everywhere": all(points[k]["ge"]["returned"] for k in names),
        "V1_re_reading_reads_all_written_leaves": all(x[1] == "read" for k in names
                                                      for part in points[k]["re_reading"].values()
                                                      for x in part["results"]),
        "X1_versions_do_not_clash": not any(points[k]["versions_clash"] for k in names),
        "T1_time_per_test": all(points[k][v]["microseconds_per_test"] <= tmax for k in names for v in ("ge", "naive")),
        "N1_naive_reads_E2_E3_E5": all(points[k]["naive"]["kind"] in ("I", "O") for k in ("E2", "E3", "E5")),
        "N2_naive_does_not_read_E1_E4": all(points[k]["naive"]["kind"] is None for k in ("E1", "E4")),
        "N3_ge_closes_every_column": all(points[k]["ge"]["column_closed"] for k in names),
    }
    stop = ["G1_ge_returns_everywhere", "V1_re_reading_reads_all_written_leaves", "X1_versions_do_not_clash",
            "T1_time_per_test"]
    data = {"schema": 1, "state": "DIAGNOSTIC_ONLY", "problem": problem, "q": str(plan.q), "a_scale": str(scale),
            "level": level, "criteria": crit, "stop_criteria": stop, "stop_criteria_all_true": all(crit[k] for k in stop),
            "points": points, "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "sha256sums_sha256": rc.sha_file(os.path.join(HERE, "SHA256SUMS.txt"))
            if os.path.isfile(os.path.join(HERE, "SHA256SUMS.txt")) else None,
            "library_sha256": rc.sha_file(os.path.join(HERE, "build", "libshadow_kernel.so"))}
    with open(out, "x", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
        f.write("\n")
    print(json.dumps(crit, indent=1))
    for k in names:
        p = points[k]
        print(k, "ge:", p["ge"]["column_closed"], p["ge"]["tests"], [x[0] for x in (p["ge"]["leaves"] or [])],
              "| naive:", p["naive"]["kind"], p["naive"]["reason"], p["naive"]["tests"],
              "| re-read:", {v: [x[1] for x in part["results"]] for v, part in p["re_reading"].items()})


if __name__ == "__main__":
    main()
