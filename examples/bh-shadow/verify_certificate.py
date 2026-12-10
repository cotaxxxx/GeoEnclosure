#!/usr/bin/env python3
"""Re-reading of a ledger by another route (PLAN.md section 8).  Does not use the kernel.

Integer fixed-point intervals (2^-BITS), the expanded polynomial R (DERIVATION.md section 9), own bisection.

  python3 -B verify_certificate.py --problem A --jobs 4 RUN_DIR/LEDGER_ge.jsonl.gz OUT.json
"""
import argparse
import gzip
import json
import math
import multiprocessing
import os
import sys
import time
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
C = {}                                   # configuration, filled by setup()


def setup(inputs, problem):
    with open(inputs, encoding="utf-8") as f:
        r = json.load(f)
    spec = r["problem"] if problem == "real" else r["artificial"]["problems"][problem]
    ck = r["checker"]
    bits = ck["fixed_point_bits"]
    one = 1 << bits
    q = Fr(spec["q"])
    C.update(bits=bits, one=one, q=q, qi=ipt(q, one), eps=Fr(r["epsilon_band"]),
             root=((Fr(r["root_box"]["a_min"]), Fr(spec["a_max"])), tuple(Fr(v) for v in r["root_box"]["alpha"]),
                   tuple(Fr(v) for v in r["root_box"]["beta"])),
             sub_max=ck["sub_levels_max"], pieces_max=ck["scan_pieces_max"],
             wmin=int(Fr(ck["scan_piece_width_min"]) * one), rfar=Fr(r["r_far"]),
             c3=float(Fr(r["ge"]["witness_c3_factor"])))


# ---------------------------------------------------------------- fixed-point intervals: (lo, hi) integers

def fl(x, one):
    return (x.numerator * one) // x.denominator


def ce(x, one):
    return -((-x.numerator * one) // x.denominator)


def ipt(x, one=None):
    one = one or C["one"]
    return (fl(x, one), ce(x, one))


def iv(lo, hi):
    return (fl(lo, C["one"]), ce(hi, C["one"]))


def add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def sub(a, b):
    return (a[0] - b[1], a[1] - b[0])


def mul(a, b):
    n = C["bits"]
    p = (a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1])
    return (min(p) >> n, -((-max(p)) >> n))


def sqr(a):
    n = C["bits"]
    l, h = a[0] * a[0], a[1] * a[1]
    if a[0] >= 0:
        return (l >> n, -((-h) >> n))
    if a[1] <= 0:
        return (h >> n, -((-l) >> n))
    return (0, -((-max(l, h)) >> n))


def scal(c, a):
    return (c * a[0], c * a[1]) if c >= 0 else (c * a[1], c * a[0])


def R_poly(r, a, al, eta):
    """R = r^4 + (a^2 - al^2 - eta) r^2 + 2 (eta + (al+a)^2) r - a^2 eta - q (eta + (al+a)^2)."""
    a2, r2 = sqr(a), sqr(r)
    K = add(eta, sqr(add(a, al)))
    t = add(sqr(r2), mul(sub(sub(a2, sqr(al)), eta), r2))
    t = add(t, scal(2, mul(K, r)))
    return sub(sub(t, mul(a2, eta)), mul(C["qi"], K))


def dR_dal(r, a, al):
    w = add(a, al)
    return sub(add(scal(-2, mul(al, sqr(r))), scal(4, mul(w, r))), scal(2, mul(C["qi"], w)))


def dR_da(r, a, al, eta):
    w = add(a, al)
    t = add(scal(2, mul(a, sqr(r))), scal(4, mul(w, r)))
    return sub(sub(t, scal(2, mul(a, eta))), scal(2, mul(C["qi"], w)))


def dR_dr(r, a, al, eta):
    K = add(eta, sqr(add(a, al)))
    t = scal(4, mul(sqr(r), r))
    return add(add(t, scal(2, mul(sub(sub(sqr(a), sqr(al)), eta), r))), scal(2, K))


