#!/usr/bin/env python3
"""Small checks on artificial inputs (working machine only).

Nothing here touches the claimed range mu in [1/10000, 1/2]: the end-to-end runs use
the mu ranges of SMOKE_INPUTS_HIGH.json (above 1/2) and SMOKE_INPUTS_LOW.json (below
1/10000) with a reduced budget.  The output is a record that the code paths work; it is
neither a result nor an audit.

Usage:  python3 -B smoke_checks.py [--library build/liblagrange_kernel.so] [--work DIR]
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
import run_case as R            # noqa: E402
import verify_certificate as V  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(f"{'ok  ' if ok else 'FAIL'} {name}{(' : ' + detail) if detail else ''}")
    if not ok:
        FAILS.append(name)


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def rnd_float(rng, lo, hi):
    return rng.uniform(lo, hi)


def test_ops(lib, rng):
    lib.lk_op.restype = ctypes.c_int
    A2 = ctypes.c_double * 2
    bad = wide = n = 0
    for _ in range(20000):
        op = rng.randrange(7)
        a = sorted(rnd_float(rng, -3, 3) for _ in range(2))
        b = sorted(rnd_float(rng, -3, 3) for _ in range(2))
        if op == 5:
            a = [abs(a[0]) + 1e-9, abs(a[0]) + 1e-9 + abs(a[1])]
        if op == 3 and b[0] <= 0 <= b[1]:
            b = [abs(b[0]) + 1e-6, abs(b[0]) + 1e-6 + abs(b[1])]
        out = A2()
        if not lib.lk_op(op, A2(*a), A2(*b), out):
            bad += 1
            continue
        lo, hi = Fr(out[0]), Fr(out[1])
        A, B = [Fr(t) for t in a], [Fr(t) for t in b]
        if op == 0:
            ex = (A[0] + B[0], A[1] + B[1])
        elif op == 1:
            ex = (A[0] - B[1], A[1] - B[0])
        elif op == 2:
            p = [x * y for x in A for y in B]
            ex = (min(p), max(p))
        elif op == 3:
            p = [x / y for x in A for y in B]
            ex = (min(p), max(p))
        elif op == 4:
            ex = (Fr(0) if A[0] <= 0 <= A[1] else min(A[0] ** 2, A[1] ** 2), max(A[0] ** 2, A[1] ** 2))
        elif op == 6:
            ex = (Fr(0) if A[0] <= 0 <= A[1] else min(abs(A[0]), abs(A[1])), max(abs(A[0]), abs(A[1])))
        if op == 5:
            ok = lo >= 0 and lo * lo <= A[0] and hi * hi >= A[1]
            tight = (lo + Fr(1, 10 ** 14)) ** 2 >= A[0] and (hi - Fr(1, 10 ** 14)) ** 2 <= A[1]
        else:
            ok = lo <= ex[0] and ex[1] <= hi
            tol = Fr(1, 10 ** 14) * max(1, abs(ex[0]), abs(ex[1]))
            tight = ex[0] - lo <= tol and hi - ex[1] <= tol
        n += 1
        bad += not ok
        wide += not tight
    check("kernel basic operations contain the exact rational result", bad == 0, f"{n} cases, {bad} bad")
    check("kernel basic operations are tight to 1e-14 (relative)", wide == 0, f"{wide} wide")
    out = A2()
    check("division by an interval containing 0 is refused", lib.lk_op(3, A2(1, 2), A2(-1, 1), out) == 0)
    check("square root of a non-positive lower end is refused", lib.lk_op(5, A2(0, 2), A2(0, 0), out) == 0)
    check("overflow is reported as not evaluable", lib.lk_op(2, A2(1e300, 1e300), A2(1e300, 1e300), out) == 0)


def test_functions(K, rng):
    """Kernel enclosures on boxes against 100-bit fixed-point values at rational points inside."""
    M = V.Model(100)
    one = M.fp.one

    def inside(point_iv, lo, hi):
        return Fr(point_iv[0], one) >= Fr(lo) and Fr(point_iv[1], one) <= Fr(hi)

    bad = n = 0
    for _ in range(4000):
        mu = Fr(rng.randrange(1, 10 ** 6), 10 ** 6) * Fr(9, 10)
        x = Fr(rng.randrange(-2 * 10 ** 6, 2 * 10 ** 6), 10 ** 6)
        y = Fr(rng.randrange(-2 * 10 ** 6, 2 * 10 ** 6), 10 ** 6)
        h = Fr(1, 2 ** rng.randrange(4, 30))
        bx = (R.fdown(x - h), R.fup(x + h), R.fdown(y - h), R.fup(y + h), R.fdown(mu - h / 8), R.fup(mu + h / 8))
        if bx[4] <= 0:
            continue
        pb = (x, x, y, y, mu, mu)
        for kf, mf, cnt in ((K.naive_F, M.naive_F, 2), (K.ge_Q, M.ge_Q, 2)):
            o, p = kf(*bx), mf(pb)
            if o is None or p is None:
                continue
            n += 1
            bad += not all(inside(p[c], o[2 * c], o[2 * c + 1]) for c in range(cnt))
        o, p = K.naive_J(*bx), M.naive_J(pb)
        if o is not None and p is not None:
            n += 1
            bad += not (inside(p[0][0], o[0], o[1]) and inside(p[0][1], o[2], o[3]) and inside(p[1][1], o[4], o[5]))
        o, p = K.ge_QJ(*bx), M.ge_QJ(pb)
        if o is not None and p is not None:
            n += 1
            bad += not (inside(p[0][0], o[0], o[1]) and inside(p[0][1], o[2], o[3]) and inside(p[1][0], o[4], o[5]))
        ax = (bx[0], bx[1], bx[4], bx[5])
        pa = (x, x, mu, mu)
        o, p = K.ge_phi(*ax), M.ge_phi(pa)
        if o is not None and p is not None:
            n += 1
            bad += not inside(p[0], o[0], o[1])
        o, p = K.ge_dphi(*ax), M.ge_dphi(pa)
        if o is not None and p is not None:
            n += 1
            bad += not inside(p[0][0], o[0], o[1])
    check("kernel enclosures contain the fixed-point point values", bad == 0 and n > 10000, f"{n} comparisons, {bad} bad")
    # identities of DERIVATION section 5 at exact points
    mu = Fr(1, 7)
    p = M.naive_F((HALF - mu, HALF - mu, Fr(0), Fr(0), mu, mu))
    q = M.quintic((HALF - mu, HALF - mu, mu, mu))[0][0]
    val = -Fr(7, 2) * (1 - 2 * mu)
    check("phi(1/2 - mu) = -(7/2)(1 - 2 mu) (DERIVATION section 8)",
          Fr(p[0][0], one) <= val <= Fr(p[0][1], one) and q[1] < 0)
    check("kernel refuses a box containing a primary", K.naive_F(-0.2, 0.0, -0.1, 0.1, 0.1, 0.1) is None
          and K.ge_phi(-0.2, 0.0, 0.1, 0.1) is None)


HALF = Fr(1, 2)


def test_regions():
    plan = R.Plan(os.path.join(HERE, "PLAN_INPUTS.json"))
    cases = [  # (x0, x1, y0, y1, mu0, mu1, expected)
        (1.5, 2.0, 1.5, 2.0, "1/4", "1/2", "F"),
        (1.0, 1.5, 1.0, 1.5, "1/4", "1/2", None),          # min x^2+y^2 = 2
        (-0.375, -0.25, 0.0, 0.125, "1/8", "1/8", "N1"),   # around P1 = (-1/8, 0)
        (-0.5, -0.25, 0.0, 0.25, "1/8", "1/8", None),
        (0.874, 0.876, 0.0, 0.001, "1/8", "1/8", "N2"),    # around P2 = (7/8, 0)
        (0.80, 0.82, 0.0, 0.01, "1/8", "1/8", "N2"),       # r2 <= 0.076: 4 r2^3 = 0.0018 <= 1/8
        (0.9998, 1.0, 0.0, 0.0001, "1/10000", "1/10000", "N2"),
        (0.95, 0.96, 0.0, 0.01, "1/10000", "1/10000", None),   # r2 up to 0.05: 4 r2^3 > mu
    ]
    ok = True
    for x0, x1, y0, y1, m0, m1, want in cases:
        got = R.classify(plan, x0, x1, y0, y1, Fr(m0), Fr(m1))
        b = (Fr(x0), Fr(x1), Fr(y0), Fr(y1), Fr(m0), Fr(m1))
        got2 = next((k for k in ("F", "N1", "N2") if V.region(b, k)), None)
        ok = ok and got == want and got2 == want
    check("region tests (runner and checker) on hand-made boxes", ok)
    q = Fr(1, 10000)
    check("outward conversion of a non-dyadic rational", Fr(R.fdown(q)) < q < Fr(R.fup(q))
          and math.nextafter(R.fdown(q), math.inf) == R.fup(q))
    check("outward conversion keeps a dyadic rational", R.fdown(Fr(3, 8)) == 0.375 == R.fup(Fr(3, 8)))


def test_tiling():
    root = (0, 0, 0, 0, 0, 0)
    cells = [(1, 0, 0, 0, 0, 0), (1, 1, 1, 0, 0, 0), (1, 1, 1, 1, 1, 0), (1, 1, 1, 1, 1, 1)]
    check("tiling: a valid bisection tree is accepted", V.tiles(cells, root))
    check("tiling: a missing leaf is rejected", not V.tiles(cells[:-1], root))
    check("tiling: a duplicated leaf is rejected", not V.tiles(cells + [cells[0]], root))
    check("tiling: overlapping leaves of the right volume are rejected",
          not V.tiles([(1, 0, 0, 0, 0, 0), (1, 0, 0, 0, 0, 0)], root))


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def tamper(src, dst, edit):
    shutil.copytree(src, dst)
    edit(dst)
    r = run([sys.executable, "-I", "-B", os.path.join(HERE, "verify_certificate.py"), dst])
    with open(os.path.join(dst, "INDEPENDENT_CHECK.json")) as f:
        return r.returncode, json.load(f)


def rewrite_ledger(path, fn):
    with gzip.open(path, "rt") as f:
        rows = [json.loads(x) for x in f]
    rows = fn(rows)
    with gzip.open(path, "wt") as f:
        for r in rows:
            f.write(json.dumps(r, separators=(",", ":")) + "\n")


def test_pipeline(library, work):
    runs = {}
    for tag in ("HIGH", "LOW"):
        out = os.path.join(work, tag.lower())
        r = run([sys.executable, "-B", os.path.join(HERE, "run_case.py"), "--inputs",
                 os.path.join(HERE, f"SMOKE_INPUTS_{tag}.json"), "--library", library, out])
        check(f"runner finishes on SMOKE_INPUTS_{tag}", r.returncode == 0, r.stderr.strip()[-200:])
        v = run([sys.executable, "-I", "-B", os.path.join(HERE, "verify_certificate.py"), out])
        res = json.load(open(os.path.join(out, "RESULT.json")))
        ind = json.load(open(os.path.join(out, "INDEPENDENT_CHECK.json")))
        check(f"re-reading agrees with the runner on SMOKE_INPUTS_{tag}", v.returncode == 0 and ind["agreement"])
        for name, ver in res["versions"].items():
            t = ver["totals"]
            print(f"     {tag} {name}: status {ver['status']}, tests {t['tests']}, tube segments {t['tube_segments']}, "
                  f"leaves {t['leaves']}, excluded {t['excluded_boxes']}, open boxes {t['open_boxes']}, "
                  f"open tube intervals {t['tube_open']}, max depth {t['depth_max']}, "
                  f"cpu {t['cpu_s']:.2f} s ({1e6 * t['cpu_s'] / max(t['tests'], 1):.0f} us per test)")
        un = sum(s["unconfirmed"] for rep in ind["versions"].values() for s in rep["slabs"])
        co = sum(s["contradicted"] for rep in ind["versions"].values() for s in rep["slabs"])
        check(f"re-reading leaves nothing unconfirmed or contradicted on SMOKE_INPUTS_{tag}", un == 0 and co == 0,
              f"unconfirmed {un}, contradicted {co}")
        runs[tag] = out
        h = hashlib.sha256()
        for n in sorted(os.listdir(out)):
            if n.startswith(("SIGN_LEDGER", "TUBES")):
                h.update(n.encode() + b"\0" + sha(os.path.join(out, n)).encode() + b"\n")
        print(f"     {tag} digest of ledgers and tubes: {h.hexdigest()}")
    high = runs["HIGH"]
    res = json.load(open(os.path.join(high, "RESULT.json")))
    check("HIGH: both versions reach COVERED (code path for a complete ledger)",
          all(v["status"] == "COVERED" for v in res["versions"].values()))
    low = json.load(open(os.path.join(runs["LOW"], "RESULT.json")))
    check("LOW: the BUDGET code path is exercised by at least one version",
          any(v["status"] == "BUDGET" for v in low["versions"].values()))
    cl = json.load(open(os.path.join(high, "CLASSICAL.json")))
    ent = cl["entries"][0]
    check("classical step on an artificial mu: five enclosures per version and index sum 2 - 3 = -1",
          all(ent["points"][f"L{i}"][v]["enclosed"] for i in range(1, 6) for v in ("naive", "ge"))
          and all(ent["index_sum"][v] == {"minima": 2, "saddles": 3, "minima_minus_saddles": -1}
                  for v in ("naive", "ge")))
    check("classical step: an artificial reference value is found inside, a shifted one outside",
          all(ent["points"]["L4"][v]["literature_within_rounding"] is True
              and ent["points"]["L5"][v]["literature_within_rounding"] is False
              for v in ("naive", "ge")))
    # determinism
    again = os.path.join(work, "high2")
    run([sys.executable, "-B", os.path.join(HERE, "run_case.py"), "--inputs",
         os.path.join(HERE, "SMOKE_INPUTS_HIGH.json"), "--library", library, again])
    names = [n for n in sorted(os.listdir(high)) if n.startswith(("SIGN_LEDGER", "TUBES"))]
    check("a second run reproduces the ledgers and tubes byte for byte",
          len(names) >= 6 and all(sha(os.path.join(high, n)) == sha(os.path.join(again, n)) for n in names))

    # interruption: Ctrl-C during the first version must leave a PARTIAL record that can be re-read
    part = os.path.join(work, "partial")
    proc = subprocess.Popen([sys.executable, "-B", os.path.join(HERE, "run_case.py"), "--inputs",
                             os.path.join(HERE, "SMOKE_INPUTS_LOW.json"), "--library", library, part],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    proc.send_signal(signal.SIGINT)
    proc.wait(timeout=120)
    ok = os.path.isfile(os.path.join(part, "RESULT.json"))
    if ok:
        pr = json.load(open(os.path.join(part, "RESULT.json")))
        v = run([sys.executable, "-I", "-B", os.path.join(HERE, "verify_certificate.py"), part])
        ok = (all(x["status"] == "PARTIAL" for x in pr["versions"].values()) and v.returncode == 0)
    check("an interrupted run is recorded as PARTIAL and can be re-read", ok)

    # tampering: the re-reading must notice
    def flip_sign(d):
        def fn(rows):
            for r in rows:
                if r[7] == "E":
                    r[8] = {1: 2, 2: 1, 3: 4, 4: 3}[r[8]]
                    break
            return rows
        rewrite_ledger(os.path.join(d, "SIGN_LEDGER_naive_00.jsonl.gz"), fn)

    def drop_leaf(d):
        rewrite_ledger(os.path.join(d, "SIGN_LEDGER_ge_00.jsonl.gz"), lambda rows: rows[:-1])

    def fake_far(d):
        def fn(rows):
            for r in rows:
                if r[7] == "E":
                    r[7], r[8] = "F", 0
                    break
            return rows
        rewrite_ledger(os.path.join(d, "SIGN_LEDGER_naive_01.jsonl.gz"), fn)

    def fake_tube(d):
        def fn(rows):
            for r in rows:
                if r[7] == "E":
                    r[7], r[8] = "T", 4
                    break
            return rows
        rewrite_ledger(os.path.join(d, "SIGN_LEDGER_ge_01.jsonl.gz"), fn)

    def move_centre(d):
        p = os.path.join(d, "TUBES_naive.jsonl")
        rows = [json.loads(x) for x in open(p)]
        rows[0]["cx"] += 1 << 34
        open(p, "w").write("".join(json.dumps(r) + "\n" for r in rows))

    def widen_box(d):
        p = os.path.join(d, "TUBES_ge.jsonl")
        rows = [json.loads(x) for x in open(p)]
        for r in rows:
            if r["t"] == "seg" and r["i"] == 4:
                r["k"] = 1
                break
        open(p, "w").write("".join(json.dumps(r) + "\n" for r in rows))

    for name, edit, probe in (
            ("an excluded leaf with the opposite sign", flip_sign,
             lambda c: c["versions"]["naive"]["slabs"][0]["contradicted"] >= 1
             and c["versions"]["naive"]["status"] == "INCONSISTENT"),
            ("a removed leaf (tiling)", drop_leaf, lambda c: c["versions"]["ge"]["slabs"][0]["tiling"] is False),
            ("a leaf wrongly labelled FAR", fake_far, lambda c: c["versions"]["naive"]["slabs"][1]["bad_rows"] >= 1),
            ("a leaf wrongly labelled TUBE", fake_tube, lambda c: c["versions"]["ge"]["slabs"][1]["bad_rows"] >= 1),
            ("a shifted tube centre", move_centre, lambda c: c["versions"]["naive"]["slabs"][0]["segments_failed"] >= 1),
            ("a widened tube box", widen_box,
             lambda c: sum(s["segments_failed"] for s in c["versions"]["ge"]["slabs"]) >= 1)):
        code, rep = tamper(high, os.path.join(work, "t_" + edit.__name__), edit)
        check(f"tampering is noticed: {name}", code != 0 and not rep["agreement"] and probe(rep))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--library", default=os.path.join(HERE, "build", "liblagrange_kernel.so"))
    ap.add_argument("--work", default="")
    args = ap.parse_args()
    rng = random.Random(20261208)
    lib = ctypes.CDLL(args.library)
    K = R.Kernel(args.library)
    check("floating-point environment (lk_env == 15)", K.env == 15, str(K.env))
    test_ops(lib, rng)
    test_functions(K, rng)
    test_regions()
    test_tiling()
    work = args.work or tempfile.mkdtemp(prefix="lagrange_smoke_")
    os.makedirs(work, exist_ok=True)
    test_pipeline(args.library, work)
    if not args.work:
        shutil.rmtree(work, ignore_errors=True)
    print(f"\nsmoke checks: {'all ok' if not FAILS else str(len(FAILS)) + ' FAILED: ' + '; '.join(FAILS)}")
    print("These are checks of the code on artificial inputs outside the claimed range; not a result, not an audit.")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
