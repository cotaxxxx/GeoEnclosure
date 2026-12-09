#!/usr/bin/env python3
"""Smoke checks of the Roche-limit bundle on the working machine.

Only artificial coefficients (P, Q) = (1, 1) and (16, 1) and coefficient-free integral
identities are evaluated here.  The Roche problem itself, (P, Q) = (3, 1), is never
evaluated: the only thing done with PLAN_INPUTS.json is to confirm that the runner
refuses it.

Usage:
    python3 -B smoke_checks.py [--record FILE] [--jobs N]
The record goes to build/SMOKE_RECORD.local.json unless --record is given.  When the committed
SMOKE_RECORD.json exists, the two small runs are compared with it: the SHA-256 of the uncompressed
ledger text and of the K box record of each version.  (The gzip files are not compared; their bytes
depend on the compression library.)  A mismatch means that this machine's floating point behaves
differently from the working machine.  SMOKE_REFERENCE_7e8815a.json holds the same digests for the
naive and ge versions as produced by the code of commit 7e8815a.
Exit status 0 only if every check holds.  These are the maker's own checks, not an audit.
"""
import argparse
import ctypes
import gzip
import hashlib
import importlib.util
import json
import os
import platform
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "build", "libroche_kernel.so")
D = ctypes.c_double
RESULTS = []


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def content_digests(out, versions):
    """SHA-256 of the uncompressed ledger text and of the K box record of each version.
    The gzip files themselves are not compared: their bytes depend on the compression library."""
    d = {}
    for v in versions:
        with gzip.open(os.path.join(out, f"LEDGER_{v}.jsonl.gz"), "rb") as f:
            d[f"LEDGER_{v}.jsonl"] = hashlib.sha256(f.read()).hexdigest()
        d[f"KBOX_{v}.json"] = sha256_file(os.path.join(out, f"KBOX_{v}.json"))
    return d