def T_far(s, a, al, eta):
    """R / r^4 at s = 1/r, with xi = -alpha."""
    one = (C["one"], C["one"])
    s2 = sqr(s)
    w = add(a, al)
    u = add(one, mul(mul(a, w), s2))
    v = add(sub(one, scal(2, s)), mul(add(sqr(a), C["qi"]), s2))
    return sub(sqr(u), mul(mul(v, s2), add(eta, sqr(w))))


def isqrt_floor(v):
    """floor(sqrt(v / one) * one) for a fixed-point v >= 0."""
    return math.isqrt(v * C["one"])


def isqrt_ceil(v):
    s = math.isqrt(v * C["one"])
    return s if s * s == v * C["one"] else s + 1


def mid(a):
    m = (a[0] + a[1]) >> 1
    return (m, m)


def R_mean(r, a, al, eta, with_r):
    """Mean-value enclosure of R over r x a x alpha (centre = midpoints)."""
    ac, alc = mid(a), mid(al)
    rc = mid(r) if with_r else r
    val = R_poly(rc, ac, alc, eta)
    if with_r:
        val = add(val, mul(dR_dr(r, a, al, eta), sub(r, rc)))
    val = add(val, mul(dR_da(r, a, al, eta), sub(a, ac)))
    return add(val, mul(dR_dal(r, a, al), sub(al, alc)))


def pos(X, eta):
    """POS(X, eta): R > 0 for every r >= r_+ and every point of X.  X = (a, alpha) fixed-point intervals."""
    a, al = X
    one = C["one"]
    v = one - sqr(a)[1] - C["qi"][1]
    r0 = one + (isqrt_floor(v) if v > 0 else 0)
    far = fl(C["rfar"], one)
    if T_far((0, ce(1 / C["rfar"], one)), a, al, eta)[0] <= 0:
        return False
    stack = [(r0, far)]
    pieces = 0
    while stack:
        lo, hi = stack.pop()
        pieces += 1
        if pieces > C["pieces_max"]:
            return False
        if R_mean((lo, hi), a, al, eta, True)[0] > 0:
            continue
        if hi - lo < C["wmin"]:
            return False
        m = (lo + hi) >> 1
        stack.append((m, hi))
        stack.append((lo, m))
    return True


def neg(X, eta, rstar):
    """NEG(X, eta, r*): r* > r_+ and R(r*) < 0 on X.  rstar: rational."""
    a, al = X
    one = C["one"]
    v = one - sqr(a)[0] - C["qi"][0]
    if v <= 0:
        return False
    r = ipt(rstar)
    if r[0] <= one + isqrt_ceil(v):
        return False
    return R_mean(r, a, al, eta, False)[1] < 0


def candidates(Xq):
    """Own floating-point proposals for a witness at the centre of the box (not rigorous)."""
    q = float(C["q"])
    am, alm = float((Xq[0] + Xq[1]) / 2), float((Xq[2] + Xq[3]) / 2)
    A = am * am + q
    if A >= 1.0:
        return []
    kf = math.sqrt(1.0 - A)
    rp, w = 1.0 + kf, am + alm
    s = rp * rp + am * w
    out = []
    if s > 0.0:
        lo, hi = rp, 64.0
        for _ in range(70):
            m = 0.5 * (lo + hi)
            if m ** 3 - 3.0 * m * m + 2.0 * A * m - am * w * (m - 1.0) < 0.0:
                lo = m
            else:
                hi = m
        out.append(0.5 * (lo + hi))
    elif s < 0.0:
        out.append(math.sqrt(-am * w))
    out.append(1.0 + C["c3"] * kf)
    out.append(1.0 + 2.0 * kf)
    return [Fr(c) for c in out if math.isfinite(c)]


def fx(Xq):
    return (iv(Xq[0], Xq[1]), iv(Xq[2], Xq[3]))


def halves(Xq):
    """Own bisection: the side that is wider relative to the root box."""
    ra, rl = C["root"][0], C["root"][1]
    if (Xq[1] - Xq[0]) / (ra[1] - ra[0]) >= (Xq[3] - Xq[2]) / (rl[1] - rl[0]):
        m = (Xq[0] + Xq[1]) / 2
        return (Xq[0], m, Xq[2], Xq[3]), (m, Xq[1], Xq[2], Xq[3])
    m = (Xq[2] + Xq[3]) / 2
    return (Xq[0], Xq[1], Xq[2], m), (Xq[0], Xq[1], m, Xq[3])


