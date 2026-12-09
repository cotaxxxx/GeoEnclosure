#!/usr/bin/env python3
"""Entrance check of the Roche-limit example (PLAN.md, "入口の確認").

Evaluates both versions at the six fixed zero-width points with the real coefficients
(P, Q) = (3, 1), records the enclosures, their widths and the CPU time per evaluation,
and applies the criteria fixed in PLAN_INPUTS.json.  It is run once.  It refuses to run
if its record already exists, and it never overwrites a record.

Usage:
    python3 -B entrance_check.py --code-commit SHA [--record ENTRANCE_CHECK.json]
    python3 -B entrance_check.py --rehearsal --inputs SMOKE_INPUTS_A.json --record NEW_FILE --code-commit none
    python3 -B entrance_check.py --ge0 --code-commit SHA
The second form only tests the mechanics of this script: artificial coefficients, other points.
The third form measures the version ge0 (GeoEnclosure as pre-registered) at the same six points, once, into
ENTRANCE_CHECK_GE0.json.  Its checks Z1-Z4, ZT are recorded only; the record of the first form is not touched.

No box search is done here: every evaluation is at a single point.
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
from run_case import Kernel, Plan, exact_float, sha256_file  # noqa: E402

NAMES = {"naive": ["A1", "A2", "A3", "mu1", "mu2", "N1", "N2", "dN1/db", "dN1/dc", "dN2/db", "dN2/dc",
                   "N2_product_1", "N2_product_2", "mu1_again", "mu2_again", "A1+A2+A3"],
         "ge": ["J13", "J23", "m", "T1", "T2", "Psi", "S", "dPsi/db", "dPsi/dc", "dS/db", "dS/dc",
                "S_product_1", "S_product_2", "m_again", "m_again_2", "unused"]}
NAMES["ge0"] = NAMES["ge"]
LETTER = {"naive": "N", "ge": "G", "ge0": "Z"}
VALID = {0: [0, 1, 2, 3, 4, 5, 13, 14, 15], 1: [6, 7, 8, 11, 12], 2: [9, 10]}   # outputs first valid at each order


def iv(o, i):
    return Fr(o[2 * i]), Fr(o[2 * i + 1])


def mag(a):
    return max(abs(a[0]), abs(a[1]))


def width(a):
    return a[1] - a[0]


def ratio(num, den):
    """num / den as a float for the record; None when den = 0"""
    return float(num / den) if den != 0 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=os.path.join(HERE, "PLAN_INPUTS.json"))
    ap.add_argument("--library", default=os.path.join(HERE, "build", "libroche_kernel.so"))
    ap.add_argument("--record", default="")
    ap.add_argument("--ge0", action="store_true",
                    help="measure only the version ge0 (GeoEnclosure as pre-registered), record only")
    ap.add_argument("--code-commit", required=True)
    ap.add_argument("--rehearsal", action="store_true")
    args = ap.parse_args()
    main_record, ge0_record = os.path.join(HERE, "ENTRANCE_CHECK.json"), os.path.join(HERE, "ENTRANCE_CHECK_GE0.json")
    if not args.record:
        args.record = ge0_record if args.ge0 else main_record
    if os.path.abspath(args.record) == (main_record if args.ge0 else ge0_record):
        sys.exit("refused: wrong record file for this mode")
    if os.path.exists(args.record):
        sys.exit("refused: the entrance check has already been recorded; it is measured once (PLAN.md)")
    plan = Plan(args.inputs)
    if plan.artificial != args.rehearsal:
        sys.exit("refused: the entrance check is for the Roche problem itself; artificial inputs need --rehearsal "
                 "(a test of this script's mechanics at other points) and the Roche problem must not use it")
    if args.rehearsal and os.path.abspath(args.record) in (main_record, ge0_record):
        sys.exit("refused: a rehearsal must not be written to an entrance record")
    ent = plan.raw["entrance"]
    crit = {k: (Fr(v) if isinstance(v, str) else v) for k, v in ent["criteria"].items()}
    reps = int(ent["repetitions"])
    kernel = Kernel(args.library, plan.levels, plan.panels)
    if kernel.env != 15:
        sys.exit(f"floating-point environment check failed (rk_env = {kernel.env}, need 15)")
    kernel.set_problem(plan.pf, plan.qf)
    rec = {"schema": 1, "state": "DIAGNOSTIC_ONLY",
           "what": "REHEARSAL with artificial coefficients (not the entrance check)" if args.rehearsal
           else ("entrance record of the version ge0, measured once, record only (PLAN_ADDENDUM.json)" if args.ge0
                 else "entrance check, measured once"), "rehearsal": bool(args.rehearsal),
           "versions_measured": ["ge0"] if args.ge0 else ["naive", "ge"],
           "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "code_commit": args.code_commit,
           "problem": {"P": str(plan.P), "Q": str(plan.Q)},
           "inputs_sha256": sha256_file(args.inputs), "kernel_library_sha256": sha256_file(args.library),
           "kernel_source_sha256": sha256_file(os.path.join(HERE, "src", "roche_kernel.c")),
           "runner_sha256": sha256_file(os.path.join(HERE, "run_case.py")),
           "script_sha256": sha256_file(os.path.abspath(__file__)),
           "platform": platform.platform(), "machine": platform.machine(), "python": platform.python_version(),
           "repetitions": reps, "criteria": ent["criteria"],
           "scale_convention": "|x| of an interval is its largest absolute value; widths and scales are exact "
                               "rationals of the binary64 endpoints; ratios are printed as decimals",
           "points": {}}
    tkey = "ZT" if args.ge0 else "T1"
    checks = {k: True for k in (("Z1", "Z2", "Z3", "Z4", "ZT") if args.ge0 else
                                ("K1", "K2", "G1", "G2", "G3", "G4", "T1", "N1", "N2", "N3", "N4"))}
    worst = {}

    def note(key, ok, value=None):
        checks[key] = checks[key] and bool(ok)
        if value is not None:
            worst[key] = max(worst.get(key, 0.0), value)

    for name, (bs, cs) in ent["points"].items():
        b, c = exact_float(Fr(bs)), exact_float(Fr(cs))
        prec = {"b": bs, "c": cs, "versions": {}}
        for version in rec["versions_measured"]:
            vrec = {"evaluable": True, "outputs": {}, "cpu_seconds": {}}
            out = None
            for order in (0, 1, 2):
                t0 = time.process_time()
                for _ in range(reps):
                    o = kernel.ev(version, b, b, c, c, order)
                vrec["cpu_seconds"][f"order{order}"] = (time.process_time() - t0) / reps
                if o is None:
                    vrec["evaluable"] = False
                    break
                if out is None:
                    out = [None] * 32
                for i in VALID[order]:
                    out[2 * i], out[2 * i + 1] = o[2 * i], o[2 * i + 1]
            prec["versions"][version] = vrec
            letter = LETTER[version]
            if not vrec["evaluable"]:
                for k in ("1", "2", "3", "4"):
                    note(letter + k, False)
                if version == "naive":
                    note("K1", False)
                    note("K2", False)
                note(tkey, False)
                continue
            for i, label in enumerate(NAMES[version]):
                if label == "unused" or out[2 * i] is None:
                    continue
                a = iv(out, i)
                vrec["outputs"][label] = {"lo": repr(out[2 * i]), "hi": repr(out[2 * i + 1]),
                                          "lo_hex": out[2 * i].hex(), "hi_hex": out[2 * i + 1].hex(),
                                          "width": float(width(a))}
            m = {}
            if version == "naive":
                rel = [ratio(width(iv(out, i)), mag(iv(out, i))) for i in (0, 1, 2)]
                m["K1_A_relative_width"] = rel
                note("K1", all(width(iv(out, i)) <= crit["K1_A_relative_width_max"] * iv(out, i)[0] for i in (0, 1, 2)),
                     max([r for r in rel if r is not None], default=None))
                s = iv(out, 15)
                m["K2_sum_contains_2"] = bool(s[0] <= crit["K2_sum_contains"] <= s[1])
                note("K2", m["K2_sum_contains_2"])
            f1, f2 = iv(out, 5), iv(out, 6)
            scale1 = mag(iv(out, 3)) + mag(iv(out, 4))
            scale2 = mag(iv(out, 11)) + mag(iv(out, 12))
            m["1_F1_sign"] = "+" if f1[0] > 0 else ("-" if f1[1] < 0 else "undecided")
            m["2_F1_width_over_scale"] = ratio(width(f1), scale1)
            m["3_F2_width_over_scale"] = ratio(width(f2), scale2)
            m["F2_sign"] = "+" if f2[0] > 0 else ("-" if f2[1] < 0 else "undecided")
            rows = []
            ok4 = True
            for row in ((7, 8), (9, 10)):
                top = max(mag(iv(out, i)) for i in row)
                for i in row:
                    rows.append(ratio(width(iv(out, i)), top))
                    ok4 = ok4 and width(iv(out, i)) <= crit["G4_jacobian_width_over_row_max"] * top
            m["4_jacobian_width_over_row_max"] = rows
            note(letter + "1", m["1_F1_sign"] != "undecided")
            note(letter + "2", width(f1) <= crit["G2_F1_width_over_scale_max"] * scale1, m["2_F1_width_over_scale"])
            note(letter + "3", width(f2) <= crit["G3_F2_width_over_scale_max"] * scale2, m["3_F2_width_over_scale"])
            note(letter + "4", ok4, max([r for r in rows if r is not None], default=None))
            t1, t2 = vrec["cpu_seconds"]["order1"], vrec["cpu_seconds"]["order2"]
            note(tkey, Fr(t1) <= crit["T1_seconds_order1_max"] and Fr(t2) <= crit["T1_seconds_order2_max"])
            worst[tkey + "_order1_seconds"] = max(worst.get(tkey + "_order1_seconds", 0.0), t1)
            worst[tkey + "_order2_seconds"] = max(worst.get(tkey + "_order2_seconds", 0.0), t2)
            vrec["measures"] = m
        rec["points"][name] = prec
    rec["checks"] = checks
    rec["worst_values"] = worst
    if args.ge0:
        # Z1-Z4, ZT have the forms and thresholds of G1-G4, T1.  They are recorded only: whether the main
        # bundle proceeds was decided by ENTRANCE_CHECK.json (naive and ge) and is not decided again here.
        stop = []
        rec["record_only"] = True
        rec["record_only_failed"] = [k for k in checks if not checks[k]]
    else:
        stop = [k for k in ent["stop_if_fails"] if not checks[k]]
        rec["stop_criteria_failed"] = stop
        rec["record_only_failed"] = [k for k in ent["record_only"] if not checks[k]]
        rec["proceed_to_main_bundle"] = not stop
    rec["ended"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    with open(args.record, "x", encoding="utf-8") as f:
        json.dump(rec, f, indent=2)
        f.write("\n")
    print(json.dumps({k: rec[k] for k in ("checks", "worst_values", "stop_criteria_failed", "record_only_failed",
                                           "proceed_to_main_bundle", "record_only") if k in rec}, indent=2))


if __name__ == "__main__":
    main()
