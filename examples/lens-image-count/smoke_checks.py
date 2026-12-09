#!/usr/bin/env python3
"""Smoke checks on artificial inputs only (PLAN.md).  Nothing here evaluates the lens problem (u, v) = (1, 1),
except to see that the runner refuses it.

Usage:  python3 -B smoke_checks.py [--record FILE] [--jobs N]
The record goes to build/SMOKE_RECORD.local.json by default; it is compared with the committed SMOKE_RECORD.json
(names and outcomes of the checks; times are not compared).
"""
import argparse
import ctypes
import gzip
import hashlib
import json
import math
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_case as rc                    # noqa: E402
import verify_certificate as vc          # noqa: E402

LIB = os.path.join(HERE, "build", "liblens_kernel.so")
CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("ok   " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)


def ledger_content_sha(path):
    with gzip.open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def run(args, **kw):
    return subprocess.run([sys.executable, "-B", os.path.join(HERE, "run_case.py")] + args,
                          capture_output=True, text=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", default=os.path.join(HERE, "build", "SMOKE_RECORD.local.json"))
    ap.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    args = ap.parse_args()
    rnd = random.Random(20261210)
    k = rc.Kernel(LIB)
    lib = k.lib
    check("floating-point environment (lk_env = 15)", k.env == 15, str(k.env))
    check("trigonometric table built", k.table_ok)

    # 1. interval operations contain the exact rational results
    dp = ctypes.c_double * 2
    lib.lk_op.restype = ctypes.c_int
    bad = 0
    for _ in range(4000):
        a = sorted(rnd.uniform(-3, 3) for _ in range(2))
        b = sorted(rnd.uniform(-3, 3) for _ in range(2))
        for op in range(5):
            out = dp()
            if not lib.lk_op(op, dp(*a), dp(*b), out):
                continue
            A, B = [Fr(x) for x in a], [Fr(x) for x in b]
            if op == 0:
                ex = [A[0] + B[0], A[1] + B[1]]
            elif op == 1:
                ex = [A[0] - B[1], A[1] - B[0]]
            elif op == 2:
                pr = [x * y for x in A for y in B]
                ex = [min(pr), max(pr)]
            elif op == 3:
                pr = [x / y for x in A for y in B]
                ex = [min(pr), max(pr)]
            else:
                pr = [A[0] ** 2, A[1] ** 2]
                ex = [Fr(0) if A[0] <= 0 <= A[1] else min(pr), max(pr)]
            if not (Fr(out[0]) <= ex[0] and ex[1] <= Fr(out[1])) or (op < 4 and not (out[0] < out[1])):
                bad += 1
    check("interval + - * / sqr contain the exact results (4000 random cases each)", bad == 0, str(bad))
    bad = 0
    for _ in range(2000):
        a = sorted(rnd.uniform(0.01, 9) for _ in range(2))
        out = dp()
        lib.lk_op(5, dp(*a), dp(0, 0), out)
        if not (Fr(out[0]) ** 2 <= Fr(a[0]) and Fr(a[1]) <= Fr(out[1]) ** 2):
            bad += 1
    check("interval sqrt contains the exact result", bad == 0, str(bad))

    # 2. the table: c^2 + s^2 contains 1, and it meets the re-reader's own table and the library sine/cosine
    out4 = (ctypes.c_double * 4)()
    bad = far = 0
    wmax = 0.0
    for kk in list(range(0, 65537, 257)) + [1, 16383, 16384, 16385, 32768, 49152, 65535]:
        lib.lk_table(kk, out4)
        c, s = (Fr(out4[0]), Fr(out4[1])), (Fr(out4[2]), Fr(out4[3]))
        lo = (0 if c[0] <= 0 <= c[1] else min(c[0] ** 2, c[1] ** 2)) + (0 if s[0] <= 0 <= s[1] else min(s[0] ** 2, s[1] ** 2))
        hi = max(c[0] ** 2, c[1] ** 2) + max(s[0] ** 2, s[1] ** 2)
        C, S = vc.trig_point(kk * 16)
        if not (lo <= 1 <= hi) or c[1] * vc.ONE < C[0] or C[1] < c[0] * vc.ONE or s[1] * vc.ONE < S[0] or S[1] < s[0] * vc.ONE:
            bad += 1
        wmax = max(wmax, out4[1] - out4[0], out4[3] - out4[2])
        ang = 2 * math.pi * kk / 65536
        if abs(out4[0] - math.cos(ang)) > 1e-12 or abs(out4[2] - math.sin(ang)) > 1e-12:
            far += 1
    check("kernel table: c^2 + s^2 contains 1 and meets the re-reader's table", bad == 0, str(bad))
    check("kernel table is near the library values (sanity, not rigorous)", far == 0 and wmax < 1e-13, f"width {wmax:.1e}")

    # 3. classification: runner and re-reader agree on random boxes of the artificial problems; known points
    disagree = 0
    kinds = {}
    for case in ("A", "B", "TA"):
        plan = rc.Plan(os.path.join(HERE, "PLAN_INPUTS.json"), case)
        P = vc.Problem({"problem": {"u": str(plan.u), "v": str(plan.v)},
                        "root_box": {d: [str(plan.lo[j]), str(plan.hi[j])] for j, d in enumerate(rc.DIRS)},
                        "eta": str(plan.eta)})
        for _ in range(400):
            box = [0] * 6
            depth = rnd.randint(0, 18)
            for _ in range(depth):
                j = plan.split_direction(tuple(box))
                box[2 * j] += 1
                box[2 * j + 1] = 2 * box[2 * j + 1] + rnd.randint(0, 1)
            box = tuple(box)
            a = plan.classify(box)
            b = P.classify(P.bounds(box))
            kinds[a[0]] = kinds.get(a[0], 0) + 1
            same = a[0] == b[0] and (a[0] != "COUNT" or rc.TABLE[(a[1], a[2])] == b[1]) and (a[0] != "BAND" or a[1] == b[1])
            disagree += not same
            if plan.parent(box) != P.parent(box) or not P.valid(box):
                disagree += 1
    check("box classification: runner and re-reader agree (1200 random boxes)", disagree == 0, json.dumps(kinds))
    planA = rc.Plan(os.path.join(HERE, "PLAN_INPUTS.json"), "A")
    g = Fr(1, 4)
    kap = (planA.u - planA.v) + (planA.u + planA.v) * g
    tip1, tip2 = kap / (1 + g), kap / (1 - g)
    ok = (planA.lamA_cmp(g, tip1, Fr(0), Fr(1)) == 0 and planA.lamA_cmp(g, Fr(0), tip2, Fr(1)) == 0
          and planA.lamA_cmp(g, tip1 * Fr(27, 125), tip2 * Fr(64, 125), Fr(1)) == 0     # (3/5)^2 + (4/5)^2 = 1
          and planA.lamA_cmp(g, tip1 * Fr(27, 125), tip2 * Fr(63, 125), Fr(1)) < 0
          and planA.lamA_cmp(g, tip1 * Fr(27, 125), tip2 * Fr(65, 125), Fr(1)) > 0
          and planA.lamA_cmp(g, tip1 / 2, Fr(0), Fr(1)) < 0 and planA.lamA_cmp(g, tip1 * 2, Fr(0), Fr(1)) > 0
          and planA.lamC_cmp(planA.u * Fr(3, 5), planA.v * Fr(4, 5), Fr(1)) == 0)
    check("classification at known points (cusp tips, a point of the astroid, a point of the cut)", ok)

    # 4. Lemma E as an identity in floating point (artificial coefficients)
    worst = 0.0
    for _ in range(2000):
        u, v, gm = 1.25, 1.0, rnd.uniform(0.13, 0.37)
        chi, r = rnd.uniform(0, 2 * math.pi), rnd.uniform(0.05, 6)
        c, s = math.cos(chi), math.sin(chi)
        y1, y2 = ((1 - gm) * r - u) * c, ((1 + gm) * r - v) * s
        kp = (1 + gm) * u - (1 - gm) * v
        phi = kp * s * c + (1 + gm) * y1 * s - (1 - gm) * y2 * c
        rho = u * c * c + v * s * s + y1 * c + y2 * s
        worst = max(worst, abs(phi), abs(rho - r * ((1 - gm) * c * c + (1 + gm) * s * s)))
    check("Lemma E as a floating-point identity (2000 random images of the artificial problem)", worst < 1e-12, f"{worst:.1e}")

    # 5. an exactly solvable point (artificial A, on the y1 axis): images on the x1 axis at (y1 +- u)/p
    k.set_problem(planA)
    g, y1 = 0.25, 0.25
    okg, rg = k.count("ge", [g, g, y1, y1, 0.0, 0.0], 16384)
    okn, rn = k.count("naive", [g, g, y1, y1, 0.0, 0.0], 16384)
    exact = [((y1 + 1.25) / 0.75, 0.0), ((y1 - 1.25) / 0.75, 0.0)]
    inside = all(any(abs(e[0] - kb[0]) < kb[2] and abs(e[1] - kb[1]) < kb[2] for kb in rn["kboxes"]) for e in exact)
    runs0 = any(a > b or a == 0 for a, b, _ in rg["runs"]) and any(a <= 32768 <= b for a, b, _ in rg["runs"])
    check("exact images on the axis lie in the K boxes (naive) and in the root runs at angles 0 and pi (ge)",
          okg and okn and inside and runs0 and rg["N"] == rn["N"] == 4, f"N ge {rg['N']} naive {rn['N']}")

    # 6. the two inner searches agree on random small boxes of the artificial problems (where both succeed)
    both = differ = 0
    for case in ("A", "B"):
        plan = rc.Plan(os.path.join(HERE, "PLAN_INPUTS.json"), case)
        k.set_problem(plan)
        for _ in range(150):
            g0 = rnd.uniform(float(plan.lo[0]), float(plan.hi[0]) - 1e-3)
            a0 = rnd.uniform(0, float(plan.hi[1]) - 1e-3)
            b0 = rnd.uniform(0, float(plan.hi[2]) - 1e-3)
            w = 2.0 ** -11
            bounds = [g0, g0 + w / 8, a0, a0 + w, b0, b0 + w]
            o1, r1 = k.count("ge", bounds, 16384)
            o2, r2 = k.count("naive", bounds, 16384)
            if o1 and o2:
                both += 1
                differ += r1["N"] != r2["N"]
    check("ge and naive give the same count on random small boxes (artificial A, B)", differ == 0 and both > 100,
          f"{both} boxes read by both")

    # 7. small runs, re-reading, reruns, tampering, interrupt, refusals
    work = tempfile.mkdtemp(prefix="lens_smoke_")
    try:
        d1, d2 = os.path.join(work, "r1"), os.path.join(work, "r2")
        p1 = run(["--case", "A", "--budget", "65536", d1])
        p2 = run(["--case", "A", "--budget", "65536", d2])
        check("small run on artificial A (budget 65536) ends", p1.returncode == 0 and p2.returncode == 0, p1.stderr[-200:])
        res = json.load(open(os.path.join(d1, "RESULT.json")))
        st = {v: r["status"] for v, r in res["versions"].items()}
        check("small budget gives BUDGET for both versions", st == {"naive": "BUDGET", "ge": "BUDGET"}, json.dumps(st))
        same = all(ledger_content_sha(os.path.join(d1, f"LEDGER_A_{v}.jsonl.gz")) ==
                   ledger_content_sha(os.path.join(d2, f"LEDGER_A_{v}.jsonl.gz")) for v in ("naive", "ge"))
        check("rerun gives the same ledger content (uncompressed)", same)
        ver = subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "verify_certificate.py"),
                              "--jobs", str(args.jobs), d1], capture_output=True, text=True)
        ind = json.load(open(os.path.join(d1, "INDEPENDENT_CHECK.json")))
        check("independent re-reading agrees with the small run", ver.returncode == 0 and ind["verdict"] == "AGREES",
              ind["verdict"])
        # tampering: change one count in the ge ledger
        d3 = os.path.join(work, "r3")
        shutil.copytree(d1, d3)
        lp = os.path.join(d3, "LEDGER_A_ge.jsonl.gz")
        rows = [json.loads(x) for x in gzip.open(lp, "rt")]
        for row in rows:
            if row[6] == "D":
                row[7] = row[7] % 4 + 1
                break
        with rc.ledger_writer(lp) as f:
            for row in rows:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
        ver = subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "verify_certificate.py"), d3],
                             capture_output=True, text=True)
        ind = json.load(open(os.path.join(d3, "INDEPENDENT_CHECK.json")))
        check("re-reading notices a changed count", ver.returncode != 0 and ind["verdict"] != "AGREES", ind["verdict"])
        # tampering: drop a leaf
        d4 = os.path.join(work, "r4")
        shutil.copytree(d1, d4)
        lp = os.path.join(d4, "LEDGER_A_naive.jsonl.gz")
        rows = [x for x in gzip.open(lp, "rt")]
        with rc.ledger_writer(lp) as f:
            for x in rows[:-1]:
                f.write(x)
        ver = subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "verify_certificate.py"), d4],
                             capture_output=True, text=True)
        ind = json.load(open(os.path.join(d4, "INDEPENDENT_CHECK.json")))
        check("re-reading notices a missing leaf", ver.returncode != 0 and ind["verdict"] == "INCONSISTENT", ind["verdict"])
        # a covered run of the ge version
        d5 = os.path.join(work, "r5")
        p5 = run(["--case", "A", "--budget", "1048576", "--versions", "ge", d5])
        res5 = json.load(open(os.path.join(d5, "RESULT.json")))
        ver = subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "verify_certificate.py"),
                              "--jobs", str(args.jobs), d5], capture_output=True, text=True)
        ind5 = json.load(open(os.path.join(d5, "INDEPENDENT_CHECK.json")))
        r5 = res5["versions"]["ge"]
        check("ge covers artificial A within 2^20 tests and the re-reading agrees",
              p5.returncode == 0 and r5["status"] == "COVERED" and ind5["verdict"] == "AGREES",
              f"{r5['status']}, {r5['tests']} tests, {r5['leaves']['DEC']} DEC leaves; re-reading {ind5['verdict']}")
        check("the covered run shows all four counts", set(r5["dec_leaves_by_N"]) == {"1", "2", "3", "4"},
              json.dumps(r5["dec_leaves_by_N"]))
        # interrupt, started the way the research-PC procedure starts it
        d6 = os.path.join(work, "r6")
        proc = subprocess.Popen(["env", "--default-signal=INT", sys.executable, "-B", os.path.join(HERE, "run_case.py"),
                                 "--case", "B", "--budget", "16777216", d6], stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        time.sleep(4)
        proc.send_signal(signal.SIGINT)
        try:
            proc.wait(timeout=60)
            res6 = json.load(open(os.path.join(d6, "RESULT.json")))
            st6 = [r["status"] for r in res6["versions"].values()]
        except subprocess.TimeoutExpired:
            proc.kill()
            st6 = ["did not stop"]
        check("SIGINT gives PARTIAL with a complete ledger", st6 and all(s == "PARTIAL" for s in st6), json.dumps(st6))
        # refusals
        p = run(["--case", "M", os.path.join(work, "m")])
        check("the lens problem is refused without --judge-execution", p.returncode != 0 and "refused" in p.stderr)
        p = run(["--case", "T", "--budget", "1000", "--judge-execution", "X", os.path.join(work, "t")])
        check("a changed budget is refused for the lens problem", p.returncode != 0 and "refused" in p.stderr)
        check("no output was written for the refused runs",
              not os.path.exists(os.path.join(work, "m")) and not os.path.exists(os.path.join(work, "t")))
    finally:
        shutil.rmtree(work, ignore_errors=True)

    record = {"schema": 1, "state": "DIAGNOSTIC_ONLY", "checks": CHECKS,
              "passed": sum(c["ok"] for c in CHECKS), "total": len(CHECKS)}
    os.makedirs(os.path.dirname(os.path.abspath(args.record)), exist_ok=True)
    with open(args.record, "w", encoding="utf-8") as f:
        json.dump(record, f, indent=1)
        f.write("\n")
    committed = os.path.join(HERE, "SMOKE_RECORD.json")
    if os.path.isfile(committed) and os.path.abspath(args.record) != committed:
        old = json.load(open(committed))
        same = [(c["name"], c["ok"]) for c in old["checks"]] == [(c["name"], c["ok"]) for c in CHECKS]
        print("same outcomes as the committed SMOKE_RECORD.json" if same else "DIFFERENT from the committed SMOKE_RECORD.json")
    print(f"{record['passed']} / {record['total']} checks ok")
    sys.exit(0 if record["passed"] == record["total"] else 1)


if __name__ == "__main__":
    main()
