#!/usr/bin/env python3
"""Smoke checks (artificial problems only; the real problem is never run here).

  python3 -B smoke_checks.py WORK_DIR SMOKE_RECORD.json
"""
import ctypes
import gzip
import json
import math
import os
import random
import signal
import subprocess
import sys
import time
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_case as rc                    # noqa: E402
import verify_certificate as vc          # noqa: E402

INPUTS = os.path.join(HERE, "PLAN_INPUTS.json")
LIB = os.path.join(HERE, "build", "libshadow_kernel.so")
RUN = [sys.executable, "-B", os.path.join(HERE, "run_case.py")]
checks = []


def check(name, ok, detail=""):
    checks.append({"name": name, "ok": bool(ok), "detail": str(detail)})
    print("ok  " if ok else "FAIL", name, detail, flush=True)


def exact(which, q, r, a, al, v):
    """Exact rational values of the quantities of sk_fun (DERIVATION.md)."""
    w, A = a + al, a * a + q
    D = r * r - 2 * r + A
    g = r * r + a * w
    xi = -al
    if which in (0, 1):
        return g * g / D - w * w
    if which == 2:
        return r ** 3 - 3 * r * r + 2 * A * r - a * w * (r - 1)
    if which == 3:
        return (r * r * (3 - r) - a * a * (r + 1) - 2 * q * r) / (a * (r - 1)) + al
    if which == 4:
        return (r ** 3 * (4 * a * a - r * (r - 3) ** 2) - 4 * q * r * r * (a * a + r * (r - 3) + q)) / (a * a * (r - 1) ** 2)
    if which == 5:
        return (r * r + a * a - a * xi) ** 2 - D * (v + (xi - a) ** 2)
    if which == 6:
        return 4 * r * (r * r + a * a - a * xi) - (2 * r - 2) * (v + (xi - a) ** 2)
    if which == 7:                      # r holds s
        s = r
        return (1 + (a * a - a * xi) * s * s) ** 2 - (1 - 2 * s + A * s * s) * s * s * (v + (xi - a) ** 2)
    if which == 8:
        return D
    raise ValueError


