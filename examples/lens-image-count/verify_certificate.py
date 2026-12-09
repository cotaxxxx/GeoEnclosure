#!/usr/bin/env python3
"""Independent re-reading of a run directory of the lens image-count example.

Does not import the runner or the kernel and uses no floating point.  From the
ledgers alone it rebuilds

 1. the tiling of the root box by the leaves (exact),
 2. the classification of every leaf (band / side of the boundaries / table value; exact),
 3. the image count of every DEC leaf, in 2^-120 fixed-point integer interval
    arithmetic, with its own trigonometric table (integer square roots, midpoint
    formula), another arrangement of the formulas (double angles taken from the
    table), its own subdivision of the circle, and, when needed, its own bisection
    of the leaf (at most 3 times per direction),
 4. at the midpoint parameter of every DEC leaf, the Krawczyk condition for the lens
    equation as written, one small box per counted image (not through Lemma E),
 5. the agreement of overlapping DEC leaves of different versions, and of the
    numbers with RESULT.json.

Usage:  python3 -I -B verify_certificate.py [--jobs N] RUN_DIRECTORY
Writes INDEPENDENT_CHECK.json into the run directory.  Exit status 0 only when
nothing was found different and every DEC leaf was read.

This is a re-reading by the maker's own code.  It is not an audit.
"""
import argparse
import gzip
import hashlib
import json
import os
import sys
import time
from fractions import Fraction as Fr
from math import isqrt

BITS = 120
ONE = 1 << BITS
TL = 20                      # own table level: angles 2 pi k / 2^20
TN = 1 << TL
TQ = TN >> 2
START_LEVEL = 3
LEAF_REFINE = 3
EVAL_CAP = 6000
DIRS = ("gamma", "y1", "y2")
TABLE = {(True, True): 4, (False, True): 2, (True, False): 3, (False, False): 1}


class Different(Exception):
    """The record contradicts what is read here."""


# ---------------------------------------------------------------- fixed-point intervals