def pos_rec(Xq, eta, depth, stat):
    stat["pos_calls"] += 1
    if pos(fx(Xq), eta):
        return True
    if depth >= C["sub_max"]:
        return False
    stat["sub_boxes"] += 2
    return all(pos_rec(h, eta, depth + 1, stat) for h in halves(Xq))


def neg_rec(Xq, eta, wit, depth, stat):
    stat["neg_calls"] += 1
    X = fx(Xq)
    for c in ([wit] if wit else []) + candidates(Xq):
        if neg(X, eta, c):
            return True
    if depth >= C["sub_max"]:
        return False
    stat["sub_boxes"] += 2
    return all(neg_rec(h, eta, wit, depth + 1, stat) for h in halves(Xq))


def needs(kind, e1, e2):
    """(eta for POS or None, eta for NEG or None) for a leaf with beta^2 in [e1, e2]."""
    if kind == "I":
        return e2, None
    if kind == "O":
        return None, e1
    return e2 - C["eps"], e1 + C["eps"]


def check_group(group):
    """One (a, alpha) cell with its leaves [(kind, e1, e2, wit)].  Returns per-leaf results and statistics."""
    Xq, leaves = group
    stat = {"pos_calls": 0, "neg_calls": 0, "sub_boxes": 0}
    req = [needs(k, e1, e2) for k, e1, e2, _ in leaves]
    pmax = max((p for p, _ in req if p is not None), default=None)
    nmin = min((n for _, n in req if n is not None), default=None)
    wit = next((w for _, _, _, w in leaves if w), None)
    # R decreases in eta where Delta > 0: POS passes to smaller eta, NEG to larger eta (DERIVATION 6)
    pos_all = pmax is not None and pos_rec(Xq, ipt(pmax), 0, stat)
    neg_all = nmin is not None and neg_rec(Xq, ipt(nmin), wit, 0, stat)
    out = []
    centre = ((Xq[0] + Xq[1]) / 2,) * 2 + ((Xq[2] + Xq[3]) / 2,) * 2
    for (kind, e1, e2, w), (p, n) in zip(leaves, req):
        okp = p is None or pos_all or pos_rec(Xq, ipt(p), 0, stat)
        okn = n is None or neg_all or neg_rec(Xq, ipt(n), w, 0, stat)
        res = "read" if okp and okn else "unread"
        if res == "unread":
            if kind == "I" and any(neg(fx(centre), ipt(e2), c) for c in candidates(centre)):
                res = "opposite"
            if kind == "O" and pos(fx(centre), ipt(e1)):
                res = "opposite"
        out.append((kind, res))
    return out, stat


# ---------------------------------------------------------------- ledger, tiling

def bounds(dim, k, j):
    lo, hi = C["root"][dim]
    w = hi - lo
    return lo + w * Fr(j, 1 << k), lo + w * Fr(j + 1, 1 << k)


def path(cells):
    """Bisection path of a box ((k, j), ...) under the rule: smallest level first, ties by index."""
    cur = [0] * len(cells)
    bits = []
    while any(c < k for c, (k, _) in zip(cur, cells)):
        i = min(range(len(cells)), key=lambda t: (cur[t], t))
        k, j = cells[i]
        if cur[i] >= k:
            return None
        bits.append("1" if (j >> (k - cur[i] - 1)) & 1 else "0")
        cur[i] += 1
    return "".join(bits)


def tiling(boxes):
    """True iff the boxes (bisection paths) are pairwise disjoint and fill the root box."""
    paths = []
    for b in boxes:
        if any(not (0 <= j < (1 << k)) for k, j in b):
            return False
        p = path(b)
        if p is None:
            return False
        paths.append(p)
    paths.sort()
    for x, y in zip(paths, paths[1:]):
        if y.startswith(x):
            return False
    return sum(Fr(1, 1 << len(p)) for p in paths) == 1


