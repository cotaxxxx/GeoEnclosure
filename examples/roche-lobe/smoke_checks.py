#!/usr/bin/env python3
"""Smoke checks on artificial inputs only (q != 0).  The real problem (q = 0) appears here only to see
that the runner refuses it.

Usage:  python3 -B smoke_checks.py [--record FILE] [--jobs N]
The record goes to build/SMOKE_RECORD.local.json by default and is compared with the committed
SMOKE_RECORD.json (names and outcomes; not times).
"""
import argparse
import ctypes
import gzip
import hashlib
import json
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

LIB = os.path.join(HERE, "build", "liblobe_kernel.so")
CHECKS = []
QS = (Fr(1), Fr(-1, 4))


def check(name, ok, detail=""):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("ok   " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)


def content_sha(path):
    with gzip.open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def run(args):
    return subprocess.run([sys.executable, "-B", os.path.join(HERE, "run_case.py")] + args, capture_output=True, text=True)


def verify(d, jobs=1):
    p = subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "verify_certificate.py"), "--jobs", str(jobs), d],
                       capture_output=True, text=True)
    return p.returncode, json.load(open(os.path.join(d, "INDEPENDENT_CHECK.json")))


def fq(q, r):
    return r * r + 2 / r + q * (r - 1) ** 2