def cdiv(a, b):
    return -((-a) // b)


def fx(x):
    """Enclosure of a rational number."""
    x = Fr(x)
    return (x.numerator * ONE // x.denominator, cdiv(x.numerator * ONE, x.denominator))


def add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def sub(a, b):
    return (a[0] - b[1], a[1] - b[0])


def neg(a):
    return (-a[1], -a[0])


def mul(a, b):
    p = (a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1])
    return (min(p) >> BITS, -((-max(p)) >> BITS))


def sqr(a):
    l, h = a[0] * a[0], a[1] * a[1]
    if a[0] >= 0:
        return (l >> BITS, -((-h) >> BITS))
    if a[1] <= 0:
        return (h >> BITS, -((-l) >> BITS))
    return (0, -((-max(l, h)) >> BITS))


def div(a, b):
    assert b[0] > 0 or b[1] < 0
    q = []
    for x in a:
        for y in b:
            n = x * ONE
            q.append(n // y)
            q.append(cdiv(n, y))
    return (min(q), max(q))


def sqrt(a):
    assert a[0] >= 0
    lo = isqrt(a[0] * ONE)
    hi = isqrt(a[1] * ONE)
    if hi * hi != a[1] * ONE:
        hi += 1
    return (lo, hi)


def half(a):
    return (a[0] >> 1, -((-a[1]) >> 1))


def hull(a, b):
    return (min(a[0], b[0]), max(a[1], b[1]))


def sign(a):
    return 1 if a[0] > 0 else (-1 if a[1] < 0 else 0)


def mid(a):
    return (a[0] + a[1]) >> 1


FONE = (ONE, ONE)
FZERO = (0, 0)

# ---------------------------------------------------------------- trigonometric table

_first = {0: (FONE, FZERO), TQ: (FZERO, FONE)}


def first_quadrant(r):
    """(cos, sin) at the angle 2 pi r / 2^20, 0 <= r <= 2^18: e((a+b)/2) = (e(a) + e(b)) / |e(a) + e(b)|."""
    got = _first.get(r)
    if got is not None:
        return got
    t = r & -r
    ca, sa = first_quadrant(r - t)
    cb, sb = first_quadrant(r + t)
    sx, sy = add(ca, cb), add(sa, sb)
    n = sqrt(add(sqr(sx), sqr(sy)))
    c = (max(sx[0] * ONE // n[1], 0), min(cdiv(sx[1] * ONE, n[0]), ONE))
    s = (max(sy[0] * ONE // n[1], 0), min(cdiv(sy[1] * ONE, n[0]), ONE))
    _first[r] = (c, s)
    return c, s


def trig(k, q):
    """(cos, sin) at the index k, seen from the quadrant q (k - q TQ in 0..TQ)."""
    c, s = first_quadrant(k - q * TQ)
    if q == 0:
        return c, s
    if q == 1:
        return neg(s), c
    if q == 2:
        return neg(c), neg(s)
    return s, neg(c)


def trig_point(k):
    k %= TN
    return trig(k, k // TQ)


def trig_arc(k0, length):
    """Hulls of cos and sin over [k0, k0 + length]; the arc lies in one quadrant."""
    k0 %= TN
    q = k0 // TQ
    assert k0 + length <= (q + 1) * TQ
    c0, s0 = trig(k0, q)
    c1, s1 = trig(k0 + length, q)
    return hull(c0, c1), hull(s0, s1)


# ---------------------------------------------------------------- the problem

class Problem:
    def __init__(self, result):
        self.u, self.v = Fr(result["problem"]["u"]), Fr(result["problem"]["v"])
        self.lo = [Fr(result["root_box"][d][0]) for d in DIRS]
        self.hi = [Fr(result["root_box"][d][1]) for d in DIRS]
        self.width = [h - l for l, h in zip(self.lo, self.hi)]
        self.active = [j for j in range(3) if self.width[j] > 0]
        self.eta = Fr(result["eta"])
        self.fu, self.fv = fx(self.u), fx(self.v)
        self.fumv, self.fupv, self.fvmu = fx(self.u - self.v), fx(self.u + self.v), fx(self.v - self.u)

    def bounds(self, box):
        out = []
        for j in range(3):
            k, i = box[2 * j], box[2 * j + 1]
            if not (0 <= i < (1 << k)) or (self.width[j] == 0 and k != 0):
                raise Different(f"box {box} is not a box of the tree")
            out.append(self.lo[j] + self.width[j] * i / (1 << k))
            out.append(self.lo[j] + self.width[j] * (i + 1) / (1 << k))
        return out

    def parent(self, box):
        best = None
        for j in self.active:
            if box[2 * j] > 0 and (best is None or box[2 * j] >= box[2 * best]):
                best = j
        if best is None:
            return None
        p = list(box)
        p[2 * best] -= 1
        p[2 * best + 1] >>= 1
        return tuple(p)

    def valid(self, box):
        """The split rule gives depths that are non-increasing along gamma, y1, y2 and differ by at most 1."""
        ks = [box[2 * j] for j in self.active]
        return all(a >= b for a, b in zip(ks, ks[1:])) and (not ks or ks[0] - ks[-1] <= 1)

    def volume(self, box):
        return Fr(1, 1 << sum(box[2 * j] for j in self.active))

    # exact classification, written with integers (numerators over a common denominator)
    def below_astroid(self, g, y1, y2, lam):
        """-1, 0, +1 as lambda_A <, =, > lam (5.2)."""
        den = 1
        for x in (g, y1, y2, lam, self.u, self.v):
            den = den * x.denominator // _gcd(den, x.denominator)
        G, A, B, L, U, V = (int(x * den) for x in (g, y1, y2, lam, self.u, self.v))
        # everything scaled by den^2: K = lam kappa, a = q y1, b = p y2
        K = L * ((U - V) * den + (U + V) * G)        # den^3 scale -> compare consistently below
        a = (den + G) * A * den
        b = (den - G) * B * den
        t1 = K * K - a * a - b * b
        t2 = t1 ** 3 - 27 * K * K * a * a * b * b
        if t1 > 0 and t2 > 0:
            return -1
        if t1 >= 0 and t2 == 0:
            return 0
        return 1

    def below_cut(self, y1, y2, lam):
        s = (y1 / self.u) ** 2 + (y2 / self.v) ** 2 - lam * lam
        return (s > 0) - (s < 0)

    def classify(self, b):
        g0, g1, a0, a1, b0, b1 = b
        e = self.eta
        if self.below_astroid(g1, a0, b0, 1 - e) > 0 and self.below_astroid(g0, a1, b1, 1 + e) < 0:
            return ("BAND", "A")
        if self.below_cut(a0, b0, 1 - e) > 0 and self.below_cut(a1, b1, 1 + e) < 0:
            return ("BAND", "C")
        a_in = self.below_astroid(g0, a1, b1, Fr(1)) < 0
        a_out = self.below_astroid(g1, a0, b0, Fr(1)) > 0
        c_in = self.below_cut(a1, b1, Fr(1)) < 0
        c_out = self.below_cut(a0, b0, Fr(1)) > 0
        if not (a_in or a_out) or not (c_in or c_out):
            return ("SPLIT",)
        return ("COUNT", TABLE[(a_in, c_in)])

    # ---- enclosures on an arc (another arrangement than the runner: double angles from the table)
    def setup(self, b):
        G, Y1, Y2 = (fx(b[0])[0], fx(b[1])[1]), (fx(b[2])[0], fx(b[3])[1]), (fx(b[4])[0], fx(b[5])[1])
        kap = add(self.fumv, mul(self.fupv, G))
        return (G, Y1, Y2, kap, mul(add(FONE, G), Y1), mul(sub(FONE, G), Y2))

    def arc_values(self, ctx, lev, idx):
        G, Y1, Y2, kap, qY1, pY2 = ctx
        length = 1 << (TL - lev)
        k0 = idx * length
        C, S = trig_arc(k0, length)
        C2, S2 = trig_arc(2 * k0, 2 * length)
        phi = sub(add(half(mul(kap, S2)), mul(qY1, S)), mul(pY2, C))
        dphi = add(add(mul(kap, C2), mul(qY1, C)), mul(pY2, S))
        rho = add(add(add(self.fu, half(mul(self.fvmu, sub(FONE, C2)))), mul(Y1, C)), mul(Y2, S))
        return phi, dphi, rho

    def point_values(self, ctx, k):
        G, Y1, Y2, kap, qY1, pY2 = ctx
        C, S = trig_point(k)
        C2, S2 = trig_point(2 * k)
        phi = sub(add(half(mul(kap, S2)), mul(qY1, S)), mul(pY2, C))
        rho = add(add(add(self.fu, half(mul(self.fvmu, sub(FONE, C2)))), mul(Y1, C)), mul(Y2, S))
        return phi, rho, C, S

    # ---- the count on a parameter box
    def count(self, b):
        """Returns (N, N_Phi, N_minus, gaps) or None.  gaps: (first index, last index, sign of rho) at level TL."""
        ctx = self.setup(b)
        cells = [[START_LEVEL, i, None, 0, 0] for i in range(1 << START_LEVEL)]   # lev, idx, label, dsign, rsign
        evals = 0
        while True:
            for c in cells:
                if c[2] is None:
                    evals += 1
                    if evals > EVAL_CAP:
                        return None
                    phi, dphi, rho = self.arc_values(ctx, c[0], c[1])
                    c[2] = sign(phi)                       # +-1: Z arc; 0: not decided
                    c[3] = sign(dphi) if c[2] == 0 else 0
                    c[4] = sign(rho)
            n = len(cells)
            zs = [i for i in range(n) if cells[i][2] != 0]
            split = set()
            gaps = []
            if not zs:
                split = set(range(n))
            else:
                for a, i in enumerate(zs):
                    j = zs[(a + 1) % len(zs)]
                    between = [(i + 1 + t) % n for t in range((j - i - 1) % n)] if len(zs) > 1 else \
                              [(i + 1 + t) % n for t in range(n - 1)]
                    change = cells[i][2] != cells[j][2]
                    if change and not between:
                        raise Different("two adjacent arcs carry opposite signs of Phi")
                    gaps.append((between, change, cells[i][2]))
                nchg = sum(1 for g in gaps if g[1])
                if nchg > 4:
                    raise Different("more than four sign changes of Phi")
                if nchg != 4:
                    # Lemma M needs every arc to be Z or M
                    und = [i for i in range(n) if cells[i][2] == 0 and cells[i][3] == 0]
                    if und:
                        split.update(und)
                    else:
                        if nchg == 0:
                            raise Different("Phi keeps one sign on the whole circle")
                        for between, change, left in gaps:
                            ds = {cells[i][3] for i in between}
                            if len(ds) > 1:
                                raise Different("adjacent monotone arcs with opposite signs of the derivative")
                            if change and ds and ds.pop() != -left:
                                raise Different("monotone run against the signs at its ends")
                if not split:
                    for between, change, _ in gaps:
                        if change:
                            rs = {cells[i][4] for i in between}
                            if rs != {1} and rs != {-1}:
                                split.update(between)
            if not split:
                out = []
                for between, change, _ in gaps:
                    if change:
                        k0 = cells[between[0]][1] << (TL - cells[between[0]][0])
                        k1 = (cells[between[-1]][1] + 1) << (TL - cells[between[-1]][0])
                        out.append((k0, k1, cells[between[0]][4]))
                nimg = sum(1 for g in out if g[2] > 0)
                return nimg, len(out), len(out) - nimg, out
            if all(cells[i][0] >= TL for i in split):
                return None
            new = []
            for i, c in enumerate(cells):
                if i in split and c[0] < TL:
                    new.append([c[0] + 1, 2 * c[1], None, 0, 0])
                    new.append([c[0] + 1, 2 * c[1] + 1, None, 0, 0])
                else:
                    new.append(c)
            cells = new

    # ---- the equation as written, at a point of the parameter space
    def written_F(self, par, X1, X2):
        G, Y1, Y2 = par
        r = sqrt(add(sqr(X1), sqr(X2)))
        f1 = sub(sub(mul(sub(FONE, G), X1), mul(self.fu, div(X1, r))), Y1)
        f2 = sub(sub(mul(add(FONE, G), X2), mul(self.fv, div(X2, r))), Y2)
        return f1, f2

    def written_J(self, par, X1, X2):
        G, Y1, Y2 = par
        r2 = add(sqr(X1), sqr(X2))
        r3 = mul(sqrt(r2), r2)
        x12 = div(mul(X1, X2), r3)
        return (sub(sub(FONE, G), mul(self.fu, div(sqr(X2), r3))), mul(self.fu, x12),
                mul(self.fv, x12), sub(add(FONE, G), mul(self.fv, div(sqr(X1), r3))))

    def written_check(self, point, gaps):
        """Number of images confirmed by the Krawczyk condition for the equation as written, and their boxes."""
        par = tuple(fx(x) for x in point)
        ctx = self.setup((point[0], point[0], point[1], point[1], point[2], point[2]))
        G, Y1, Y2 = par
        boxes = []
        for k0, k1, rs in gaps:
            if rs <= 0:
                continue
            if k1 <= k0:
                k1 += TN
            s0 = sign(self.point_values(ctx, k0)[0])
            lo, hi = k0, k1
            while hi - lo > 1 and s0 != 0:
                m = (lo + hi) // 2
                sm = sign(self.point_values(ctx, m)[0])
                if sm == 0:
                    lo = hi = m
                elif sm == s0:
                    lo = m
                else:
                    hi = m
            km = lo if s0 != 0 else k0
            _, rho, C, S = self.point_values(ctx, km)
            c, s = mid(C), mid(S)
            p, q = ONE - mid(G), ONE + mid(G)
            dd = (p * c * c + q * s * s) >> (2 * BITS)
            r = mid(rho) * ONE // dd
            x1, x2 = (r * c) >> BITS, (r * s) >> BITS
            ok = False
            Y = None
            for _ in range(8):                              # Newton with point values (guidance)
                f1, f2 = self.written_F(par, (x1, x1), (x2, x2))
                J = [mid(t) for t in self.written_J(par, (x1, x1), (x2, x2))]
                det = (J[0] * J[3] - J[1] * J[2]) >> BITS
                if det == 0:
                    break
                Y = (J[3] * ONE // det, -J[1] * ONE // det, -J[2] * ONE // det, J[0] * ONE // det)
                d1 = (Y[0] * mid(f1) + Y[1] * mid(f2)) >> BITS
                d2 = (Y[2] * mid(f1) + Y[3] * mid(f2)) >> BITS
                x1, x2 = x1 - d1, x2 - d2
            if Y is not None:
                for e in (30, 40, 20, 50):
                    rad = ONE >> e
                    X1, X2 = (x1 - rad, x1 + rad), (x2 - rad, x2 + rad)
                    if X1[0] <= 0 <= X1[1] and X2[0] <= 0 <= X2[1]:
                        continue
                    f1, f2 = self.written_F(par, (x1, x1), (x2, x2))
                    J = self.written_J(par, X1, X2)
                    Yi = [(y, y) for y in Y]
                    Z = (-rad, rad)
                    m11 = sub(FONE, add(mul(Yi[0], J[0]), mul(Yi[1], J[2])))
                    m12 = neg(add(mul(Yi[0], J[1]), mul(Yi[1], J[3])))
                    m21 = neg(add(mul(Yi[2], J[0]), mul(Yi[3], J[2])))
                    m22 = sub(FONE, add(mul(Yi[2], J[1]), mul(Yi[3], J[3])))
                    K1 = add(sub((x1, x1), add(mul(Yi[0], f1), mul(Yi[1], f2))), add(mul(m11, Z), mul(m12, Z)))
                    K2 = add(sub((x2, x2), add(mul(Yi[2], f1), mul(Yi[3], f2))), add(mul(m21, Z), mul(m22, Z)))
                    if K1[0] > X1[0] and K1[1] < X1[1] and K2[0] > X2[0] and K2[1] < X2[1]:
                        ok = True
                        boxes.append((X1, X2))
                        break
            if not ok:
                return None
        for i in range(len(boxes)):                          # distinct images: the boxes are disjoint
            for j in range(i):
                a, b = boxes[i], boxes[j]
                if not (a[0][1] < b[0][0] or b[0][1] < a[0][0] or a[1][1] < b[1][0] or b[1][1] < a[1][0]):
                    return None
        return len(boxes)


def _gcd(a, b):
    while b:
        a, b = b, a % b
    return a


# ---------------------------------------------------------------- reading one DEC leaf

_PROBLEM = None


def _init(result):
    global _PROBLEM
    _PROBLEM = Problem(result)


def read_leaf(item):
    """Returns (code, pieces, evaluated own bisections).  code: C confirmed, D different, U unread,
    W the equation as written was not confirmed at the midpoint, T the table value differs."""
    box, n = item
    P = _PROBLEM
    try:
        b = P.bounds(box)
        cls = P.classify(b)
        if cls[0] != "COUNT":
            return ("D", 0, "a DEC leaf that is a band leaf or straddles a boundary")
        if cls[1] != n:
            return ("T", 0, f"N = {n}, table {cls[1]}")
        stack = [(b, [0, 0, 0])]
        pieces = 0
        unread = False
        while stack:
            bb, depth = stack.pop()
            got = P.count(bb)
            if got is not None:
                pieces += 1
                if got[0] != n:
                    return ("D", pieces, f"N = {n} in the ledger, {got[0]} read here")
                continue
            # own bisection: widest relative direction first, at most LEAF_REFINE times per direction
            best = None
            for j in P.active:
                if depth[j] < LEAF_REFINE and (best is None or depth[j] < depth[best]):
                    best = j
            if best is None:
                unread = True
                pieces += 1
                continue
            m = (bb[2 * best] + bb[2 * best + 1]) / 2
            for half_box in ((bb[2 * best], m), (m, bb[2 * best + 1])):
                nb = list(bb)
                nb[2 * best], nb[2 * best + 1] = half_box
                nd = list(depth)
                nd[best] += 1
                stack.append((nb, nd))
        if unread:
            return ("U", pieces, "")
        point = ((b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2)
        got = P.count((point[0], point[0], point[1], point[1], point[2], point[2]))
        if got is None or got[0] != n:
            return ("W", pieces, "the count at the midpoint was not read")
        w = P.written_check(point, got[3])
        if w != n:
            return ("W", pieces, f"Krawczyk condition for the equation as written: {w} of {n}")
        return ("C", pieces, "")
    except Different as e:
        return ("D", 0, str(e))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_ledger(path):
    rows = []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            rows.append(json.loads(line))
    return rows


def check_version(P, rows, recorded, pool, log):
    out = {"leaves": len(rows)}
    kinds = {}
    boxes = {}
    vol = Fr(0)
    problems = []
    dec = []
    band_bad = 0
    for row in rows:
        box, kind = tuple(row[:6]), row[6]
        kinds[kind] = kinds.get(kind, 0) + 1
        try:
            b = P.bounds(box)
        except Different as e:
            problems.append(str(e))
            continue
        if not P.valid(box) or box in boxes:
            problems.append(f"box {list(box)} is repeated or not a box of the tree")
            continue
        boxes[box] = kind
        vol += P.volume(box)
        if kind == "B":
            cls = P.classify(b)
            if cls[0] != "BAND":
                band_bad += 1
        elif kind == "D":
            dec.append((box, row[7]))
    nested = 0
    for box in boxes:                      # no leaf is an ancestor of another leaf
        anc = P.parent(box)
        while anc is not None:
            if anc in boxes:
                nested += 1
                break
            anc = P.parent(anc)
    out["tiling"] = {"volume_sum_is_one": vol == 1, "nested_leaves": nested, "malformed": problems[:20],
                     "ok": vol == 1 and nested == 0 and not problems}
    out["band_leaves"] = {"count": kinds.get("B", 0), "not_inside_a_band": band_bad}
    t0 = time.time()
    codes = {"C": 0, "D": 0, "U": 0, "W": 0, "T": 0}
    pieces = split_leaves = 0
    examples = []
    it = pool.imap(read_leaf, dec, chunksize=64) if pool else map(read_leaf, dec)
    for n_done, ((box, n), (code, pc, note)) in enumerate(zip(dec, it), 1):
        codes[code] += 1
        pieces += pc
        split_leaves += pc > 1
        if code != "C" and len(examples) < 40:
            examples.append({"box": list(box), "N": n, "code": code, "note": note})
        if n_done % 2000 == 0:
            log(f"    {n_done} / {len(dec)} DEC leaves read ({time.time() - t0:.0f} s)")
    out["dec_leaves"] = {"count": len(dec), "confirmed": codes["C"], "different_count": codes["D"],
                         "table_value_differs": codes["T"], "unread": codes["U"],
                         "equation_as_written_not_confirmed": codes["W"],
                         "leaves_bisected_here": split_leaves, "pieces_read": pieces,
                         "examples": examples, "seconds": round(time.time() - t0, 1)}
    open_n = kinds.get("O", 0) + kinds.get("X", 0) + kinds.get("S", 0)
    if kinds.get("S", 0):
        status = "PARTIAL"
    elif codes["T"]:
        status = "MISMATCH"
    elif kinds.get("O", 0):
        status = "BUDGET"
    elif kinds.get("X", 0):
        status = "UNRESOLVED"
    else:
        status = "COVERED"
    rec_leaves = recorded.get("leaves", {})
    names = {"D": "DEC", "B": "BAND", "O": "OPEN_BUDGET", "X": "OPEN_DEPTH", "S": "OPEN_STOPPED"}
    counts_match = all(rec_leaves.get(names[k], 0) == kinds.get(k, 0) for k in names)
    out["open_leaves"] = open_n
    out["status_read_here"] = status
    out["status_recorded"] = recorded.get("status")
    out["matches_result_json"] = {"leaf_counts": counts_match,
                                  "status": recorded.get("status") in (status, "INCONSISTENT")}
    out["agrees"] = bool(out["tiling"]["ok"] and band_bad == 0 and codes["D"] == 0 and codes["U"] == 0
                         and codes["W"] == 0 and counts_match and recorded.get("status") == status)
    out["inconsistent"] = bool(codes["D"] or not out["tiling"]["ok"] or band_bad)
    return out, {b: n for b, n in dec}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("run")
    args = ap.parse_args()
    with open(os.path.join(args.run, "RESULT.json"), encoding="utf-8") as f:
        result = json.load(f)
    case = result["case"]
    P = Problem(result)
    _init(result)
    pool = None
    if args.jobs > 1:
        import multiprocessing
        pool = multiprocessing.get_context("fork").Pool(args.jobs, initializer=_init, initargs=(result,))

    def log(msg):
        print(msg, flush=True)

    report = {"schema": 1, "state": "DIAGNOSTIC_ONLY", "case": case, "problem": result["problem"],
              "what_this_is": "a re-reading by the maker's own code; not an audit",
              "arithmetic": f"integers, fixed point 2^-{BITS}; no floating point",
              "result_sha256": sha256_file(os.path.join(args.run, "RESULT.json")), "versions": {}}
    decs = {}
    for version, recorded in result["versions"].items():
        path = os.path.join(args.run, f"LEDGER_{case}_{version}.jsonl.gz")
        log(f"{case} / {version}: reading {os.path.basename(path)}")
        rows = read_ledger(path)
        rep, decs[version] = check_version(P, rows, recorded, pool, log)
        rep["ledger_sha256"] = sha256_file(path)
        report["versions"][version] = rep
        d = rep["dec_leaves"]
        log(f"{case} / {version}: tiling {'ok' if rep['tiling']['ok'] else 'NOT ok'}, DEC {d['count']} "
            f"confirmed {d['confirmed']} different {d['different_count']} unread {d['unread']} "
            f"written-equation-unconfirmed {d['equation_as_written_not_confirmed']}, status {rep['status_read_here']}")
    names = list(decs)
    cross = {}
    for i, va in enumerate(names):
        for vb in names[i + 1:]:
            a, b = decs[va], decs[vb]
            pairs = differ = 0
            for first, second, same in ((a, b, True), (b, a, False)):
                for box, n in first.items():
                    anc = box if same else P.parent(box)
                    while anc is not None:
                        if anc in second:
                            pairs += 1
                            differ += second[anc] != n
                            break
                        anc = P.parent(anc)
            cross[f"{va}|{vb}"] = {"overlapping_dec_pairs": pairs, "pairs_with_different_N": differ}
    report["cross_version"] = cross
    recorded_cross = result.get("cross_version", {})
    cross_ok = all(c["pairs_with_different_N"] == 0 for c in cross.values())
    cross_same = all(recorded_cross.get(k, {}).get("overlapping_dec_pairs") == c["overlapping_dec_pairs"]
                     for k, c in cross.items())
    inconsistent = any(r["inconsistent"] for r in report["versions"].values()) or not cross_ok
    agrees = all(r["agrees"] for r in report["versions"].values()) and cross_ok and cross_same
    report["cross_version_matches_result_json"] = cross_same
    report["verdict"] = "INCONSISTENT" if inconsistent else ("AGREES" if agrees else "NOT_ALL_READ")
    with open(os.path.join(args.run, "INDEPENDENT_CHECK.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    log(f"{case}: {report['verdict']}")
    if pool:
        pool.close()
    sys.exit(0 if report["verdict"] == "AGREES" else 1)


if __name__ == "__main__":
    main()
