#!/usr/bin/env python3
"""Entrance check (PLAN.md): ten zero-width points of the lens problem, measured once.

Usage:
    python3 -B entrance_check.py --code-commit SHA            (once; writes ENTRANCE_CHECK.json, never overwrites)
    python3 -B entrance_check.py --rehearsal OUT.json         (artificial problem A at other points; any number of times)

Points, measured quantities and criteria are read from PLAN_INPUTS.json and are not changed here.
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

REHEARSAL_POINTS = {   # artificial problem A, (u, v) = (5/4, 1); not the entrance points
    "R1": {"gamma": "1/4", "y1": "1/8", "y2": "1/4", "eta": "1/8"},
    "R2": {"gamma": "1/4", "y1": "1", "y2": "1/4", "eta": "1/8"},
    "R3": {"gamma": "3/8", "y1": "1/32", "y2": "5/4", "eta": "1/8"},
    "R4": {"gamma": "1/4", "y1": "3/2", "y2": "2", "eta": "1/8"},
    "R5": {"gamma": "1/4", "y1": "0", "y2": "1/2", "eta": "1/8"},
}


def measure(u, v, points, raw, reps, library):
    kernel = rc.Kernel(library)
    assert kernel.env == 15 and kernel.table_ok
    inner = raw["inner"]
    kernel.par[0], kernel.par[1], kernel.par[2] = float(u), float(v), float(Fr(inner["naive"]["x_half_width_R"]))
    kernel.beta, kernel.side_min = float(Fr(inner["beta"])), float(Fr(inner["naive"]["side_min"]))
    kernel.level_max = int(inner["ge"]["level_max"])
    kernel.newton_max = int(inner["naive"]["newton_max_iterations"])
    kernel.halvings_max = int(inner["naive"]["kbox_radius_halvings_max"])
    cap = int(raw["tests_per_parameter_box_max"])
    out = {}
    for name, pt in points.items():
        g, y1, y2 = Fr(pt["gamma"]), Fr(pt["y1"]), Fr(pt["y2"])
        bounds = [float(g), float(g), float(y1), float(y1), float(y2), float(y2)]
        rec = {"gamma": str(g), "y1": str(y1), "y2": str(y2), "table": pt.get("table")}
        # where the point lies, from the definitions (5.1) only
        P = vc.Problem({"problem": {"u": str(u), "v": str(v)},
                        "root_box": {"gamma": [str(g), str(g)], "y1": [str(y1), str(y1)], "y2": [str(y2), str(y2)]},
                        "eta": pt["eta"]})
        cls = P.classify((g, g, y1, y1, y2, y2))
        rec["classification"] = list(cls)
        for version in ("ge", "naive"):
            ok, r = kernel.count(version, bounds, cap)
            t0 = time.process_time()
            for _ in range(reps):
                kernel.count(version, bounds, cap)
            dt = (time.process_time() - t0) / reps
            r = dict(r)
            r["reason"] = rc.REASONS.get(r["reason"]) if not ok else None
            r["seconds_per_point"] = dt
            r["seconds_per_test"] = dt / r["tests"] if r["tests"] else None
            if version == "ge":
                r["deepest_arc_level"] = r.pop("deepest")
            else:
                r["kbox_radii"] = [kb[2] for kb in r["kboxes"]]
                r["kboxes"] = [[x.hex() for x in kb] for kb in r["kboxes"]]
            rec[version] = r
        t0 = time.process_time()
        got = P.count((g, g, y1, y1, y2, y2))
        written = P.written_check((g, y1, y2), got[3]) if got is not None else None
        rec["reread"] = {"counted": got is not None, "N": None if got is None else got[0],
                         "N_Phi": None if got is None else got[1], "N_minus": None if got is None else got[2],
                         "equation_as_written_confirmed": written, "seconds_per_point": time.process_time() - t0}
        out[name] = rec
    return out


def judge(points, crit, with_table):
    res = {}
    ge, nv, rr = ([p[k] for p in points.values()] for k in ("ge", "naive", "reread"))
    tab = [p["table"] for p in points.values()]
    cls_ok = all(p["classification"][0] == "COUNT" and (not with_table or p["classification"][1] == p["table"])
                 for p in points.values())
    res["G1"] = all(g["ok"] and (not with_table or g["N"] == t) for g, t in zip(ge, tab)) and cls_ok
    res["G2"] = all(g["tests"] <= crit["G2_ge_tests_per_point_max"] and
                    g["deepest_arc_level"] <= crit["G2_ge_arc_level_max"] for g in ge)
    res["V1"] = all(r["counted"] and r["N"] == g["N"] and r["equation_as_written_confirmed"] == r["N"]
                    for r, g in zip(rr, ge))
    res["V2"] = all(r["seconds_per_point"] <= float(Fr(crit["V2_checker_seconds_per_point_max"])) for r in rr)
    tmax = float(Fr(crit["T1_seconds_per_test_max"]))
    res["T1"] = all(x["seconds_per_test"] is not None and x["seconds_per_test"] <= tmax for x in ge + nv)
    res["X1"] = all(g["N"] == n["N"] for g, n in zip(ge, nv) if g["ok"] and n["ok"])
    res["N1"] = all(n["ok"] and (not with_table or n["N"] == t) for n, t in zip(nv, tab))
    res["N2"] = all(n["tests"] <= crit["N2_naive_tests_per_point_max"] for n in nv)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code-commit", default="")
    ap.add_argument("--rehearsal", default="")
    ap.add_argument("--library", default=os.path.join(HERE, "build", "liblens_kernel.so"))
    args = ap.parse_args()
    with open(os.path.join(HERE, "PLAN_INPUTS.json"), encoding="utf-8") as f:
        raw = json.load(f)
    ent = raw["entrance"]
    if args.rehearsal:
        a = raw["artificial"]["A"]
        pts = measure(Fr(a["u"]), Fr(a["v"]), REHEARSAL_POINTS, raw, 3, args.library)
        rec = {"rehearsal": True, "problem": {"u": a["u"], "v": a["v"]}, "points": pts,
               "criteria": judge(pts, ent["criteria"], False)}
        with open(args.rehearsal, "w", encoding="utf-8") as f:
            json.dump(rec, f, indent=1)
            f.write("\n")
        print(json.dumps(rec["criteria"]))
        return
    if not args.code_commit:
        sys.exit("give --code-commit SHA (the commit of the code being measured), or --rehearsal OUT.json")
    path = os.path.join(HERE, "ENTRANCE_CHECK.json")
    with open(path, "x", encoding="utf-8") as f:       # measured once: never overwritten
        pts = measure(Fr(raw["problem"]["u"]), Fr(raw["problem"]["v"]), ent["points"], raw,
                      int(ent["repetitions"]), args.library)
        crit = judge(pts, ent["criteria"], True)
        rec = {"schema": 1, "state": "DIAGNOSTIC_ONLY", "what": "entrance check, measured once",
               "code_commit": args.code_commit, "measured": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
               "inputs_sha256": rc.sha256_file(os.path.join(HERE, "PLAN_INPUTS.json")),
               "kernel_sha256": rc.sha256_file(args.library),
               "platform": platform.platform(), "python": platform.python_version(),
               "problem": raw["problem"], "points": pts, "criteria": crit,
               "stop_if_fails": ent["stop_if_fails"], "record_only": ent["record_only"],
               "proceed": all(crit[k] for k in ent["stop_if_fails"])}
        json.dump(rec, f, indent=1)
        f.write("\n")
    print(json.dumps({"criteria": crit, "proceed": rec["proceed"]}))


if __name__ == "__main__":
    main()