def dfq(q, r):
    return 2 * r - 2 / (r * r) + 2 * q * (r - 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", default=os.path.join(HERE, "build", "SMOKE_RECORD.local.json"))
    ap.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    args = ap.parse_args()
    rnd = random.Random(20261210)
    k = rc.Kernel(LIB)
    lib = k.lib
    D2 = ctypes.c_double * 2
    check("floating-point environment (rb_env = 15)", k.env == 15, str(k.env))

    # 1. interval operations contain the exact rational results
    bad = 0
    for _ in range(4000):
        a = sorted(rnd.uniform(-3, 3) for _ in range(2))
        b = sorted(rnd.uniform(-3, 3) for _ in range(2))
        for op in range(5):
            out = D2()
            if not lib.rb_op(op, D2(*a), D2(*b), out):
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
            if not (Fr(out[0]) <= ex[0] and ex[1] <= Fr(out[1])):
                bad += 1
    check("interval + - * / sqr contain the exact results (4000 random cases each)", bad == 0, str(bad))
    bad = 0
    for _ in range(2000):
        a = sorted(rnd.uniform(0.01, 9) for _ in range(2))
        out = D2()
        lib.rb_op(5, D2(*a), D2(0, 0), out)
        bad += not (Fr(out[0]) ** 2 <= Fr(a[0]) and Fr(a[1]) <= Fr(out[1]) ** 2)
    check("interval sqrt contains the exact result", bad == 0, str(bad))

    # 2. the cube-root enclosure (9.2), kernel and re-reader
    bad = 0
    for _ in range(2000):
        e = rnd.uniform(-45, -1)
        a = 2.0 ** e * rnd.uniform(0.5, 1)
        b = a * (1 + rnd.choice([0, 1e-12, 1e-3, 1]))
        if rnd.random() < 0.05:
            a = 0.0
        out = D2()
        ok = lib.rb_eps(D2(a, b), out)
        fi = vc.eps_interval(Fr(a), Fr(b))
        bad += not (ok and Fr(out[0]) ** 3 <= Fr(a) and Fr(out[1]) ** 3 >= Fr(b) and out[1] - out[0] <= (b ** (1 / 3) - a ** (1 / 3)) + 1e-15
                    and Fr(fi.lo, vc.ONE) ** 3 <= Fr(a) and Fr(fi.hi, vc.ONE) ** 3 >= Fr(b))
    check("cube-root enclosures: the cubes of the ends bracket the mu box (kernel and re-reader)", bad == 0, str(bad))

    # 3. the formulas of section 7 against the definitions, in exact rationals (artificial q), and the kernel
    def contains(fi, x):
        return Fr(fi.lo, vc.ONE) <= x <= Fr(fi.hi, vc.ONE)

    def kernel_fun(which, q, z, par):
        out = D2()
        ok = lib.rb_fun(which, ctypes.c_double(float(q)), D2(float(z), float(z)), D2(float(par), float(par)), out)
        return ok, Fr(out[0]), Fr(out[1])

    bad = kbad = 0
    for _ in range(600):
        q = rnd.choice(QS)
        e = Fr(rnd.randint(1, 800), 1024)                  # eps
        mu = e ** 3
        t = Fr(rnd.randint(260, 1000), 1024)               # eps t < 1
        s = Fr(rnd.randint(260, 1024), 1024)
        sg = Fr(rnd.randint(260, 2048), 1024)
        nu = Fr(rnd.randint(1, 1023), 1024)
        rho, sig = e * t, 1 - mu * s
        E, M, T, S = vc.FI.of(e), vc.FI.of(mu), vc.FI.of(t), vc.FI.of(s)
        ex = {
            1: (-(1 - mu) * dfq(q, 1 - rho) + mu * dfq(q, rho)) * t * t * (1 - e * t) ** 2 / (2 * e),
            2: ((1 - mu) * dfq(q, 1 + rho) + mu * dfq(q, rho)) * t * t * (1 + e * t) ** 2 / (2 * e),
            3: ((1 - mu) * dfq(q, sig) + mu * dfq(q, 1 + sig)) * sig ** 2 * (1 + sig) ** 2 / (2 * mu),
            4: (1 - nu) * dfq(q, sg) + nu * dfq(q, 1 + sg),
            5: (fq(q, 1 - rho) - fq(q, 1 + rho)) * (1 - mu) / mu,
            6: ((1 - mu) * fq(q, sig) + mu * fq(q, 1 + sig) - 3) / mu,
            7: ((1 - mu) * fq(q, 1 + rho) + mu * fq(q, rho) - 3) / (e * e),
            8: fq(q, 1 + sg) - fq(q, sg),
        }
        mine = {1: vc.delta1(q, T, E), 2: vc.delta2(q, T, E), 3: vc.delta3(q, S, M),
                4: vc.delta_b(q, vc.FI.of(sg), vc.FI.of(nu)), 5: vc.lambda12(T, E), 6: vc.psi3(q, S, M),
                7: vc.psi2(q, T, E), 8: vc.hfun(q, vc.FI.of(sg))}
        for w in ex:
            bad += not contains(mine[w], ex[w])
        # kernel at binary64 arguments: its interval must meet the re-reader's interval at the same arguments
        ef, tf, sf, sgf, nuf = (Fr(float(v)) for v in (e, t, s, sg, nu))
        muf = Fr(float(mu))
        Ef, Mf, Tf, Sf = vc.FI.of(ef), vc.FI.of(muf), vc.FI.of(tf), vc.FI.of(sf)
        mine = {1: (vc.delta1(q, Tf, Ef), tf, ef), 2: (vc.delta2(q, Tf, Ef), tf, ef), 3: (vc.delta3(q, Sf, Mf), sf, muf),
                4: (vc.delta_b(q, vc.FI.of(sgf), vc.FI.of(nuf)), sgf, nuf), 5: (vc.lambda12(Tf, Ef), tf, ef),
                6: (vc.psi3(q, Sf, Mf), sf, muf), 7: (vc.psi2(q, Tf, Ef), tf, ef), 8: (vc.hfun(q, vc.FI.of(sgf)), sgf, ef)}
        for w, (fi, z, par) in mine.items():
            ok, lo, hi = kernel_fun(w, q, z, par)
            kbad += not (ok and lo <= Fr(fi.hi, vc.ONE) and Fr(fi.lo, vc.ONE) <= hi and hi - lo < Fr(1, 10 ** 9) * (1 + abs(hi)))
    check("section 7 formulas equal the definitions in exact rationals (re-reader's copy, q = 1 and -1/4)", bad == 0, str(bad))
    check("kernel formulas meet the re-reader's at the same arguments and are narrow", kbad == 0, str(kbad))

    # 4. the potential as written: Lemma F with q, the derivative, and C4 at the triangular points
    bad = kbad = 0
    for _ in range(600):
        q = rnd.choice(QS)
        mu = Fr(rnd.randint(1, 511), 1024)
        x = Fr(rnd.randint(-2000, 2000), 1024)
        if x in (-mu, 1 - mu):
            continue
        r1, r2 = abs(x + mu), abs(x - 1 + mu)
        lem = (1 - mu) * fq(q, r1) + mu * fq(q, r2) - mu * (1 - mu)
        bad += vc.two_omega(q, x, mu) != lem
        h = Fr(1, 2 ** 40)
        num = (vc.two_omega(q, x + h, mu) - vc.two_omega(q, x - h, mu)) / (4 * h)
        bad += abs(num - vc.omega_x(q, x, mu)) > Fr(1, 2 ** 40) * 10 ** 6 * (1 + 1 / min(r1, r2) ** 4)
        ok, lo, hi = kernel_fun(10, q, x, mu)
        kbad += not (ok and lo <= lem <= hi)
        ok, lo, hi = kernel_fun(9, q, x, mu)
        kbad += not (ok and lo <= vc.omega_x(q, x, mu) <= hi)
        ok, lo, hi = kernel_fun(11, q, x, mu)
        kbad += not (ok and lo <= 3 - mu + mu * mu <= hi)
        tri = (1 + q) * ((Fr(1, 2) - mu) ** 2 + Fr(3, 4)) + 2 - 2 * q + q * (1 + mu * (1 - mu))    # 2 Omega_q at r1 = r2 = 1
        bad += tri != 3 - mu + mu * mu
    check("potential as written: distance form, derivative, value at the triangular points (exact, artificial q)", bad == 0, str(bad))
    check("kernel's potential and derivative as written contain the exact values", kbad == 0, str(kbad))

    # 5. a point known exactly: at mu = 1/2 the point L1 is the midpoint (mirror symmetry), for every q
    plan = rc.Plan(os.path.join(HERE, "PLAN_INPUTS.json"), "A", "W")
    okn, rn = k.naive(plan, 0.5, 0.5, 1024, 40)
    okg, rg = k.ge(plan, 0.5, 0.5, 1, 1024, 40)
    t_exact = 0.5 / 0.5 ** (1 / 3)
    C, c4 = vc.written_values(Fr(1), Fr(1, 2))
    check("mu = 1/2 (problem A): L1 at the midpoint in both versions; the naive version cannot read C2 > C3 there; the other does",
          rn["X"][0] <= 0.0 <= rn["X"][1] and rg["T1"][0] <= t_exact <= rg["T1"][1] and not okn and okg
          and rn["reason"] == "difference_not_positive" and C[1] == C[2] or (C[1][0] <= C[2][1] and C[2][0] <= C[1][1]),
          f"naive {rn['reason']}, ge read {okg}")

    # 6. the two versions on random small boxes (artificial): both read, and the values are compatible
    both = incompatible = 0
    for problem in ("A", "B"):
        plan = rc.Plan(os.path.join(HERE, "PLAN_INPUTS.json"), problem, "W")
        for _ in range(200):
            a = rnd.uniform(1e-3, 0.49)
            w = a ** (5 / 3) * 2.0 ** -8 * min(1.0, (0.5 - a) * 8)
            b = a + w
            if a < 0.375 < b:
                continue
            o1, r1 = k.naive(plan, a, b, 1024, 40)
            o2, r2 = k.ge(plan, a, b, 1 if a >= 0.375 else 0, 1024, 40)
            if o1 and o2:
                both += 1
                row = [r2["form"]] + [float(r2[x]).hex() for x in ("l12", "l34", "u34", "l23")]
                incompatible += not all(rc.consistent([float(v).hex() for v in r1["D"]], row, Fr(a), Fr(b)))
    check("naive and GeoEnclosure values are compatible on random small boxes (artificial A, B)",
          incompatible == 0 and both > 300, f"{both} boxes read by both")
    good = ["0x1p-3", "0x1p-2", "0x1p-3", "0x1p-2", "0x1p-3", "0x1p-2"]
    check("the compatibility test rejects values that cannot both hold",
          not all(rc.consistent(good, ["A", "0x1p+4", "0x1p-1", "0x1p+0", "0x1p-2"], Fr(1, 8), Fr(1, 8)))
          and not all(rc.consistent(good, ["A", "0x1p-1", "0x1p+3", "0x1p+4", "0x1p-2"], Fr(1, 8), Fr(1, 8)))
          and not all(rc.consistent(good, ["B", "0x1p-1", "0x1p-1", "0x1p+2", "0x1p+4"], Fr(1, 8), Fr(1, 8)))
          and all(rc.consistent(good, ["A", "0x1p-1", "0x1p-1", "0x1p+2", "0x1p-2"], Fr(1, 8), Fr(1, 8))))

    # 7. classification and tiling rules
    planM = rc.Plan(os.path.join(HERE, "PLAN_INPUTS.json"), "A", "M")
    check("classification: bands, band edges and 3/8 (case M)",
          planM.classify((0, 0)) == "SPLIT" and planM.classify((13, 0)) == "BAND" and planM.classify((13, 1)) == "READ"
          and planM.classify((7, 127)) == "BAND" and planM.classify((7, 126)) == "READ" and planM.classify((1, 1)) == "SPLIT"
          and planM.classify((2, 3)) == "SPLIT" and planM.form((2, 2)) == 0 and planM.form((3, 6)) == 1
          and planM.cuts == [Fr(1, 16384), Fr(3, 8), Fr(127, 256)])

    # 8. small runs, re-reading, reruns, tampering, interrupt, refusals
    work = tempfile.mkdtemp(prefix="lobe_smoke_")
    try:
        d1, d2 = os.path.join(work, "r1"), os.path.join(work, "r2")
        p1 = run(["--problem", "A", "--case", "W", "--budget", "16384", d1])
        p2 = run(["--problem", "A", "--case", "W", "--budget", "16384", d2])
        res = json.load(open(os.path.join(d1, "RESULT.json")))
        st = {v: r["status"] for v, r in res["versions"].items()}
        check("small run on problem A, case W (budget 16384) ends; all four versions ran",
              p1.returncode == 0 and p2.returncode == 0 and set(st) == {"naive", "ge", "naive-r1", "ge-r1"}, json.dumps(st))
        check("the GeoEnclosure versions cover [0, 1/2]; the naive versions run out of budget",
              st["ge"] == st["ge-r1"] == "COVERED" and st["naive"] == st["naive-r1"] == "BUDGET")
        check("rerun gives the same ledger content (uncompressed)",
              all(content_sha(os.path.join(d1, f"LEDGER_W_{v}.jsonl.gz")) == content_sha(os.path.join(d2, f"LEDGER_W_{v}.jsonl.gz")) for v in st))
        code, ind = verify(d1, args.jobs)
        check("independent re-reading agrees with the small run", code == 0 and ind["verdict"] == "AGREES", ind["verdict"])

        def tamper(name, version, edit):
            d = os.path.join(work, name)
            shutil.copytree(d1, d)
            lp = os.path.join(d, f"LEDGER_W_{version}.jsonl.gz")
            rows = [json.loads(x) for x in gzip.open(lp, "rt")]
            rows = edit(rows)
            with rc.ledger_writer(lp) as f:
                for row in rows:
                    f.write((json.dumps(row, separators=(",", ":")) + "\n").encode())
            return verify(d, args.jobs)

        def grow_l12(rows):
            for row in rows:
                if row[2] == "D":
                    row[5] = (100.0).hex()
                    break
            return rows

        def shift_naive(rows):
            for row in rows:
                if row[2] == "D":
                    row[4], row[5] = (5.0).hex(), (6.0).hex()
                    break
            return rows

        def open_to_dec(rows):
            src = next(r for r in rows if r[2] == "D")
            for row in rows:
                if row[2] == "O":
                    row[2:] = ["D", 0] + src[4:]
                    break
            return rows

        code, ind = tamper("t1", "ge", grow_l12)
        check("re-reading notices a changed bound in a GeoEnclosure leaf", code != 0 and ind["verdict"] == "INCONSISTENT", ind["verdict"])
        code, ind = tamper("t2", "naive", shift_naive)
        check("re-reading notices a changed enclosure in a naive leaf", code != 0 and ind["verdict"] == "INCONSISTENT", ind["verdict"])
        code, ind = tamper("t3", "naive", lambda rows: rows[:-1])
        check("re-reading notices a missing leaf", code != 0 and ind["verdict"] == "INCONSISTENT", ind["verdict"])
        code, ind = tamper("t4", "naive", open_to_dec)
        check("re-reading notices an open leaf relabelled as decided", code != 0 and ind["verdict"] == "INCONSISTENT", ind["verdict"])

        d6 = os.path.join(work, "r6")
        proc = subprocess.Popen(["env", "--default-signal=INT", sys.executable, "-B", os.path.join(HERE, "run_case.py"),
                                 "--problem", "B", "--case", "W", "--budget", "67108864", d6],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(3)
        proc.send_signal(signal.SIGINT)
        try:
            proc.wait(timeout=120)
            res6 = json.load(open(os.path.join(d6, "RESULT.json")))
            st6 = [r["status"] for r in res6["versions"].values()]
            tiles = True
            for v in res6["versions"]:
                spans = sorted(rc.Plan.bounds((r[0], r[1])) for r in map(json.loads, gzip.open(os.path.join(d6, f"LEDGER_W_{v}.jsonl.gz"), "rt")))
                pos = Fr(0)
                for a, b in spans:
                    tiles = tiles and a == pos
                    pos = b
                tiles = tiles and pos == Fr(1, 2)
        except subprocess.TimeoutExpired:
            proc.kill()
            st6, tiles = ["did not stop"], False
        check("SIGINT (started with env --default-signal=INT) gives PARTIAL, with ledgers that still tile [0, 1/2]",
              "PARTIAL" in st6 and tiles, json.dumps(st6))

        p = run(["--problem", "real", "--case", "M", os.path.join(work, "m")])
        check("the real problem is refused without --judge-execution", p.returncode != 0 and "refused" in p.stderr)
        p = run(["--problem", "real", "--case", "W", "--budget", "1000", "--judge-execution", "X", os.path.join(work, "t")])
        check("a changed budget is refused for the real problem", p.returncode != 0 and "refused" in p.stderr)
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