def check(name, ok, detail=""):
    RESULTS.append({"check": name, "ok": bool(ok), "detail": detail})
    print(("ok   " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)


def load_checker():
    spec = importlib.util.spec_from_file_location("verify_certificate", os.path.join(HERE, "verify_certificate.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(cmd, **kw):
    return subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", default=os.path.join(HERE, "build", "SMOKE_RECORD.local.json"))
    ap.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    args = ap.parse_args()
    t_start = time.time()
    lib = ctypes.CDLL(LIB)
    lib.rk_env.restype = ctypes.c_int
    rng = random.Random(20261209)

    # ---- 1. environment and outward rounding
    check("environment rk_env == 15", lib.rk_env() == 15, str(lib.rk_env()))
    bad = 0
    n_ops = 4000
    for _ in range(n_ops):
        op = rng.randrange(6)
        x = sorted(rng.uniform(-3, 3) * 10 ** rng.randrange(-8, 8) for _ in range(2))
        y = sorted(rng.uniform(-3, 3) * 10 ** rng.randrange(-8, 8) for _ in range(2))
        if op == 3 and y[0] <= 0 <= y[1]:
            y = [abs(y[0]) + 1e-3, abs(y[0]) + abs(y[1]) + 2e-3]
        if op == 5:
            x = sorted(abs(v) + 1e-9 for v in x)
        out = (D * 2)()
        if not lib.rk_op(op, (D * 2)(*x), (D * 2)(*y), out):
            bad += 1
            continue
        lo, hi = Fr(out[0]), Fr(out[1])
        pts = [(Fr(a), Fr(b)) for a in x for b in y]
        if op == 0:
            vals = [a + b for a, b in pts]
        elif op == 1:
            vals = [a - b for a, b in pts]
        elif op == 2:
            vals = [a * b for a, b in pts]
        elif op == 3:
            vals = [a / b for a, b in pts]
        elif op == 4:
            vals = [Fr(a) ** 2 for a in x] + ([Fr(0)] if x[0] <= 0 <= x[1] else [])
        else:
            vals = None
        if vals is not None:
            if not (lo < min(vals) or (lo == 0 and min(vals) == 0 and op == 4)) or not hi > max(vals):
                bad += 1
        else:   # sqrt: lo^2 <= x_lo and hi^2 >= x_hi
            if not (lo * lo <= Fr(x[0]) and hi * hi >= Fr(x[1]) and lo >= 0):
                bad += 1
    check("interval operations contain the exact results (random, rational comparison)", bad == 0,
          f"{n_ops} operations, {bad} failures")

    # ---- 2. integrals: sphere values, kernel against the independent quadrature
    lib.rk_set_mesh.restype = ctypes.c_int
    check("mesh accepted (11 levels, 16 panels)", lib.rk_set_mesh(11, 16) == 1)
    check("mesh with a non-power-of-two panel count refused", lib.rk_set_mesh(11, 12) == 0)
    lib.rk_set_mesh(11, 16)

    def integ(e2, e3, specs):
        n = len(specs)
        sp = (ctypes.c_int * (4 * n))(*[v for s in specs for v in s])
        out = (D * (2 * n))()
        ok = lib.rk_integrals((D * 2)(*e2), (D * 2)(*e3), n, sp, out)
        return ok, [(out[2 * i], out[2 * i + 1]) for i in range(n)]

    specs = [(1, 1, 1, 0), (2, 3, 3, 0), (4, 7, 7, 0), (1, 1, 3, 1), (1, 3, 3, 1), (3, 7, 3, 1), (3, 1, 7, 1)]
    ok, r = integ((0.0, 0.0), (0.0, 0.0), specs)
    good, wmax = bool(ok), 0.0
    for (p, k2, k3, wt), (lo, hi) in zip(specs, r):
        exact = Fr(2, (2 * p + 1) * (2 * p + 3)) if wt else Fr(1, 2 * p + 1)
        good = good and Fr(lo) <= exact <= Fr(hi)
        wmax = max(wmax, (hi - lo) / float(exact))
    check("sphere values 1/(2p+1) and 2/((2p+1)(2p+3)) are enclosed", good, f"largest relative width {wmax:.2e}")

    vc = load_checker()
    model = vc.Model(120, 11, 1, 1)
    one = model.fp.one
    good, n_cmp, wk, wc = True, 0, 0.0, 0.0
    boxes = [((Fr(1, 2), Fr(1, 2)), (Fr(3, 4), Fr(3, 4))), ((Fr(15, 16), Fr(15, 16)), (Fr(1023, 1024), Fr(1023, 1024))),
             ((Fr(1, 4), Fr(3, 8)), (Fr(1, 2), Fr(5, 8))), ((Fr(0), Fr(1, 64)), (Fr(0), Fr(1, 64))),
             ((Fr(1023, 1024), Fr(1023, 1024)), (Fr(1023, 1024), Fr(1023, 1024)))]   # the last one is the needle corner of the root box
    for e2, e3 in boxes:
        ok, r = integ([float(x) for x in e2], [float(x) for x in e3], specs)
        ref = model.integrals(tuple(int(x * one) for x in e2), tuple(int(x * one) for x in e3), specs, 128)
        good = good and bool(ok)
        for s, (lo, hi) in zip(specs, r):
            a, b = model.fp.frac(ref[s])
            n_cmp += 1
            good = good and max(Fr(lo), a) <= min(Fr(hi), b)
            if e2[0] == e2[1] and e3[0] == e3[1]:
                wk = max(wk, (hi - lo) / hi)
                wc = max(wc, float((b - a) / b))
    check("kernel (G3/L4, binary64) and re-reading (G2/Simpson, integers) enclosures intersect", good,
          f"{n_cmp} integrals; largest point relative width: kernel {wk:.2e}, re-reading {wc:.2e}")

    # ---- 3. the two versions at points, artificial coefficients only
    for name in ("rk_naive", "rk_ge", "rk_ge0"):
        getattr(lib, name).restype = ctypes.c_int

    def ev(fn, box, pq, order):
        out = (D * 32)()
        ok = getattr(lib, fn)((D * 4)(*box), (D * 2)(*pq), order, out)
        return ok, [(out[2 * i], out[2 * i + 1]) for i in range(16)]

    def has(iv, q):
        return Fr(iv[0]) <= q <= Fr(iv[1])

    good = True
    detail = []
    for P, Q in ((1, 1), (16, 1)):
        ok, r = ev("rk_naive", (1, 1, 1, 1), (P, Q), 2)
        good = good and bool(ok) and has(r[6], Fr(256, 225 * Q * (P + Q))) and has(r[15], Fr(2)) and has(r[5], Fr(0))
        for fn in ("rk_ge", "rk_ge0"):
            ok, g = ev(fn, (1, 1, 1, 1), (P, Q), 2)
            good = good and bool(ok) and has(g[6], Fr(64, 225)) and has(g[7], Fr(-4 * (P + Q), 15)) and has(g[8], Fr(4 * P, 15))
            detail.append(f"({P},{Q}) {fn}: S width {g[6][1] - g[6][0]:.1e}")
        detail.append(f"({P},{Q}): N2 width {r[6][1] - r[6][0]:.1e}")
    check("sphere: N2 = 256/(225 Q (P+Q)), S = 64/225, grad Psi = (-4(P+Q)/15, 4P/15), sum A = 2 (ge and ge0)", good,
          "; ".join(detail))

    good, n_pts = True, 0
    for P, Q in ((1, 1), (16, 1)):
        for _ in range(40):
            c = Fr(rng.randrange(40, 1000), 1024)
            b = min(Fr(1), c + Fr(rng.randrange(1, 600), 1024))
            box = (float(b), float(b), float(c), float(c))
            ok1, r = ev("rk_naive", box, (P, Q), 0)
            n_pts += 1
            good = good and bool(ok1) and has(r[15], Fr(2))
            gfac = 4 * b / (Q * c * (P + Q * c * c))          # N1 = g Psi, the (P, Q) form of (3.6)
            for fn in ("rk_ge", "rk_ge0"):
                ok2, g = ev(fn, box, (P, Q), 0)
                if not (ok1 and ok2):
                    good = False
                    continue
                lo, hi = sorted((gfac * Fr(g[5][0]), gfac * Fr(g[5][1])))
                good = good and max(lo, Fr(r[5][0])) <= min(hi, Fr(r[5][1]))                  # N1 against g Psi
                good = good and max(Fr(r[3][0]), Fr(g[2][0])) <= min(Fr(r[3][1]), Fr(g[2][1]))  # mu1 against m
    check("points: N1 and g*Psi intersect, mu1 and m intersect (ge and ge0), sum A contains 2", good, f"{n_pts} points")

    good, worst = True, 0.0
    h = 2.0 ** -20
    for fn in ("rk_naive", "rk_ge", "rk_ge0"):
        for P, Q in ((1, 1), (16, 1)):
            for b, c in ((0.75, 0.5), (0.5, 0.375), (0.9375, 0.875), (0.25, 0.125)):
                _, r0 = ev(fn, (b, b, c, c), (P, Q), 2)
                mid = lambda x: 0.5 * (x[0] + x[1])
                for var, (db, dc) in (("b", (h, 0.0)), ("c", (0.0, h))):
                    _, rp = ev(fn, (b + db, b + db, c + dc, c + dc), (P, Q), 1)
                    _, rm = ev(fn, (b - db, b - db, c - dc, c - dc), (P, Q), 1)
                    for f, jet in ((5, 7 if var == "b" else 8), (6, 9 if var == "b" else 10)):
                        fd = (mid(rp[f]) - mid(rm[f])) / (2 * h)
                        err = abs(fd - mid(r0[jet])) / max(1.0, abs(fd))
                        worst = max(worst, err)
                        good = good and err < 1e-6
    check("derivatives of F1, F2 agree with central differences (float sanity check)", good, f"largest relative gap {worst:.1e}")

    good, n_box, good2, n_pair = True, 0, True, 0
    for P, Q in ((1, 1), (16, 1)):
        for _ in range(30):
            c0 = Fr(rng.randrange(40, 900), 1024)
            b0 = min(Fr(1022, 1024), c0 + Fr(rng.randrange(1, 500), 1024))
            w = Fr(1, 1 << rng.randrange(6, 12))
            box = (float(b0), float(min(Fr(1), b0 + w)), float(c0), float(c0 + w))
            for fn in ("rk_naive", "rk_ge", "rk_ge0"):
                ok, r = ev(fn, box, (P, Q), 2)
                if not ok:
                    continue
                n_box += 1
                for _ in range(3):
                    b = box[0] + (box[1] - box[0]) * rng.random()
                    c = box[2] + (box[3] - box[2]) * rng.random()
                    okp, rp = ev(fn, (b, b, c, c), (P, Q), 2)
                    good = good and bool(okp) and all(r[i][0] <= rp[i][1] and rp[i][0] <= r[i][1] for i in range(11))
            # the two GeoEnclosure versions enclose the same functions: their enclosures must intersect
            ok1, r1 = ev("rk_ge", box, (P, Q), 2)
            ok0, r0 = ev("rk_ge0", box, (P, Q), 2)
            if ok1 and ok0:
                n_pair += 1
                good2 = good2 and all(r1[i][0] <= r0[i][1] and r0[i][0] <= r1[i][1] for i in range(11))
    check("box enclosures contain the point enclosures inside them (values and derivatives)", good, f"{n_box} boxes")
    check("ge and ge0 enclosures of the same box intersect in every output", good2, f"{n_pair} boxes")

    # ---- 4. small runs with artificial coefficients, re-reading, tampering, reruns
    tmp = tempfile.mkdtemp(prefix="roche_smoke_")
    py = [sys.executable, "-B"]
    summary = {}
    try:
        # ge0 against the first implementation of the kernel (reference/roche_kernel_first.c), bit for bit
        first_so = os.path.join(tmp, "libfirst.so")
        cc = subprocess.run([os.environ.get("CC", "cc"), "-O2", "-std=c11", "-D_POSIX_C_SOURCE=200809L", "-Wall", "-Wextra",
                             "-Werror", "-fno-fast-math", "-ffp-contract=off", "-fPIC", "-shared",
                             os.path.join(HERE, "reference", "roche_kernel_first.c"), "-o", first_so, "-lm"],
                            capture_output=True, text=True)
        n_cmp, n_diff = 0, 0
        if cc.returncode == 0:
            first = ctypes.CDLL(first_so)
            first.rk_set_mesh(11, 16)
            valid = {0: [0, 1, 2, 3, 4, 5, 13, 14, 15], 1: [0, 1, 2, 3, 4, 5, 13, 14, 15, 6, 7, 8, 11, 12], 2: list(range(16))}
            for _ in range(400):
                c0 = rng.uniform(1 / 32, 0.98)
                b0 = min(0.999, c0 + rng.uniform(0, 0.6))
                w = rng.choice([0.0, 2.0 ** -12, 2.0 ** -8, 2.0 ** -5, 2.0 ** -3])
                box = (D * 4)(b0, min(1.0, b0 + w), c0, min(1.0, c0 + w))
                pq = (D * 2)(*rng.choice([(1.0, 1.0), (16.0, 1.0), (2.0, 5.0)]))
                order = rng.randrange(3)
                for fa, fb in (("rk_ge", "rk_ge0"), ("rk_naive", "rk_naive")):
                    o1, o2 = (D * 32)(), (D * 32)()
                    k1 = getattr(first, fa)(box, pq, order, o1)
                    k2 = getattr(lib, fb)(box, pq, order, o2)
                    n_cmp += 1
                    if bool(k1) != bool(k2) or (k1 and any(o1[j].hex() != o2[j].hex() for i in valid[order]
                                                           for j in (2 * i, 2 * i + 1))):
                        n_diff += 1
        check("ge0 equals the GeoEnclosure evaluation of the first kernel bit for bit; so does the naive evaluation",
              cc.returncode == 0 and n_cmp == 800 and n_diff == 0, f"{n_cmp} comparisons, {n_diff} differences")

        def small_inputs(src, name, budget):
            with open(os.path.join(HERE, src), encoding="utf-8") as f:
                d = json.load(f)
            d["budget_tests"] = budget
            d["label"] = name
            path = os.path.join(tmp, name + ".json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(d, f, indent=2)
            return path

        with open(os.path.join(HERE, "SMOKE_REFERENCE_7e8815a.json"), encoding="utf-8") as f:
            reference = json.load(f)
        runs = {}
        for tag, src, budget in (("A", "SMOKE_INPUTS_A.json", 4096), ("B", "SMOKE_INPUTS_B.json", 4096)):
            inp = small_inputs(src, f"SMOKE_{tag}_small", budget)
            out = os.path.join(tmp, "run" + tag)
            p = run(py + ["run_case.py", "--inputs", inp, out])
            with open(os.path.join(out, "RESULT.json"), encoding="utf-8") as f:
                res = json.load(f)
            runs[tag] = (inp, out, res)
            v = res["versions"]
            summary[tag] = {k: {"status": v[k]["status"], "tests": v[k]["tests"], "open_boxes": v[k]["open_boxes"],
                                "excluded_by": v[k]["excluded_by"], "criteria": v[k]["criteria"],
                                "cpu_s": round(v[k]["cpu_s"], 2)} for k in v}
            summary[tag]["digest"] = content_digests(out, list(v))
            summary[tag]["cross_version"] = res.get("cross_version")
            summary[tag]["mu"] = {k: res["comparison"][k].get("mu") for k in v}
            summary[tag]["position"] = {k: res["comparison"][k].get("position") for k in v}
            check(f"run {tag}: GeoEnclosure version COVERED within the small budget", p.returncode == 0
                  and v["ge"]["status"] == "COVERED", f"tests {v['ge']['tests']}")
            check(f"run {tag}: naive version ends as BUDGET with open boxes recorded", v["naive"]["status"] == "BUDGET"
                  and v["naive"]["open_boxes"] > 0 and v["naive"]["tests"] == budget,
                  f"tests {v['naive']['tests']}, open {v['naive']['open_boxes']}")
            cv = res.get("cross_version") or {}
            check(f"run {tag}: ge0 (GeoEnclosure as pre-registered) ends with a complete record", v["ge0"]["status"]
                  in ("COVERED", "BUDGET") and (v["ge0"]["status"] == "COVERED" or v["ge0"]["tests"] == budget),
                  f"{v['ge0']['status']}, tests {v['ge0']['tests']}, open {v['ge0']['open_boxes']}")
            ref = reference["runs"][tag]
            same = all(summary[tag]["digest"][f"LEDGER_{k}.jsonl"] == ref[k]["ledger_content_sha256"]
                       and summary[tag]["digest"][f"KBOX_{k}.json"] == ref[k]["kbox_sha256"]
                       and all(v[k][key] == ref[k][key] for key in ("status", "tests", "tests_boxes", "tests_kbox", "leaves",
                                                                  "excluded_by", "open_boxes", "kernel_evaluations"))
                       for k in ("naive", "ge"))
            check(f"run {tag}: naive and ge are unchanged from commit 7e8815a (ledger contents, K box records, counts)", same)
            check(f"run {tag}: every pair of versions agrees on the position box and on mu",
                  cv.get("position_boxes_intersect") is True and cv.get("mu_intervals_intersect") is True)
            q = run([sys.executable, "-I", "-B", "verify_certificate.py", "--jobs", str(args.jobs), out])
            with open(os.path.join(out, "INDEPENDENT_CHECK.json"), encoding="utf-8") as f:
                ic = json.load(f)
            summary[tag]["rereading"] = {k: {"status": ic["versions"][k]["status"], "excl": ic["versions"][k]["excl"],
                                             "mu": ic["versions"][k]["kbox"].get("mu_decimal") if ic["versions"][k].get("kbox") else None}
                                         for k in ic["versions"]}
            check(f"run {tag}: independent re-reading agrees (all EXCL signs, K box, statuses)", q.returncode == 0
                  and ic["agrees"] and all(x["excl"]["confirmed"] == x["excl"]["total"] for x in ic["versions"].values()),
                  ", ".join(f"{k}: {x['excl']['confirmed']}/{x['excl']['total']}" for k, x in ic["versions"].items()))

        inp, out, res = runs["A"]
        # rerun: identical ledgers and K box records
        out2 = os.path.join(tmp, "runA_again")
        run(py + ["run_case.py", "--inputs", inp, out2])
        vs = list(res["versions"])
        same = content_digests(out, vs) == content_digests(out2, vs) and len(vs) == 3
        check("rerun: ledger contents and K box records of the three versions are identical", same)

        def tampered(change, resum):
            d = os.path.join(tmp, "tamper_%d" % len(os.listdir(tmp)))
            shutil.copytree(out, d)
            os.remove(os.path.join(d, "INDEPENDENT_CHECK.json"))
            change(d)
            if resum:
                names = sorted(n for n in os.listdir(d) if n != "RESULT_SHA256SUMS.txt")
                with open(os.path.join(d, "RESULT_SHA256SUMS.txt"), "w", encoding="utf-8") as f:
                    for n in names:
                        f.write(f"{sha256_file(os.path.join(d, n))}  {n}\n")
            q = run([sys.executable, "-I", "-B", "verify_certificate.py", "--jobs", str(args.jobs), d])
            with open(os.path.join(d, "INDEPENDENT_CHECK.json"), encoding="utf-8") as f:
                return q.returncode, json.load(f)

        def edit_ledger(fn, version="ge"):
            def change(d):
                path = os.path.join(d, f"LEDGER_{version}.jsonl.gz")
                with gzip.open(path, "rt", encoding="utf-8") as f:
                    rows = [json.loads(line) for line in f]
                rows = fn(rows)
                with gzip.open(path, "wt", encoding="utf-8") as f:
                    for row in rows:
                        f.write(json.dumps(row, separators=(",", ":")) + "\n")
            return change

        def flip(rows):
            i = next(i for i, row in enumerate(rows) if row[4] == "E" and row[5] == 1)
            rows[i][5] = 2
            return rows

        def drop(rows):
            i = next(i for i, row in enumerate(rows) if row[4] == "E")
            return rows[:i] + rows[i + 1:]

        def out_to_excl(rows):
            i = next(i for i, row in enumerate(rows) if row[4] == "E" and row[5] in (3, 4))
            rows[i][5] = 1
            return rows

        code, ic = tampered(edit_ledger(flip), False)
        check("tampering: an edited ledger without new hashes is reported (hash mismatch)", code != 0 and not ic["hashes"])
        code, ic = tampered(edit_ledger(flip), True)
        check("tampering: a flipped sign is read with the opposite sign (INCONSISTENT)", code != 0
              and ic["versions"]["ge"]["status"] == "INCONSISTENT" and ic["versions"]["ge"]["excl"]["contradicted"] == 1)
        code, ic = tampered(edit_ledger(flip, "ge0"), True)
        check("tampering: a flipped sign in the ge0 ledger is read with the opposite sign (INCONSISTENT)", code != 0
              and ic["versions"]["ge0"]["status"] == "INCONSISTENT" and ic["versions"]["ge0"]["excl"]["contradicted"] == 1)
        code, ic = tampered(edit_ledger(drop), True)
        check("tampering: a removed leaf breaks the tiling", code != 0 and ic["versions"]["ge"]["tiling"] is False)
        code, ic = tampered(edit_ledger(out_to_excl), True)
        check("tampering: a leaf closed by S relabelled as closed by Psi is not confirmed", code != 0
              and ic["versions"]["ge"]["excl"]["confirmed"] < ic["versions"]["ge"]["excl"]["total"])

        def move_kbox(d):
            path = os.path.join(d, "KBOX_ge.json")
            with open(path, encoding="utf-8") as f:
                k = json.load(f)
            cb = Fr(k["kbox"]["centre"][0]) + Fr(1, 64)
            w = Fr(1, 1 << k["kbox"]["k"])
            k["kbox"]["centre"][0] = f"{cb.numerator}/{cb.denominator}"
            k["kbox"]["X"][0] = f"{(cb - w).numerator}/{(cb - w).denominator}"
            k["kbox"]["X"][1] = f"{(cb + w).numerator}/{(cb + w).denominator}"
            with open(path, "w", encoding="utf-8") as f:
                json.dump(k, f)

        code, ic = tampered(move_kbox, True)
        check("tampering: a displaced K box is not confirmed", code != 0 and not ic["versions"]["ge"]["criteria"]["3_kbox"])

        # PARTIAL: interrupt a long naive run
        inp_long = small_inputs("SMOKE_INPUTS_A.json", "SMOKE_A_interrupt", 1 << 20)
        out3 = os.path.join(tmp, "runA_interrupted")
        proc = subprocess.Popen(py + ["run_case.py", "--inputs", inp_long, out3], cwd=HERE,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(3.0)
        proc.send_signal(signal.SIGINT)
        proc.wait(timeout=120)
        with open(os.path.join(out3, "RESULT.json"), encoding="utf-8") as f:
            r3 = json.load(f)
        st = {k: v["status"] for k, v in r3["versions"].items()}
        check("interrupt: the run ends as PARTIAL, later versions recorded as not started, leaves still tile",
              st == {"naive": "PARTIAL", "ge": "PARTIAL", "ge0": "PARTIAL"} and r3["versions"]["ge"].get("not_started") is True
              and r3["versions"]["ge0"].get("not_started") is True
              and r3["versions"]["naive"]["leaves"]["OPEN_STOPPED"] > 0, json.dumps(st))

        # refusals (nothing is evaluated)
        out4 = os.path.join(tmp, "must_not_exist")
        p = run(py + ["run_case.py", "--inputs", "PLAN_INPUTS.json", out4])
        check("the runner refuses the Roche problem without --judge-execution and writes nothing",
              p.returncode != 0 and "refused" in p.stderr and not os.path.exists(out4))
        p = run(py + ["entrance_check.py", "--inputs", "SMOKE_INPUTS_A.json", "--record", os.path.join(tmp, "e1.json"),
                      "--code-commit", "none"])
        check("the entrance script refuses artificial inputs without --rehearsal", p.returncode != 0
              and not os.path.exists(os.path.join(tmp, "e1.json")))
        p = run(py + ["entrance_check.py", "--rehearsal", "--inputs", "PLAN_INPUTS.json", "--record",
                      os.path.join(tmp, "e2.json"), "--code-commit", "none"])
        check("the entrance script refuses --rehearsal with the Roche problem", p.returncode != 0
              and not os.path.exists(os.path.join(tmp, "e2.json")))
        reh = os.path.join(tmp, "rehearsal.json")
        p = run(py + ["entrance_check.py", "--rehearsal", "--inputs", "SMOKE_INPUTS_A.json", "--record", reh,
                      "--code-commit", "none"])
        ok = p.returncode == 0 and os.path.isfile(reh)
        if ok:
            with open(reh, encoding="utf-8") as f:
                rj = json.load(f)
            summary["rehearsal"] = {"checks": rj["checks"], "worst_values": rj["worst_values"]}
            ok = rj["rehearsal"] is True and len(rj["points"]) == 3
            p = run(py + ["entrance_check.py", "--rehearsal", "--inputs", "SMOKE_INPUTS_A.json", "--record", reh,
                          "--code-commit", "none"])
            ok = ok and p.returncode != 0
        check("entrance script mechanics (artificial coefficients, other points) and refusal to overwrite a record", ok)
        reh0 = os.path.join(tmp, "rehearsal_ge0.json")
        p = run(py + ["entrance_check.py", "--ge0", "--rehearsal", "--inputs", "SMOKE_INPUTS_A.json", "--record", reh0,
                      "--code-commit", "none"])
        ok = p.returncode == 0 and os.path.isfile(reh0)
        if ok:
            with open(reh0, encoding="utf-8") as f:
                rj = json.load(f)
            summary["rehearsal_ge0"] = {"checks": rj["checks"], "worst_values": rj["worst_values"]}
            ok = rj["rehearsal"] is True and rj["versions_measured"] == ["ge0"] and rj.get("record_only") is True
        p = run(py + ["entrance_check.py", "--ge0", "--inputs", "SMOKE_INPUTS_A.json", "--record",
                      os.path.join(tmp, "e3.json"), "--code-commit", "none"])
        ok = ok and p.returncode != 0 and not os.path.exists(os.path.join(tmp, "e3.json"))
        check("entrance script, ge0 mode: mechanics with artificial coefficients; artificial inputs refused without --rehearsal", ok)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    committed = os.path.join(HERE, "SMOKE_RECORD.json")
    if os.path.isfile(committed) and os.path.abspath(args.record) != committed:
        with open(committed, encoding="utf-8") as f:
            ref = json.load(f)
        same = all(summary.get(tag, {}).get("digest") == ref["runs"][tag]["digest"] for tag in ("A", "B"))
        check("this machine reproduces the ledger contents and K box records of SMOKE_RECORD.json (three versions)", same)

    files = ["src/roche_kernel.c", "run_case.py", "verify_certificate.py", "entrance_check.py", "smoke_checks.py",
             "PLAN_INPUTS.json", "PLAN_ADDENDUM.json", "SMOKE_INPUTS_A.json", "SMOKE_INPUTS_B.json",
             "SMOKE_REFERENCE_7e8815a.json", "reference/roche_kernel_first.c"]
    record = {"schema": 1, "state": "DIAGNOSTIC_ONLY",
              "note": "the maker's own checks with artificial coefficients; the Roche problem (3, 1) is not evaluated; not an audit",
              "date": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "all_ok": all(r["ok"] for r in RESULTS),
              "checks": RESULTS, "runs": summary,
              "sha256": {n: sha256_file(os.path.join(HERE, n)) for n in files},
              "kernel_library_sha256": sha256_file(LIB), "platform": platform.platform(),
              "python": platform.python_version(), "seconds": round(time.time() - t_start, 1)}
    with open(args.record, "w", encoding="utf-8") as f:
        json.dump(record, f, indent=2)
        f.write("\n")
    n_bad = sum(1 for r in RESULTS if not r["ok"])
    print(f"{len(RESULTS) - n_bad}/{len(RESULTS)} checks hold")
    sys.exit(0 if n_bad == 0 else 1)


if __name__ == "__main__":
    main()