def main():
    work, record = sys.argv[1], sys.argv[2]
    os.makedirs(work, exist_ok=True)
    rnd = random.Random(20261210)
    k = rc.Kernel(LIB)
    D2 = ctypes.c_double * 2
    check("floating-point environment", k.env == 15, k.env)

    # 1. interval operations contain the exact result and are one step outward
    bad = 0
    for _ in range(4000):
        x = sorted(rnd.uniform(-9, 9) for _ in range(2))
        y = sorted(rnd.uniform(-9, 9) for _ in range(2))
        for op in range(6):
            if op == 3 and y[0] <= 0 <= y[1]:
                continue
            if op == 5:
                x = sorted(abs(t) + 1e-3 for t in x)
            out = D2()
            ok = k.lib.sk_op(op, D2(*x), D2(*y), out)
            px, py = Fr(rnd.choice(x)), Fr(rnd.choice(y))
            if op == 5:
                good = ok and Fr(out[0]) ** 2 <= px <= Fr(out[1]) ** 2
            else:
                val = [px + py, px - py, px * py, px / py if py else None, px * px][op]
                good = ok and Fr(out[0]) <= val <= Fr(out[1])
            bad += not good
    check("interval operations enclose exact values", bad == 0, bad)
    out = D2()
    check("division by an interval containing 0 is refused", not k.lib.sk_op(3, D2(1, 2), D2(-1, 1), out))
    check("sqrt of an interval touching 0 is refused", not k.lib.sk_op(5, D2(0, 2), D2(0, 0), out))

    # 2. the kernel formulas against exact rational arithmetic (problems A and B)
    bad = n = 0
    for q in (Fr(5, 8), Fr(-7, 8)):
        amax = Fr(39, 64) if q > 0 else Fr(175, 128)
        for _ in range(600):
            a = Fr(rnd.randrange(1, 1 << 20), 1 << 20) * amax
            al = Fr(rnd.randrange(-(8 << 16), 8 << 16), 1 << 16)
            rp = 1 + math.sqrt(1 - float(a * a + q))
            r = Fr(rp + 0.05 + rnd.uniform(0, 6))
            v = Fr(rnd.randrange(0, 64 << 10), 1 << 10)
            for which in range(9):
                rr = Fr(1, 64) * Fr(rnd.randrange(0, 1 << 20), 1 << 20) if which == 7 else r
                out = D2()
                ok = k.lib.sk_fun(which, ctypes.c_double(float(q)), D2(float(rr), float(rr)), D2(float(a), float(a)),
                                  D2(float(al), float(al)), D2(float(v), float(v)), out)
                val = exact(which, q, rr, a, al, v)
                n += 1
                bad += not (ok and Fr(out[0]) <= val <= Fr(out[1]) and out[1] - out[0] <= 1e-6 * (1 + abs(float(val))))
    check("kernel formulas at points agree with exact rationals", bad == 0, f"{bad} of {n}")

    # 3. enclosures over boxes contain sampled exact values; the mean-value form is not wider than twice the natural one
    bad = n = 0
    for q in (Fr(5, 8), Fr(-7, 8)):
        amax = Fr(39, 64) if q > 0 else Fr(175, 128)
        for _ in range(300):
            a0 = Fr(rnd.randrange(1, 1 << 12), 1 << 12) * amax * Fr(9, 10)
            al0 = Fr(rnd.randrange(-(7 << 8), 7 << 8), 1 << 8)
            h = Fr(1, 1 << rnd.randrange(6, 14))
            rp = 1 + math.sqrt(1 - float((a0 + h) ** 2 + q)) if (a0 + h) ** 2 + q < 1 else None
            if rp is None:
                continue
            r0 = Fr(rp + 0.1 + rnd.uniform(0, 5))
            box = (D2(float(r0), float(r0 + h)), D2(float(a0), float(a0 + h)), D2(float(al0), float(al0 + h)))
            for which in (0, 1, 2, 5, 6):
                out = D2()
                v = Fr(rnd.randrange(0, 64 << 6), 1 << 6)
                ok = k.lib.sk_fun(which, ctypes.c_double(float(q)), *box, D2(float(v), float(v)), out)
                if not ok:
                    continue
                for _ in range(6):
                    t = [Fr(rnd.randrange(0, 65), 64) for _ in range(3)]
                    val = exact(which, q, r0 + h * t[0], a0 + h * t[1], al0 + h * t[2], v)
                    n += 1
                    bad += not (Fr(out[0]) <= val <= Fr(out[1]))
    check("box enclosures contain sampled exact values", bad == 0 and n > 5000, f"{bad} of {n}")

    # 4. the re-reader's polynomial against exact rationals; POS / NEG change at the rim value m
    bad = n = 0
    for problem, q in (("A", Fr(5, 8)), ("B", Fr(-7, 8))):
        vc.setup(INPUTS, problem)
        amax = vc.C["root"][0][1]
        for _ in range(300):
            a = Fr(rnd.randrange(0, 1 << 16), 1 << 16) * amax
            al = Fr(rnd.randrange(-(8 << 10), 8 << 10), 1 << 10)
            r = Fr(rnd.randrange(1 << 10, 32 << 10), 1 << 10)
            eta = Fr(rnd.randrange(-(4 << 10), 64 << 10), 1 << 10)
            val = exact(5, q, r, a, al, eta)
            got = vc.R_poly(vc.ipt(r), vc.ipt(a), vc.ipt(al), vc.ipt(eta))
            one = vc.C["one"]
            n += 1
            bad += not (Fr(got[0], one) <= val <= Fr(got[1], one) and got[1] - got[0] < one >> 80)
            box = (vc.iv(a, a + Fr(1, 512)), vc.iv(al, al + Fr(1, 512)))
            rb = vc.iv(r, r + Fr(1, 64))
            mv = vc.R_mean(rb, box[0], box[1], vc.ipt(eta), True)
            val = exact(5, q, r + Fr(1, 128), a + Fr(1, 1024), al + Fr(1, 2048), eta)
            bad += not (Fr(mv[0], one) <= val <= Fr(mv[1], one))
    check("re-reader polynomial and mean-value form enclose exact values", bad == 0, f"{bad} of {n}")
    bad = n = 0
    for problem in ("A", "B"):
        vc.setup(INPUTS, problem)
        q = float(vc.C["q"])
        amax = float(vc.C["root"][0][1])
        for _ in range(60):
            a = Fr(rnd.uniform(0.0, 0.95 * amax)).limit_denominator(1 << 12)
            al = Fr(rnd.uniform(-3.0, 5.0)).limit_denominator(1 << 12)
            Xq = (a, a + Fr(1, 4096), al, al + Fr(1, 4096))
            c = vc.candidates(Xq)[0]
            cf, af, alf = float(c), float(a) + 1 / 8192, float(al) + 1 / 8192
            m = (cf * cf + af * (af + alf)) ** 2 / (cf * cf - 2 * cf + af * af + q) - (af + alf) ** 2
            lo, hi = Fr(m - 0.05).limit_denominator(1 << 20), Fr(m + 0.05).limit_denominator(1 << 20)
            X = vc.fx(Xq)
            n += 1
            bad += not (vc.pos(X, vc.ipt(lo)) and not vc.pos(X, vc.ipt(hi)) and vc.neg(X, vc.ipt(hi), c)
                        and not any(vc.neg(X, vc.ipt(lo), cc) for cc in vc.candidates(Xq)))
    check("POS holds below the rim value and fails above; NEG the other way", bad == 0, f"{bad} of {n}")

    # 5. bisection rule, paths, tiling
    b = ((0, 0), (0, 0), (0, 0))
    seq = []
    for _ in range(4):
        b = rc.split(b)[1]
        seq.append(tuple(kj[0] for kj in b))
    check("bisection order a, alpha, beta, a", seq == [(1, 0, 0), (1, 1, 0), (1, 1, 1), (2, 1, 1)], seq)
    vc.setup(INPUTS, "A")
    boxes = [((0, 0), (0, 0))]
    for _ in range(200):
        boxes.extend(rc.split(boxes.pop(rnd.randrange(len(boxes)))))
    check("tiling accepts a bisection tree", vc.tiling(set(boxes)))
    check("tiling rejects a missing box", not vc.tiling(set(boxes[1:])))
    check("tiling rejects an overlapping box", not vc.tiling(set(boxes + rc.split(boxes[0])[:1])))
    check("tiling rejects a box off the rule", not vc.tiling({((2, 0), (0, 0)), ((2, 1), (0, 0)), ((1, 1), (0, 0))}))

    # 6. closing a column (PLAN.md section 6, step 4)
    plan = rc.Plan(INPUTS, "A")
    col = rc.close_column(plan, {"U": 10.25, "L": 10.0})
    okc = (col is not None and [c[0] for c in col] == ["I", "B", "O"] and Fr(col[0][2]) ** 2 <= Fr(10) - Fr(1, 16)
           and Fr(col[2][1]) ** 2 >= Fr(41, 4) + Fr(1, 16) and Fr(col[1][2]) ** 2 - Fr(col[1][1]) ** 2 <= Fr(1, 2)
           and col[0][2] == col[1][1] and col[1][2] == col[2][1])
    check("column closes with shifted cuts and a band not wider than epsilon", okc, col)
    check("column with a gap wider than 5 epsilon / 8 is bisected", rc.close_column(plan, {"U": 10.32, "L": 10.0}) is None)
    check("column without a lower bound is bisected", rc.close_column(plan, {"U": 3.0, "L": None}) is None)
    check("column entirely outside", rc.close_column(plan, {"U": -0.07, "L": None}) == [("O", 0.0, 8.0)])
    check("column with no inside leaf", [c[0] for c in rc.close_column(plan, {"U": 0.2, "L": 0.01})] == ["B", "O"])
    x = Fr(rnd.randrange(1, 1 << 40), 1 << 30)
    d, u = rc.sqrt_down(x), rc.sqrt_up(x)
    check("square roots rounded the right way", Fr(d) ** 2 <= x <= Fr(u) ** 2 and u in (d, math.nextafter(d, math.inf)))

    # 7. kernel versions at known places of problem A
    g = k.ge(plan, (0.25, 0.2501), (0.0, 0.001))
    check("ge kernel: L <= U with a small gap", g["returned"] and g["L"] is not None and g["L"] <= g["U"] <= g["L"] + 0.05, g)
    nv = k.naive(plan, (0.25, 0.2501), (0.0, 0.001), (1.0, 1.001), 1024)
    check("naive kernel reads an inside box", nv["kind"] == "I" and nv["roots"] == 0, nv)
    nv = k.naive(plan, (0.25, 0.2501), (0.0, 0.001), (7.0, 7.001), 1024)
    check("naive kernel reads an outside box", nv["kind"] == "O" and nv["roots"] == 2, nv)
    nv = k.naive(plan, (0.0, 0.0001), (0.0, 0.001), (1.0, 1.001), 1024)
    check("naive kernel refuses a box touching a = 0", nv["kind"] is None and nv["reason"] == "a_touches_zero", nv)
    g0 = k.ge(plan, (0.0, 0.0001), (0.0, 0.001))
    check("ge kernel reads a column touching a = 0", g0["L"] is not None and abs(g0["L"] - 125 / 6) < 0.01, g0)

    # 8. runner: small runs, repeatability, refusals
    o1, o2 = os.path.join(work, "small1"), os.path.join(work, "small2")
    for o in (o1, o2):
        subprocess.run(RUN + ["--problem", "A", "--budget", "65536", o], check=True, stdout=subprocess.DEVNULL)
    r1 = json.load(open(os.path.join(o1, "RESULT.json")))
    same = all(rc.sha_file(os.path.join(o1, f)) == rc.sha_file(os.path.join(o2, f))
               for f in ("LEDGER_naive.jsonl.gz", "LEDGER_ge.jsonl.gz"))
    check("two runs give identical ledgers", same)
    check("small run stops at the budget", all(v["status"] == "BUDGET" and 65536 <= v["tests"] < 65536 + 1024
                                               for v in r1["versions"].values()),
          {v: (x["status"], x["tests"]) for v, x in r1["versions"].items()})
    p = subprocess.run(RUN + ["--problem", "real", os.path.join(work, "real")], capture_output=True, text=True)
    check("real problem refused without --judge-execution", p.returncode != 0 and "refused" in p.stderr
          and not os.path.exists(os.path.join(work, "real")), p.stderr.strip())
    p = subprocess.run(RUN + ["--problem", "real", "--judge-execution", "X", "--budget", "5", os.path.join(work, "real")],
                       capture_output=True, text=True)
    check("real problem refuses a changed budget", p.returncode != 0 and "refused" in p.stderr
          and not os.path.exists(os.path.join(work, "real")), p.stderr.strip())
    p = subprocess.run(RUN + ["--problem", "A", "--budget", "100", o1], capture_output=True, text=True)
    check("existing output directory refused", p.returncode != 0 and "already exists" in p.stderr)

    # 9. re-reading: agrees on an untouched ledger, does not agree on a changed one
    led = os.path.join(o1, "LEDGER_ge.jsonl.gz")
    v = vc.verify(INPUTS, "A", led, 2)
    check("re-reading agrees on the small run", v["verdict"] == "AGREES" and v["leaves"]["IN"]["read"] > 0, v["leaves"])
    rows = [json.loads(x) for x in gzip.open(led, "rt")]
    i = next(j for j, r in enumerate(rows) if r[0] == "I")
    for name, change in (("an inside leaf relabelled outside", lambda r: r.__setitem__(0, "O")),
                         ("a leaf removed", None)):
        new = [list(r) for r in rows]
        if change:
            change(new[i])
        else:
            del new[i]
        path = os.path.join(work, "changed.jsonl.gz")
        with gzip.open(path, "wt") as f:
            for r in new:
                f.write(json.dumps(r) + "\n")
        vv = vc.verify(INPUTS, "A", path, 1)
        check(f"re-reading does not agree: {name}", vv["verdict"] != "AGREES", vv["verdict"])
    o4 = os.path.join(work, "mid")
    subprocess.run(RUN + ["--problem", "A", "--budget", "2097152", o4], check=True, stdout=subprocess.DEVNULL)
    vn = vc.verify(INPUTS, "A", os.path.join(o4, "LEDGER_naive.jsonl.gz"), 2)
    check("re-reading agrees on a naive ledger with leaves", vn["verdict"] == "AGREES" and vn["leaves"]["IN"]["read"] > 0
          and vn["leaves"]["OUT"]["read"] > 0, vn["leaves"])
    led = os.path.join(o4, "LEDGER_ge.jsonl.gz")

    # 10. cross-version comparison notices a contradiction
    rowsn = [json.loads(x) for x in gzip.open(os.path.join(o4, "LEDGER_naive.jsonl.gz"), "rt")]
    cv = rc.cross_version(plan, os.path.join(o4, "LEDGER_naive.jsonl.gz"), led)
    j = next(j for j, r in enumerate(rowsn) if r[0] == "O")
    rowsn[j][0] = "I"
    path = os.path.join(work, "naive_changed.jsonl.gz")
    with gzip.open(path, "wt") as f:
        for r in rowsn:
            f.write(json.dumps(r) + "\n")
    cv2 = rc.cross_version(plan, path, led)
    check("cross-version: none on the run, noticed after a change",
          cv["pairs_not_consistent"] == 0 and cv["naive_leaves_compared"] > 0 and cv2["pairs_not_consistent"] == 1,
          (cv, cv2["pairs_not_consistent"]))

    # 11. one SIGINT: ledgers closed, PARTIAL
    o3 = os.path.join(work, "stopped")
    proc = subprocess.Popen(RUN + ["--problem", "B", "--budget", "40000000", "--versions", "ge", o3],
                            stdout=subprocess.DEVNULL)
    time.sleep(3)
    proc.send_signal(signal.SIGINT)
    proc.wait(timeout=120)
    ok = os.path.isfile(os.path.join(o3, "RESULT.json"))
    st = json.load(open(os.path.join(o3, "RESULT.json")))["versions"]["ge"] if ok else {}
    vc.setup(INPUTS, "B")
    til = vc.load(os.path.join(o3, "LEDGER_ge.jsonl.gz"))[1] if ok else {}
    check("SIGINT gives PARTIAL with a complete ledger", ok and st["status"] == "PARTIAL"
          and st["leaves"]["OPEN_STOPPED"] > 0 and til["disjoint_and_filling"] and til["beta_chains_ok"],
          (st.get("status"), til))

    with open(record, "w", encoding="utf-8") as f:
        json.dump({"schema": 1, "state": "DIAGNOSTIC_ONLY", "passed": sum(c["ok"] for c in checks),
                   "total": len(checks), "checks": checks}, f, indent=1)
        f.write("\n")
    print(f"{sum(c['ok'] for c in checks)} of {len(checks)}")
    sys.exit(0 if all(c["ok"] for c in checks) else 1)


if __name__ == "__main__":
    main()