def load(ledger):
    """Groups by (a, alpha) cell; also returns tiling verdicts."""
    groups = {}
    boxes = set()
    chains = {}
    three = None
    bmax = C["root"][2][1]
    with gzip.open(ledger, "rt") as f:
        for line in f:
            row = json.loads(line)
            kind, ka, ja, kl, jl, kb, jb, blo, bhi, wit = row[:10]
            is3 = kb >= 0
            assert three in (None, is3)
            three = is3
            b1, b2 = Fr(float.fromhex(blo)), Fr(float.fromhex(bhi))
            cell = (ka, ja, kl, jl)
            if is3:
                assert (b1, b2) == bounds(2, kb, jb)
                boxes.add(((ka, ja), (kl, jl), (kb, jb)))
            else:
                boxes.add(((ka, ja), (kl, jl)))
                chains.setdefault(cell, []).append((b1, b2))
            if kind in "IOB":
                w = Fr(float.fromhex(wit))
                groups.setdefault(cell, []).append((kind, b1 * b1, b2 * b2, w if w > 0 else None))
    chain_ok = True
    for ch in chains.values():
        ch.sort()
        if ch[0][0] != 0 or ch[-1][1] != bmax or any(x[1] != y[0] for x, y in zip(ch, ch[1:])):
            chain_ok = False
    out = []
    for (ka, ja, kl, jl), leaves in groups.items():
        Xq = bounds(0, ka, ja) + bounds(1, kl, jl)
        out.append((Xq, leaves))
    return out, {"boxes": len(boxes), "disjoint_and_filling": tiling(boxes), "beta_chains_ok": chain_ok,
                 "three_dimensional": bool(three)}


def work(chunk):
    return [check_group(g) for g in chunk]


def verify(inputs, problem, ledger, jobs=1):
    setup(inputs, problem)
    t0 = time.time()
    groups, til = load(ledger)
    chunks = [groups[i:i + 64] for i in range(0, len(groups), 64)]
    if jobs > 1 and len(chunks) > 1:
        with multiprocessing.Pool(jobs, initializer=setup, initargs=(inputs, problem)) as pool:
            results = pool.map(work, chunks, chunksize=1)
    else:
        results = [work(c) for c in chunks]
    counts = {k: {"read": 0, "unread": 0, "opposite": 0} for k in ("IN", "OUT", "BAND")}
    stat = {"pos_calls": 0, "neg_calls": 0, "sub_boxes": 0}
    name = {"I": "IN", "O": "OUT", "B": "BAND"}
    for chunk in results:
        for out, st in chunk:
            for kind, res in out:
                counts[name[kind]][res] += 1
            for k in stat:
                stat[k] += st[k]
    unread = sum(c["unread"] for c in counts.values())
    opposite = sum(c["opposite"] for c in counts.values())
    tiling_ok = til["disjoint_and_filling"] and til["beta_chains_ok"]
    verdict = "INCONSISTENT" if opposite else ("AGREES" if unread == 0 and tiling_ok else "NOT_ALL_READ")
    return {"schema": 1, "state": "DIAGNOSTIC_ONLY", "problem": problem, "ledger": os.path.basename(ledger),
            "verdict": verdict, "leaves": counts, "unread": unread, "opposite": opposite, "tiling": til,
            "cells": len(groups), "statistics": stat, "fixed_point_bits": C["bits"], "jobs": jobs,
            "elapsed_s": round(time.time() - t0, 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=os.path.join(HERE, "PLAN_INPUTS.json"))
    ap.add_argument("--problem", required=True)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("ledger")
    ap.add_argument("out")
    args = ap.parse_args()
    if os.path.exists(args.out):
        sys.exit(f"refused: {args.out} already exists")
    res = verify(args.inputs, args.problem, args.ledger, args.jobs)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
        f.write("\n")
    print(json.dumps({k: res[k] for k in ("verdict", "leaves", "unread", "opposite", "tiling", "elapsed_s")}))


if __name__ == "__main__":
    main()
