#!/usr/bin/env python3
"""Independent re-reading of a run of the Roche-limit example (PLAN.md, "独立した読み直し").

Does not import the runner or the kernel and uses no floating point for any decision.
Intervals are pairs of integers in units of 2^-BITS.  The quadrature is a different
rule from the kernel's: 2-point Gauss (lower) and Simpson (upper), Lemma Q with d = 3.
The expressions are arranged differently from the kernel (see Model).

Usage:
    python3 -I -B verify_certificate.py [--jobs N] RUN_DIRECTORY
Writes RUN_DIRECTORY/INDEPENDENT_CHECK.json.  Exit status 0 only if everything agrees.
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

KINDS = {"O": "OUT", "K": "KBOX", "E": "EXCL", "B": "OPEN_BUDGET", "D": "OPEN_DEPTH", "S": "OPEN_STOPPED"}
CODES = {"naive": {1: "N1>0", 2: "N1<0", 3: "N2>0", 4: "N2<0"},
         "ge": {1: "Psi>0", 2: "Psi<0", 3: "Psi_b<0,S>0", 4: "Psi_b<0,S<0", 5: "S>0", 6: "S<0"}}
# "ge0" records the same statements as "ge" (signs of Psi, S, Psi_b on a leaf; a zero of (Psi, S) in the K box).
# Whether such a statement is true does not depend on how the runner enclosed J13, J23, so the re-reading
# reads both with its own enclosure ((3.7), (3.8), G2/Simpson).
CODES["ge0"] = CODES["ge"]
HALF = Fr(1, 2)


def frs(q):
    return f"{q.numerator}/{q.denominator}"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class FP:
    """Interval arithmetic on integer pairs (lo, hi), unit 2^-bits, rounded outward."""

    def __init__(self, bits):
        self.bits = bits
        self.one = 1 << bits
        self.ZERO = (0, 0)
        self.ONE = (self.one, self.one)

    def const(self, q):
        q = Fr(q)
        n = q.numerator * self.one
        return (n // q.denominator, -((-n) // q.denominator))

    def frac(self, a):
        return Fr(a[0], self.one), Fr(a[1], self.one)

    @staticmethod
    def add(a, b):
        return (a[0] + b[0], a[1] + b[1])

    @staticmethod
    def sub(a, b):
        return (a[0] - b[1], a[1] - b[0])

    @staticmethod
    def neg(a):
        return (-a[1], -a[0])

    def mul(self, a, b):
        s = self.bits
        if a[0] >= 0 and b[0] >= 0:
            return ((a[0] * b[0]) >> s, -((-(a[1] * b[1])) >> s))
        p = (a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1])
        return (min(p) >> s, -((-max(p)) >> s))

    def scale(self, k, a):
        """k is a small integer or a Fraction"""
        if isinstance(k, int):
            return (a[0] * k, a[1] * k) if k >= 0 else (a[1] * k, a[0] * k)
        return self.mul(self.const(k), a)

    def recip(self, a):
        if a[0] <= 0 <= a[1]:
            raise ZeroDivisionError
        n = self.one * self.one
        return (n // a[1], -((-n) // a[0]))      # valid for both signs: 1/x is decreasing on each side of 0

    def div(self, a, b):
        return self.mul(a, self.recip(b))

    def sqrt(self, a):
        if a[0] < 0:
            raise ValueError
        return (isqrt(a[0] << self.bits), isqrt(a[1] << self.bits) + 1)


class Jet:
    """Value, d/db, d/dc, d2/dbb, d2/dbc, d2/dcc as intervals; order 0, 1 or 2."""
    __slots__ = ("fp", "o", "v", "b", "c", "bb", "bc", "cc")

    def __init__(self, fp, order, v, b=None, c=None, bb=None, bc=None, cc=None):
        z = fp.ZERO
        self.fp, self.o = fp, order
        self.v, self.b, self.c, self.bb, self.bc, self.cc = v, b or z, c or z, bb or z, bc or z, cc or z

    def __add__(self, g):
        A = FP.add
        return Jet(self.fp, self.o, A(self.v, g.v), A(self.b, g.b), A(self.c, g.c), A(self.bb, g.bb),
                   A(self.bc, g.bc), A(self.cc, g.cc))

    def __sub__(self, g):
        S = FP.sub
        return Jet(self.fp, self.o, S(self.v, g.v), S(self.b, g.b), S(self.c, g.c), S(self.bb, g.bb),
                   S(self.bc, g.bc), S(self.cc, g.cc))

    def times(self, k):
        s = self.fp.scale
        return Jet(self.fp, self.o, s(k, self.v), s(k, self.b), s(k, self.c), s(k, self.bb), s(k, self.bc),
                   s(k, self.cc))

    def __mul__(self, g):
        fp, o = self.fp, self.o
        M, A = fp.mul, FP.add
        f = self
        r = Jet(fp, o, M(f.v, g.v))
        if o >= 1:
            r.b = A(M(f.b, g.v), M(f.v, g.b))
            r.c = A(M(f.c, g.v), M(f.v, g.c))
        if o >= 2:
            r.bb = A(A(M(f.bb, g.v), fp.scale(2, M(f.b, g.b))), M(f.v, g.bb))
            r.bc = A(A(M(f.bc, g.v), M(f.b, g.c)), A(M(f.c, g.b), M(f.v, g.bc)))
            r.cc = A(A(M(f.cc, g.v), fp.scale(2, M(f.c, g.c))), M(f.v, g.cc))
        return r

    def recip(self):
        fp, o, g = self.fp, self.o, self
        M, S, N = fp.mul, FP.sub, FP.neg
        q = fp.recip(g.v)
        r = Jet(fp, o, q)
        if o >= 1:
            q2 = M(q, q)
            r.b, r.c = N(M(g.b, q2)), N(M(g.c, q2))
            if o >= 2:
                q3 = M(q2, q)
                r.bb = S(fp.scale(2, M(M(g.b, g.b), q3)), M(g.bb, q2))
                r.bc = S(fp.scale(2, M(M(g.b, g.c), q3)), M(g.bc, q2))
                r.cc = S(fp.scale(2, M(M(g.c, g.c), q3)), M(g.cc, q2))
        return r

    def __truediv__(self, g):
        return self * g.recip()


def wronski(f, g):
    """W = f_b g_c - f_c g_b and, at order 2, its gradient."""
    fp = f.fp
    M, A, S = fp.mul, FP.add, FP.sub
    w = S(M(f.b, g.c), M(f.c, g.b))
    if f.o < 2:
        return w, None, None
    wb = S(A(M(f.bb, g.c), M(f.b, g.bc)), A(M(f.bc, g.b), M(f.c, g.bb)))
    wc = S(A(M(f.bc, g.c), M(f.b, g.cc)), A(M(f.cc, g.b), M(f.c, g.bc)))
    return w, wb, wc


class Model:
    def __init__(self, bits, levels, P, Q):
        self.fp = FP(bits)
        self.levels = levels
        self.P, self.Q = Fr(P), Fr(Q)
        fp = self.fp
        s3 = fp.sqrt(fp.const(3))
        self.inv_sqrt3 = fp.recip(s3)          # 1/sqrt(3)

    # ---------------------------------------------------------------- quadrature
    def _integrand(self, t, e2, e3, specs):
        """t: interval; e2, e3: integers (points); specs: list of (p, k2, k3)."""
        fp = self.fp
        M = fp.mul
        t2 = M(t, t) if t[0] >= 0 else None
        tp = [None, t2]
        for _ in range(4):
            tp.append(M(tp[-1], t2))
        one = fp.one
        s = fp.bits
        q2 = (one - (-((-(e2 * t2[1])) >> s)), one - ((e2 * t2[0]) >> s))
        q3 = (one - (-((-(e3 * t2[1])) >> s)), one - ((e3 * t2[0]) >> s))
        if q2[0] <= 0 or q3[0] <= 0:
            raise ZeroDivisionError
        r2, r3 = fp.recip(q2), fp.recip(q3)
        u2, u3 = [fp.sqrt(r2)], [fp.sqrt(r3)]
        for _ in range(3):
            u2.append(M(u2[-1], r2))
            u3.append(M(u3[-1], r3))
        return [M(tp[p], M(u2[(k2 - 1) // 2], u3[(k3 - 1) // 2])) for p, k2, k3 in specs]

    def _rule(self, rule, e2, e3, specs, panels):
        """rule 0: composite 2-point Gauss (a lower bound of each integral);
        rule 1: composite Simpson (an upper bound).  Lemma Q, d = 3.  Returns intervals of the rule values."""
        fp = self.fp
        n = len(specs)
        acc = [(0, 0)] * n
        one = fp.one
        prev = [(0, 0)] * n     # the integrand at t = 0 (p >= 1)
        for j in range(self.levels + 1):
            a = one - (one >> j)
            length = (one >> (j + 1)) if j < self.levels else (one >> j)
            h = length // panels
            assert h * panels == length and h % 2 == 0
            eta = h // 2
            for k in range(panels):
                m = a + k * h + eta
                if rule == 0:
                    d = fp.mul((eta, eta), self.inv_sqrt3)
                    v0 = self._integrand((m - d[1], m - d[0]), e2, e3, specs)
                    v1 = self._integrand((m + d[0], m + d[1]), e2, e3, specs)
                    for i in range(n):
                        s = FP.add(v0[i], v1[i])
                        acc[i] = FP.add(acc[i], fp.mul((eta, eta), s))
                else:
                    x1 = a + (k + 1) * h
                    v0 = self._integrand((m, m), e2, e3, specs)
                    v1 = self._integrand((x1, x1), e2, e3, specs)
                    for i in range(n):
                        s = (prev[i][0] + 4 * v0[i][0] + v1[i][0], prev[i][1] + 4 * v0[i][1] + v1[i][1])
                        acc[i] = FP.add(acc[i], fp.mul((eta, eta), s))
                    prev = v1
        if rule == 1:
            return [(x[0] // 3, -((-x[1]) // 3)) for x in acc]
        return acc

    def integrals(self, e2, e3, specs, panels):
        """Enclosures over the parameter box e2 = (lo, hi), e3 = (lo, hi) (integers).
        specs: list of (p, k2, k3, weighted).  Plain integrals: (2.1).
        Weighted (extra factor 1 - t^2): monotone in e2, e3 (3.7); at a corner the value is bounded
        through the three expressions of (3.8) and the best bound is kept."""
        fp = self.fp
        one = fp.one
        plain, index = [], {}

        def want(key):
            if key not in index:
                index[key] = len(plain)
                plain.append(key)
            return index[key]

        table = {}
        for p, k2, k3, wt in specs:
            ix = [want((p, k2, k3)), None, None, None]
            if wt:
                ix[1] = want((p + 1, k2, k3))
                if k3 >= 3:
                    ix[2] = want((p, k2, k3 - 2))
                if k2 >= 3:
                    ix[3] = want((p, k2 - 2, k3))
            table[(p, k2, k3, wt)] = ix
        weighted = any(s[3] for s in specs)
        glo = self._rule(0, e2[0], e3[0], plain, panels)
        lhi = self._rule(1, e2[1], e3[1], plain, panels)
        if weighted:
            llo = self._rule(1, e2[0], e3[0], plain, panels)
            ghi = self._rule(0, e2[1], e3[1], plain, panels)

        def lower(ix, f2, f3, g, l):
            best = g[ix[0]][0] - l[ix[1]][1]                                  # R1
            for j, e in ((ix[2], f3), (ix[3], f2)):                            # R2, R3
                if j is not None and e > 0:
                    num = g[j][0] - (-((-(one - e) * l[ix[0]][1]) >> fp.bits))
                    best = max(best, (num * one) // e)
            return best

        def upper(ix, f2, f3, g, l):
            best = l[ix[0]][1] - g[ix[1]][0]
            for j, e in ((ix[2], f3), (ix[3], f2)):
                if j is not None and e > 0:
                    num = l[j][1] - (((one - e) * g[ix[0]][0]) >> fp.bits)
                    best = min(best, -((-num * one) // e))
            return best

        out = {}
        for key, ix in table.items():
            if key[3]:
                out[key] = (max(lower(ix, e2[0], e3[0], glo, llo), 0), upper(ix, e2[1], e3[1], ghi, lhi))
            else:
                out[key] = (max(glo[ix[0]][0], 0), lhi[ix[0]][1])
            if out[key][0] > out[key][1]:
                raise ValueError("empty enclosure")
        return out

    # ---------------------------------------------------------------- jets of the integrals
    @staticmethod
    def needed(bases, order):
        specs = []
        for p, k2, k3, wt in bases:
            specs.append((p, k2, k3, wt))
            if order >= 1:
                specs += [(p + 1, k2 + 2, k3, wt), (p + 1, k2, k3 + 2, wt)]
            if order >= 2:
                specs += [(p + 2, k2 + 4, k3, wt), (p + 2, k2 + 2, k3 + 2, wt), (p + 2, k2, k3 + 4, wt)]
        return list(dict.fromkeys(specs))

    def integral_jet(self, vals, base, order, b, c):
        """(1.5), (1.6)"""
        fp = self.fp
        p, k2, k3, wt = base
        r = Jet(fp, order, vals[base])
        if order >= 1:
            i2 = fp.scale(Fr(k2, 2), vals[(p + 1, k2 + 2, k3, wt)])
            i3 = fp.scale(Fr(k3, 2), vals[(p + 1, k2, k3 + 2, wt)])
            r.b = FP.neg(fp.scale(2, fp.mul(b, i2)))
            r.c = FP.neg(fp.scale(2, fp.mul(c, i3)))
            if order >= 2:
                i22 = fp.scale(Fr(k2 * (k2 + 2), 4), vals[(p + 2, k2 + 4, k3, wt)])
                i23 = fp.scale(Fr(k2 * k3, 4), vals[(p + 2, k2 + 2, k3 + 2, wt)])
                i33 = fp.scale(Fr(k3 * (k3 + 2), 4), vals[(p + 2, k2, k3 + 4, wt)])
                r.bb = FP.sub(fp.scale(4, fp.mul(fp.mul(b, b), i22)), fp.scale(2, i2))
                r.bc = fp.scale(4, fp.mul(fp.mul(b, c), i23))
                r.cc = FP.sub(fp.scale(4, fp.mul(fp.mul(c, c), i33)), fp.scale(2, i3))
        return r

    # ---------------------------------------------------------------- the two versions
    def evaluate(self, version, box, order, panels):
        """box = (b_lo, b_hi, c_lo, c_hi) as Fractions.  Returns a dict of intervals (integer pairs)."""
        fp = self.fp
        bl, bh, cl, ch = box
        one = fp.one
        b = (bl.numerator * one // bl.denominator, -((-bh.numerator * one) // bh.denominator))
        c = (cl.numerator * one // cl.denominator, -((-ch.numerator * one) // ch.denominator))
        e2q, e3q = (1 - bh * bh, 1 - bl * bl), (1 - ch * ch, 1 - cl * cl)
        e2 = (max(e2q[0].numerator * one // e2q[0].denominator, 0), -((-e2q[1].numerator * one) // e2q[1].denominator))
        e3 = (max(e3q[0].numerator * one // e3q[0].denominator, 0), -((-e3q[1].numerator * one) // e3q[1].denominator))
        if not (bl > 0 and cl > 0 and bh <= 1 and ch <= 1):
            raise ValueError("box outside the domain")
        z = fp.ZERO
        B = Jet(fp, order, b, fp.ONE if order >= 1 else z)
        C = Jet(fp, order, c, z, fp.ONE if order >= 1 else z)
        const = lambda q: Jet(fp, order, fp.const(q))
        b2, c2 = B * B, C * C
        D1 = const(self.P) + c2.times(self.Q)        # P + Q c^2
        if version == "naive":
            bases = [(1, 1, 1, 0), (1, 3, 1, 0), (1, 1, 3, 0)]
            vals = self.integrals(e2, e3, self.needed(bases, order), panels)
            I1, I2, I3 = [self.integral_jet(vals, s, order, b, c) for s in bases]
            bc = B * C
            A1, A2, A3 = (bc * I1).times(2), (bc * I2).times(2), (bc * I3).times(2)
            f1 = A1 - c2 * A3                         # a1^2 A1 - a3^2 A3
            f2 = b2 * A2 - c2 * A3                    # a2^2 A2 - a3^2 A3
            D2 = c2.times(self.Q)                     # Q c^2
            out = {"numerator1": FP.sub(fp.mul(D2.v, f1.v), fp.mul(D1.v, f2.v)),   # sign of N1
                   "sumA": FP.add(FP.add(A1.v, A2.v), A3.v)}
            if order >= 1:
                # sign of N2 without the positive denominators: det [D1 grad f1 - f1 grad D1, D2 grad f2 - f2 grad D2]
                M, S = fp.mul, FP.sub
                g1b, g1c = S(M(D1.v, f1.b), M(f1.v, D1.b)), S(M(D1.v, f1.c), M(f1.v, D1.c))
                g2b, g2c = S(M(D2.v, f2.b), M(f2.v, D2.b)), S(M(D2.v, f2.c), M(f2.v, D2.c))
                out["det2"] = S(M(g1b, g2c), M(g1c, g2b))
            mu1, mu2 = (f1 / D1).times(2), (f2 / D2).times(2)
            F1 = mu1 - mu2
            out["mu_a"], out["mu_b"] = mu1.v, mu2.v
            first, second = mu1, mu2
        else:
            bases = [(1, 1, 3, 1), (1, 3, 3, 1)]
            vals = self.integrals(e2, e3, self.needed(bases, order), panels)
            J13, J23 = [self.integral_jet(vals, s, order, b, c) for s in bases]
            omc = const(1) - c2
            F1 = (c2 * omc * J13).times(self.Q) - D1 * ((B - C) * (B + C)) * J23    # Psi
            m = (B * C * omc * J13).times(4) / D1
            out = {"mu_a": m.v, "mu_b": m.v}
            first, second = F1, m
        out["F1"] = F1.v
        if order >= 1:
            w, wb, wc = wronski(first, second)
            out.update(F2=w, F1_b=F1.b, F1_c=F1.c)
            if order >= 2:
                out.update(F2_b=wb, F2_c=wc)
        return out


def sign(a):
    return 1 if a[0] > 0 else (-1 if a[1] < 0 else 0)


def read_leaf(model, version, code, box, panels):
    """+1 confirmed, -1 the opposite sign was read, 0 not decided at this mesh."""
    if code in (1, 2):
        r = model.evaluate(version, box, 0, panels)
        s = sign(r["numerator1"] if version == "naive" else r["F1"])
        want = 1 if code == 1 else -1
        return 1 if s == want else (-1 if s == -want else 0)
    r = model.evaluate(version, box, 1, panels)
    s = sign(r["det2"] if version == "naive" else r["F2"])
    want = 1 if code in (3, 5) else -1
    if s == -want:
        return -1
    if s != want:
        return 0
    if version != "naive" and code in (3, 4):
        t = sign(r["F1_b"])
        return 1 if t == -1 else (-1 if t == 1 else 0)
    return 1


def confirm(model, version, code, box, ladder, depth_left):
    """Returns (confirmed, contradicted, evaluations)."""
    n = 0
    for panels in ladder:
        n += 1
        try:
            s = read_leaf(model, version, code, box, panels)
        except (ZeroDivisionError, ValueError):
            s = 0
        if s == 1:
            return True, False, n
        if s == -1:
            return False, True, n
    if depth_left == 0:
        return False, False, n
    bl, bh, cl, ch = box
    if bh - bl >= ch - cl:
        halves = [(bl, (bl + bh) / 2, cl, ch), ((bl + bh) / 2, bh, cl, ch)]
    else:
        halves = [(bl, bh, cl, (cl + ch) / 2), (bl, bh, (cl + ch) / 2, ch)]
    ok = True
    for h in halves:
        a, b, k = confirm(model, version, code, h, ladder, depth_left - 1)
        n += k
        if b:
            return False, True, n
        ok = ok and a
    return ok, False, n


_STATE = {}


def _init(args):
    bits, levels, P, Q, ladder, refine = args
    _STATE.update(model=Model(bits, levels, P, Q), ladder=ladder, refine=refine)


def _work(item):
    version, code, box = item
    return confirm(_STATE["model"], version, code, tuple(Fr(*x) for x in box), _STATE["ladder"], _STATE["refine"])


def kcondition(Y, Phi, J, w):
    def imul(y, a):
        lo, hi = y * a[0], y * a[1]
        return (lo, hi) if lo <= hi else (hi, lo)
    e, th = [], []
    for r in range(2):
        t = [imul(Y[r][s], Phi[s]) for s in range(2)]
        e.append(max(abs(t[0][0] + t[1][0]), abs(t[0][1] + t[1][1])))
        total = Fr(0)
        for s in range(2):
            t = [imul(Y[r][u], J[u][s]) for u in range(2)]
            d = Fr(1 if r == s else 0)
            total += max(abs(d - (t[0][1] + t[1][1])), abs(d - (t[0][0] + t[1][0])))
        th.append(total)
    return e, th, all(e[r] + w * th[r] <= w / 2 for r in range(2))


def jacobian_hull(model, version, X, panels, depth):
    """Enclosure of F' over X: the hull over 4^depth equal sub-boxes."""
    fp = model.fp
    n = 1 << depth
    hull = None
    for i in range(n):
        for j in range(n):
            sub = (X[0] + (X[1] - X[0]) * Fr(i, n), X[0] + (X[1] - X[0]) * Fr(i + 1, n),
                   X[2] + (X[3] - X[2]) * Fr(j, n), X[2] + (X[3] - X[2]) * Fr(j + 1, n))
            r = model.evaluate(version, sub, 2, panels)
            cur = [r[k] for k in ("F1_b", "F1_c", "F2_b", "F2_c")]
            hull = cur if hull is None else [(min(a[0], b[0]), max(a[1], b[1])) for a, b in zip(hull, cur)]
    q = [fp.frac(a) for a in hull]
    return [[q[0], q[1]], [q[2], q[3]]]


def cube_root_interval(lo, hi, digits=18):
    """Rationals a <= b with a^3 <= lo and hi <= b^3, to the given number of decimals."""
    s = 10 ** digits
    def root(q, up):
        n = q.numerator * s ** 3 // q.denominator
        r = int(round(n ** (1.0 / 3.0)))        # starting guess only; corrected exactly below
        while r ** 3 > n:
            r -= 1
        while (r + 1) ** 3 <= n:
            r += 1
        return Fr(r + 1, s) if up else Fr(r, s)
    return root(lo, False), root(hi, True)


def check_version(run_dir, version, plan, result, jobs, log):
    P, Q = Fr(plan["problem"]["P"]), Fr(plan["problem"]["Q"])
    b0, b1 = [Fr(s) for s in plan["root_box"]["b"]]
    c0, c1 = [Fr(s) for s in plan["root_box"]["c"]]
    dmax = (int(plan["max_depth"]["b"]), int(plan["max_depth"]["c"]))
    ck = plan["checker"]
    assert ck["lower_rule"] == "G2" and ck["upper_rule"] == "L3"
    bits, levels, ladder, refine = int(ck["fixed_point_bits"]), int(ck["levels"]), list(ck["panels_ladder"]), \
        int(ck["refine_depth_max"])
    mu_bound = Fr(plan["needle"]["mu_bound"])
    model = Model(bits, levels, P, Q)
    fine = ladder[-1]
    rep = {"version": version, "problems": []}

    def bounds(cell):
        kb, ib, kc, ic = cell
        wb, wc = (b1 - b0) / (1 << kb), (c1 - c0) / (1 << kc)
        return b0 + ib * wb, b0 + (ib + 1) * wb, c0 + ic * wc, c0 + (ic + 1) * wc

    leaves = {}
    with gzip.open(os.path.join(run_dir, f"LEDGER_{version}.jsonl.gz"), "rt", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            key = tuple(row[:4])
            if key in leaves:
                rep["problems"].append(f"duplicate leaf {key}")
            leaves[key] = (row[4], row[5] if len(row) > 5 else 0)
    # 1. tiling: descend from the root with the bisection rule of the plan
    stack, seen, tiling_ok = [(0, 0, 0, 0)], 0, True
    while stack:
        cell = stack.pop()
        if cell in leaves:
            seen += 1
            continue
        kb, ib, kc, ic = cell
        split_b = (b1 - b0) / (1 << kb) >= (c1 - c0) / (1 << kc)
        if split_b and kb >= dmax[0]:
            split_b = False
        if not split_b and kc >= dmax[1]:
            if kb < dmax[0]:
                split_b = True
            else:
                tiling_ok = False
                break
        if kb + kc > dmax[0] + dmax[1]:
            tiling_ok = False
            break
        if split_b:
            stack += [(kb + 1, 2 * ib, kc, ic), (kb + 1, 2 * ib + 1, kc, ic)]
        else:
            stack += [(kb, ib, kc + 1, 2 * ic), (kb, ib, kc + 1, 2 * ic + 1)]
    tiling_ok = tiling_ok and seen == len(leaves)
    rep["tiling"] = tiling_ok
    if not tiling_ok:
        rep["problems"].append("the leaves do not tile the root box")
    # the K box record
    with open(os.path.join(run_dir, f"KBOX_{version}.json"), encoding="utf-8") as f:
        krec = json.load(f)["kbox"]
    X = [Fr(s) for s in krec["X"]] if krec else None
    counts = {k: 0 for k in KINDS}
    codes = {}
    work = []
    bad_rational = 0
    for cell, (kind, code) in leaves.items():
        if kind not in KINDS:
            rep["problems"].append(f"unknown leaf kind {kind}")
            continue
        counts[kind] += 1
        box = bounds(cell)
        if kind == "O":
            if not box[1] <= box[2]:
                bad_rational += 1
        elif kind == "K":
            if X is None or not (X[0] <= box[0] and box[1] <= X[1] and X[2] <= box[2] and box[3] <= X[3]):
                bad_rational += 1
        elif kind == "E":
            if code not in CODES[version]:
                rep["problems"].append(f"unknown witness {code}")
                continue
            codes[code] = codes.get(code, 0) + 1
            work.append((version, code, tuple((x.numerator, x.denominator) for x in box)))
    rep["rational_leaf_failures"] = bad_rational
    if bad_rational:
        rep["problems"].append(f"{bad_rational} OUT/KBOX leaves fail their rational condition")
    # 3. the signs of the EXCL leaves
    t0 = time.time()
    init = (bits, levels, P, Q, ladder, refine)
    if jobs > 1 and len(work) > 64:
        import multiprocessing as mp
        with mp.Pool(jobs, initializer=_init, initargs=(init,)) as pool:
            res = pool.map(_work, work, chunksize=max(1, min(256, len(work) // (jobs * 8))))
    else:
        _init(init)
        res = [_work(w) for w in work]
    confirmed = sum(1 for r in res if r[0])
    contradicted = sum(1 for r in res if r[1])
    rep["excl"] = {"total": len(work), "confirmed": confirmed, "contradicted": contradicted,
                   "not_confirmed": len(work) - confirmed - contradicted,
                   "evaluations": sum(r[2] for r in res), "seconds": round(time.time() - t0, 1)}
    log(f"  {version}: EXCL {confirmed}/{len(work)} confirmed, {contradicted} contradicted")
    if contradicted:
        rep["problems"].append(f"{contradicted} EXCL leaves read with the opposite sign")
    if len(work) - confirmed - contradicted:
        rep["problems"].append(f"{len(work) - confirmed - contradicted} EXCL leaves not confirmed")
    # 4. the K box
    criteria = {"1_cover": tiling_ok, "2_leaf_kinds": counts["B"] + counts["D"] + counts["S"] == 0,
                "3_kbox": False, "4_position": False, "5_value": False}
    kb_rep = None
    inconsistent = contradicted > 0
    if krec:
        fp = model.fp
        cb, cc = [Fr(s) for s in krec["centre"]]
        k, kloc = int(krec["k"]), int(krec["k_location"])
        w = Fr(1, 1 << k)
        kb_rep = {"k": k, "k_location": kloc}
        ok_X = bool(X == [cb - w, cb + w, cc - w, cc + w] and b0 <= X[0] and X[1] <= b1 and c0 <= X[2] and X[3] <= c1)
        r = model.evaluate(version, (cb, cb, cc, cc), 2, fine)
        Phi = [fp.frac(r["F1"]), fp.frac(r["F2"])]
        mid = [(a + b) / 2 for a, b in (fp.frac(r[key]) for key in ("F1_b", "F1_c", "F2_b", "F2_c"))]
        det = mid[0] * mid[3] - mid[1] * mid[2]
        ok_k = ok_loc = False
        L = None
        if det != 0:
            Y = [[mid[3] / det, -mid[1] / det], [-mid[2] / det, mid[0] / det]]
            for depth in range(4):
                e, th, ok_k = kcondition(Y, Phi, jacobian_hull(model, version, tuple(X), fine, depth), w)
                if ok_k:
                    kb_rep["uniqueness_subdivision"] = depth
                    break
            # the re-reading makes its own position box: the smallest k' in k..k_location for which (5.2)
            # holds with its own (coarser) quadrature.  It need not reach the runner's k_location.
            if ok_k:
                for kl in range(k, kloc + 1):
                    wl = Fr(1, 1 << kl)
                    XL = (cb - wl, cb + wl, cc - wl, cc + wl)
                    e, th, ok = kcondition(Y, Phi, jacobian_hull(model, version, XL, fine, 0), wl)
                    if not ok:
                        if ok_loc:
                            break
                        continue
                    ok_loc = True
                    rho = [e[i] + wl * th[i] for i in range(2)]
                    if L is None or max(rho) < max(L[1] - cb, L[3] - cc):
                        L = (cb - rho[0], cb + rho[0], cc - rho[1], cc + rho[1])
                        kb_rep["k_location_rereading"] = kl
        kb_rep.update(X_matches=ok_X, uniqueness=bool(ok_k), location=bool(ok_loc))
        criteria["3_kbox"] = bool(ok_X and ok_k and ok_loc and kloc >= k)
        Lr = [Fr(s) for s in krec["L"]]
        kb_rep["runner_L_inside_X"] = bool(X[0] <= Lr[0] and Lr[1] <= X[1] and X[2] <= Lr[2] and Lr[3] <= X[3])
        if not kb_rep["runner_L_inside_X"]:
            rep["problems"].append("the runner's position box is not inside the K box")
        if not criteria["3_kbox"]:
            rep["problems"].append("the K box is not confirmed")
        if L is not None:
            kb_rep["L"] = [frs(x) for x in L]
            kb_rep["L_decimal"] = [f"{float(x):.17g}" for x in L]
            kb_rep["position_boxes_intersect"] = all(max(L[i], Lr[i]) <= min(L[i + 1], Lr[i + 1]) for i in (0, 2))
            if not kb_rep["position_boxes_intersect"]:
                inconsistent = True
                rep["problems"].append("the position boxes of the runner and of the re-reading do not intersect")
            criteria["4_position"] = bool(L[2] > c0 and L[3] < L[0] and L[1] < b1)
            r = model.evaluate(version, L, 0, fine)
            ma, mb = fp.frac(r["mu_a"]), fp.frac(r["mu_b"])
            lo, hi = max(ma[0], mb[0]), min(ma[1], mb[1])
            if lo > hi:
                inconsistent = True
                rep["problems"].append("the two expressions of mu do not intersect on the position box")
            else:
                kb_rep["mu"] = [frs(lo), frs(hi)]
                kb_rep["mu_decimal"] = [f"{float(lo):.17g}", f"{float(hi):.17g}"]
                criteria["5_value"] = bool(lo > mu_bound)
                rd = krec.get("readings") or {}
                if rd.get("mu"):
                    rlo, rhi = Fr(float(rd["mu"][0])), Fr(float(rd["mu"][1]))
                    kb_rep["mu_intervals_intersect"] = bool(max(lo, rlo) <= min(hi, rhi))
                    if not kb_rep["mu_intervals_intersect"]:
                        inconsistent = True
                        rep["problems"].append("the mu intervals of the runner and of the re-reading do not intersect")
                if lo > 0:
                    ca, cb_ = cube_root_interval(Fr(4) / (3 * hi), Fr(4) / (3 * lo))
                    kb_rep["coefficient"] = [frs(ca), frs(cb_)]
                    kb_rep["coefficient_decimal"] = [f"{float(ca):.17g}", f"{float(cb_):.17g}"]
                    if rd.get("coefficient"):
                        ra, rb = Fr(float(rd["coefficient"][0])), Fr(float(rd["coefficient"][1]))
                        kb_rep["coefficient_intervals_intersect"] = bool(max(ca, ra) <= min(cb_, rb))
                if version == "naive":
                    s = fp.frac(r["sumA"])
                    kb_rep["sum_A_contains_2"] = bool(s[0] <= 2 <= s[1])
            # a leaf that claims "no such point" must not contain the whole position box
            n = 0
            for cell, (kind, code) in leaves.items():
                if kind in ("E", "O"):
                    bx = bounds(cell)
                    if bx[0] <= L[0] and L[1] <= bx[1] and bx[2] <= L[2] and L[3] <= bx[3]:
                        n += 1
            if n:
                inconsistent = True
                rep["problems"].append(f"{n} EXCL/OUT leaves contain the position box")
        if version != "naive":
            neg = False
            for depth in range(4):
                n = 1 << depth
                neg = True
                for i in range(n):
                    for j in range(n):
                        sub = (X[0] + (X[1] - X[0]) * Fr(i, n), X[0] + (X[1] - X[0]) * Fr(i + 1, n),
                               X[2] + (X[3] - X[2]) * Fr(j, n), X[2] + (X[3] - X[2]) * Fr(j + 1, n))
                        neg = neg and model.evaluate(version, sub, 1, fine)["F1_b"][1] < 0
                if neg:
                    break
            kb_rep["psi_b_negative_on_X"] = bool(neg)
            criteria["6_graph"] = bool(neg and codes.get(5, 0) + codes.get(6, 0) == 0 and criteria["2_leaf_kinds"])
    elif version != "naive":
        criteria["6_graph"] = False
    if counts["K"] and not krec:
        rep["problems"].append("KBOX leaves without a K box")
    main5 = ("1_cover", "2_leaf_kinds", "3_kbox", "4_position", "5_value")
    if inconsistent or not tiling_ok or bad_rational:
        status = "INCONSISTENT"
    elif counts["S"]:
        status = "PARTIAL"
    elif counts["B"]:
        status = "BUDGET"
    elif counts["D"]:
        status = "UNRESOLVED"
    elif all(criteria[k] for k in main5) and confirmed == len(work):
        status = "COVERED"
    else:
        status = "UNRESOLVED"
    rep.update(kbox=kb_rep, criteria=criteria, status=status,
               leaves={KINDS[k]: v for k, v in counts.items()},
               excluded_by={CODES[version][c]: n for c, n in sorted(codes.items())})
    # 5. agreement with RESULT.json
    rv = result["versions"][version]
    agree = {"status": rv["status"] == status, "leaves": rv["leaves"] == rep["leaves"],
             "excluded_by": rv["excluded_by"] == rep["excluded_by"]}
    for key in main5 + (("6_graph",) if version != "naive" else ()):
        if key in rv.get("criteria", {}):
            agree[f"criterion_{key}"] = rv["criteria"][key] == criteria.get(key)
    rep["agreement_with_result"] = agree
    if not all(agree.values()):
        rep["problems"].append("disagreement with RESULT.json: " + ", ".join(k for k, v in agree.items() if not v))
    rep["agrees"] = not rep["problems"]
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("run")
    args = ap.parse_args()
    run_dir = args.run
    out = {"schema": 1, "state": "DIAGNOSTIC_ONLY", "note": "re-reading by the maker's own code; not an audit",
           "checker_sha256": sha256_file(os.path.abspath(__file__)), "versions": {}, "problems": []}
    sums = os.path.join(run_dir, "RESULT_SHA256SUMS.txt")
    hashes_ok = True
    with open(sums, encoding="utf-8") as f:
        for line in f:
            digest, name = line.split()
            if sha256_file(os.path.join(run_dir, name)) != digest:
                hashes_ok = False
                out["problems"].append(f"hash mismatch: {name}")
    out["hashes"] = hashes_ok
    with open(os.path.join(run_dir, "PLAN_INPUTS.json"), encoding="utf-8") as f:
        plan = json.load(f)
    with open(os.path.join(run_dir, "RESULT.json"), encoding="utf-8") as f:
        result = json.load(f)
    out["inputs_sha256_matches"] = result.get("inputs_sha256") == sha256_file(os.path.join(run_dir, "PLAN_INPUTS.json"))
    if not out["inputs_sha256_matches"]:
        out["problems"].append("RESULT.json names different inputs")

    def log(msg):
        print(msg, flush=True)

    for version in result["versions"]:
        log(f"{version}:")
        if result["versions"][version].get("not_started"):
            out["versions"][version] = {"version": version, "status": "PARTIAL", "agrees": True, "not_started": True,
                                        "problems": []}
            continue
        rep = check_version(run_dir, version, plan, result, args.jobs, log)
        out["versions"][version] = rep
        out["problems"] += [f"{version}: {p}" for p in rep["problems"]]
        log(f"  {version}: {rep['status']}  agrees={rep['agrees']}")
    reps = out["versions"]
    with_l = [v for v in reps if reps[v].get("kbox") and reps[v]["kbox"].get("L")]
    if len(with_l) >= 2:
        pairs, pos_all, vals = {}, True, []
        for i, va in enumerate(with_l):
            for vb in with_l[i + 1:]:
                a, b = ([Fr(s) for s in reps[v]["kbox"]["L"]] for v in (va, vb))
                pos = all(max(a[j], b[j]) <= min(a[j + 1], b[j + 1]) for j in (0, 2))
                val = None
                if reps[va]["kbox"].get("mu") and reps[vb]["kbox"].get("mu"):
                    m1, m2 = ([Fr(s) for s in reps[v]["kbox"]["mu"]] for v in (va, vb))
                    val = bool(max(m1[0], m2[0]) <= min(m1[1], m2[1]))
                pairs[f"{va}|{vb}"] = {"position_boxes_intersect": bool(pos), "mu_intervals_intersect": val}
                pos_all = pos_all and pos
                vals.append(val)
        val_all = False if False in vals else (True if all(v is True for v in vals) else None)
        out["cross_version"] = {"position_boxes_intersect": bool(pos_all), "mu_intervals_intersect": val_all,
                                "pairs": pairs}
        if not pos_all or val_all is False:
            out["problems"].append("two versions disagree")
    out["agrees"] = not out["problems"]
    with open(os.path.join(run_dir, "INDEPENDENT_CHECK.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
        f.write("\n")
    print("AGREES" if out["agrees"] else "DOES NOT AGREE: " + "; ".join(out["problems"]))
    sys.exit(0 if out["agrees"] else 1)


if __name__ == "__main__":
    main()
