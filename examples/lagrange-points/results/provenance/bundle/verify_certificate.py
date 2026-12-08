#!/usr/bin/env python3
"""Independent re-reading of a run of the Lagrange-point example.

Does not import the runner, does not load the kernel, and uses no floating point.
Everything is rebuilt from the records with integers and rationals:
  * tilings (leaves tile the root boxes, tube segments tile the mu slabs),
  * region and tube membership of the leaves (DERIVATION sections 6 and 7.2),
  * the sign of every excluded leaf, with 2^-P fixed-point integer intervals and with
    expressions different from the kernel's (integer square roots; Omega_y as y*G;
    Hessian with combined numerators; on the axis the quintic (5.5) at one edge of the
    box together with the monotonicity (5.4)),
  * the Krawczyk condition (3.1) of every tube segment with its own matrix Y,
  * separation, continuation and identification of the tubes,
  * the counts and states written in RESULT.json.

This is a re-reading by the maker's own second code path.  It is not an audit.

Usage:  python3 -I -B verify_certificate.py OUTPUT_DIRECTORY
"""
import gzip
import hashlib
import json
import os
import sys
from bisect import bisect_right
from fractions import Fraction as Fr
from math import isqrt

D32 = 32
HALF = Fr(1, 2)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ------------------------------------------------------------------ fixed-point intervals
class FP:
    """Interval arithmetic on integers scaled by 2^P, rounded outward."""

    def __init__(self, bits):
        self.P = bits
        self.one = 1 << bits

    def const(self, q):
        q = Fr(q)
        n = q.numerator << self.P
        return (n // q.denominator, -((-n) // q.denominator))

    def box(self, lo, hi):
        return (self.const(lo)[0], self.const(hi)[1])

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
        P = self.P
        p = (a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1])
        return (min(p) >> P, -((-max(p)) >> P))

    def sqr(self, a):
        P = self.P
        l, h = a[0] * a[0], a[1] * a[1]
        if a[0] >= 0:
            return (l >> P, -((-h) >> P))
        if a[1] <= 0:
            return (h >> P, -((-l) >> P))
        return (0, -((-max(l, h)) >> P))

    def div(self, a, b):
        """a / b for an interval b that does not contain 0."""
        assert b[0] > 0 or b[1] < 0
        P = self.P
        lo, hi = [], []
        for x in a:
            for y in b:
                n = x << P
                lo.append(n // y)
                hi.append(-((-n) // y))
        return (min(lo), max(hi))

    def inv_sqrt(self, s):
        """1/sqrt(s) for s > 0, from integer square roots."""
        assert s[0] > 0
        t = 1 << (3 * self.P)
        return (isqrt(t // s[1]), isqrt(-((-t) // s[0])) + 1)

    def scal(self, n, a):
        return (n * a[0], n * a[1]) if n >= 0 else (n * a[1], n * a[0])

    def frac(self, a):
        return (Fr(a[0], self.one), Fr(a[1], self.one))


class Model:
    """The functions of DERIVATION sections 0 and 5 on rational boxes (x0,x1,y0,y1,m0,m1)."""

    def __init__(self, bits):
        self.fp = FP(bits)

    def geom(self, b):
        fp = self.fp
        x, y, mu = fp.box(b[0], b[1]), fp.box(b[2], b[3]), fp.box(b[4], b[5])
        one = (fp.one, fp.one)
        u = fp.add(x, mu)
        v = fp.sub(u, one)
        y2 = fp.sqr(y)
        u2, v2 = fp.sqr(u), fp.sqr(v)
        return x, y, mu, fp.sub(one, mu), u, v, y2, u2, v2, fp.add(u2, y2), fp.add(v2, y2), one

    def naive_F(self, b):
        fp = self.fp
        x, y, mu, om, u, v, y2, u2, v2, s1, s2, one = self.geom(b)
        if s1[0] <= 0 or s2[0] <= 0:
            return None
        t1, t2 = fp.inv_sqrt(s1), fp.inv_sqrt(s2)
        c1 = fp.mul(om, fp.mul(fp.sqr(t1), t1))      # (1-mu)/r1^3
        c2 = fp.mul(mu, fp.mul(fp.sqr(t2), t2))      # mu/r2^3
        ox = fp.sub(fp.sub(x, fp.mul(c1, u)), fp.mul(c2, v))
        oy = fp.mul(y, fp.sub(fp.sub(one, c1), c2))  # y * G
        return [ox, oy]

    def naive_J(self, b):
        fp = self.fp
        x, y, mu, om, u, v, y2, u2, v2, s1, s2, one = self.geom(b)
        if s1[0] <= 0 or s2[0] <= 0:
            return None
        t1, t2 = fp.inv_sqrt(s1), fp.inv_sqrt(s2)
        f1 = fp.mul(om, fp.mul(fp.sqr(fp.sqr(t1)), t1))   # (1-mu)/r1^5
        f2 = fp.mul(mu, fp.mul(fp.sqr(fp.sqr(t2)), t2))   # mu/r2^5
        oxx = fp.sub(fp.sub(one, fp.mul(f1, fp.sub(y2, fp.scal(2, u2)))), fp.mul(f2, fp.sub(y2, fp.scal(2, v2))))
        oyy = fp.sub(fp.sub(one, fp.mul(f1, fp.sub(u2, fp.scal(2, y2)))), fp.mul(f2, fp.sub(v2, fp.scal(2, y2))))
        oxy = fp.mul(fp.scal(3, y), fp.add(fp.mul(f1, u), fp.mul(f2, v)))
        return [[oxx, oxy], [oxy, oyy]]

    def ge_Q(self, b):
        fp = self.fp
        x, y, mu, om, u, v, y2, u2, v2, s1, s2, one = self.geom(b)
        return [fp.sub(s1, one), fp.sub(s2, one)]

    def ge_QJ(self, b):
        fp = self.fp
        x, y, mu, om, u, v, y2, u2, v2, s1, s2, one = self.geom(b)
        return [[fp.scal(2, u), fp.scal(2, y)], [fp.scal(2, v), fp.scal(2, y)]]

    def _axis(self, b):
        """Signs of u and v on [x] x [mu], exactly; None when not definite."""
        u0, u1 = b[0] + b[4], b[1] + b[5]
        s1 = 1 if u0 > 0 else (-1 if u1 < 0 else 0)
        s2 = 1 if u0 - 1 > 0 else (-1 if u1 - 1 < 0 else 0)
        return (s1, s2) if s1 and s2 else None

    def quintic(self, b):
        """p of (5.5): x u^2 v^2 - (1-mu) s1 v^2 - mu s2 u^2; same sign as phi.  b = (x0,x1,m0,m1)."""
        s = self._axis((b[0], b[1], 0, 0, b[2], b[3]))
        if s is None:
            return None
        fp = self.fp
        x, y, mu, om, u, v, y2, u2, v2, s1, s2, one = self.geom((b[0], b[1], 0, 0, b[2], b[3]))
        p = fp.mul(x, fp.mul(u2, v2))
        p = fp.sub(p, fp.scal(s[0], fp.mul(om, v2)))
        p = fp.sub(p, fp.scal(s[1], fp.mul(mu, u2)))
        return [p], u2, v2

    def ge_phi(self, b):
        """phi = p / (u^2 v^2), b = (x0,x1,m0,m1)."""
        r = self.quintic(b)
        if r is None:
            return None
        p, u2, v2 = r
        d = self.fp.mul(u2, v2)
        if d[0] <= 0:
            return None
        return [self.fp.div(p[0], d)]

    def ge_dphi(self, b):
        if self._axis((b[0], b[1], 0, 0, b[2], b[3])) is None:
            return None
        fp = self.fp
        x, y, mu, om, u, v, y2, u2, v2, s1, s2, one = self.geom((b[0], b[1], 0, 0, b[2], b[3]))
        au = u if u[0] > 0 else fp.neg(u)
        av = v if v[0] > 0 else fp.neg(v)
        r = fp.add(one, fp.div(fp.scal(2, om), fp.mul(fp.sqr(au), au)))
        return [[fp.add(r, fp.div(fp.scal(2, mu), fp.mul(fp.sqr(av), av)))]]


def bisect_box(b):
    """Halve a rational box along its widest direction (pairs of coordinates)."""
    n = len(b) // 2
    widths = [b[2 * d + 1] - b[2 * d] for d in range(n)]
    d = max(range(n), key=lambda t: widths[t])
    if widths[d] == 0:
        return None
    mid = (b[2 * d] + b[2 * d + 1]) / 2
    lo, hi = list(b), list(b)
    lo[2 * d + 1] = mid
    hi[2 * d] = mid
    return tuple(lo), tuple(hi)


def confirm_sign(f, comp, sign, box, depth):
    """1: component comp of f has the given sign on the box; -1: the opposite sign somewhere; 0: unknown."""
    r = f(box)
    if r is not None:
        lo, hi = r[comp]
        if (sign > 0 and lo > 0) or (sign < 0 and hi < 0):
            return 1
        if (sign > 0 and hi < 0) or (sign < 0 and lo > 0):
            return -1
    if depth == 0:
        return 0
    parts = bisect_box(box)
    if parts is None:
        return 0
    res = [confirm_sign(f, comp, sign, p, depth - 1) for p in parts]
    if -1 in res:
        return -1
    return 1 if res == [1, 1] else 0


def hull(f, box, level):
    """Hull of the enclosures of f (list or matrix of intervals) on 2^level sub-boxes."""
    boxes = [box]
    for _ in range(level):
        nxt = []
        for b in boxes:
            p = bisect_box(b)
            nxt.extend(p if p else [b])
        boxes = nxt
    out = None
    for b in boxes:
        r = f(b)
        if r is None:
            return None
        if out is None:
            out = [list(row) if isinstance(row, list) else row for row in r]
            continue
        for a in range(len(r)):
            if isinstance(r[a], list):
                for c in range(len(r[a])):
                    out[a][c] = (min(out[a][c][0], r[a][c][0]), max(out[a][c][1], r[a][c][1]))
            else:
                out[a] = (min(out[a][0], r[a][0]), max(out[a][1], r[a][1]))
    return out


# ------------------------------------------------------------------ geometry of the records
class Slab:
    def __init__(self, edges, j):
        self.j, self.a, self.b = j, edges[j], edges[j + 1]
        self._c = {}

    def mu(self, km, im):
        key = (km, im)
        q = self._c.get(key)
        if q is None:
            q = self.a + (self.b - self.a) * Fr(im, 1 << km)
            self._c[key] = q
        return q


def cell_box(slab, cell):
    h, kx, ix, ky, iy, km, im = cell
    x0 = -2 + Fr(4 * ix, 1 << kx)
    x1 = -2 + Fr(4 * (ix + 1), 1 << kx)
    yb = -2 if h else 0
    y0 = yb + Fr(2 * iy, 1 << ky)
    y1 = yb + Fr(2 * (iy + 1), 1 << ky)
    return (x0, x1, y0, y1, slab.mu(km, im), slab.mu(km, im + 1))


def sq_min(a, b):
    return Fr(0) if a <= 0 <= b else min(a * a, b * b)


def sq_max(a, b):
    return max(a * a, b * b)


def region(b, kind):
    x0, x1, y0, y1, m0, m1 = b
    if kind == "F":
        return sq_min(x0, x1) + sq_min(y0, y1) >= 4
    if kind == "N1":
        return sq_max(x0 + m0, x1 + m1) + sq_max(y0, y1) <= Fr(1, 9)
    if kind == "N2":
        R = sq_max(x0 + m0 - 1, x1 + m1 - 1) + sq_max(y0, y1)
        return R <= Fr(1, 100) and 16 * R ** 3 <= m0 * m0
    return False


def tiles(cells, root):
    """True when the cells (kx,ix,ky,iy,km,im) tile the root cell by successive bisections."""
    total = sum(1 << (3 * 64 - c[0] - c[2] - c[4]) for c in cells)
    if total != 1 << (3 * 64 - root[0] - root[2] - root[4]):
        return False
    stack = [(list(cells), root)]
    while stack:
        cs, box = stack.pop()
        if len(cs) == 1:
            if cs[0] != box:
                return False
            continue
        if not cs:
            return False
        done = False
        for d in (0, 2, 4):
            kb, ib = box[d], box[d + 1]
            left, right, ok = [], [], True
            for c in cs:
                k = c[d]
                if k <= kb:
                    ok = False
                    break
                top = c[d + 1] >> (k - kb - 1)
                if top == 2 * ib:
                    left.append(c)
                elif top == 2 * ib + 1:
                    right.append(c)
                else:
                    ok = False
                    break
            if ok:
                lb, rb = list(box), list(box)
                lb[d], lb[d + 1] = kb + 1, 2 * ib
                rb[d], rb[d + 1] = kb + 1, 2 * ib + 1
                stack.append((left, tuple(lb)))
                stack.append((right, tuple(rb)))
                done = True
                break
        if not done:
            return False
    return True


def inside(inner, outer):
    return outer[0] <= inner[0] and inner[1] <= outer[1] and outer[2] <= inner[2] and inner[3] <= outer[3]


def disjoint(A, B):
    return A[1] < B[0] or B[1] < A[0] or A[3] < B[2] or B[3] < A[2]


# ------------------------------------------------------------------ tubes
def inverse(M):
    if len(M) == 1:
        return None if M[0][0] == 0 else [[1 / M[0][0]]]
    det = M[0][0] * M[1][1] - M[0][1] * M[1][0]
    if det == 0:
        return None
    return [[M[1][1] / det, -M[0][1] / det], [-M[1][0] / det, M[0][0] / det]]


def grid_round(q, bits=40):
    return Fr((q.numerator << bits) // q.denominator, 1 << bits)


def check_segment(model, version, slab, row, incl):
    """Re-derive the Krawczyk condition for one tube segment.  Returns (ok, X, Kbox, note)."""
    fp = model.fp
    i, km, im, k, g = row["i"], row["km"], row["im"], row["k"], row["g"]
    m0, m1 = slab.mu(km, im), slab.mu(km, im + 1)
    cx, cy, w = Fr(row["cx"], 1 << g), Fr(row["cy"], 1 << g), Fr(1, 1 << k)
    X = (cx - w, cx + w, cy - w, cy + w)
    if i in (1, 2, 3):
        if cy != 0:
            return False, X, None, "centre off the axis"
        geo = {1: cx - w > -m0 and cx + w < 1 - m1, 2: cx - w > 1 - m0, 3: cx + w < -m1}[i]
    else:
        ay = abs(cy)
        geo = (ay - w > 0 and (cy > 0) == (i == 4) and cx - w <= HALF - m1 and HALF - m0 <= cx + w
               and (ay - w) ** 2 < Fr(3, 4) < (ay + w) ** 2)
    if not geo:
        return False, X, None, "geometric condition"
    one_dim = version == "ge" and i in (1, 2, 3)
    mm = (m0 + m1) / 2
    if one_dim:
        F = lambda b: model.ge_phi((b[0], b[1], b[4], b[5]))
        J = lambda b: model.ge_dphi((b[0], b[1], b[4], b[5]))
        # off-axis part of the box: Q1 or Q2 of definite sign on [x] x [0, w] x M
        qb = (cx - w, cx + w, Fr(0), w, m0, m1)
        if not any(confirm_sign(model.ge_Q, c, s, qb, 6) == 1 for c in (0, 1) for s in (1, -1)):
            return False, X, None, "off-axis exclusion"
    elif version == "ge":
        F, J = model.ge_Q, model.ge_QJ
    else:
        F, J = model.naive_F, model.naive_J
    Jc = J((cx, cx, cy, cy, mm, mm))
    if Jc is None:
        return False, X, None, "Jacobian at the centre"
    n = len(Jc)
    Y = inverse([[grid_round(Fr(Jc[r][s][0] + Jc[r][s][1], 2 * fp.one)) for s in range(n)] for r in range(n)])
    if Y is None:
        return False, X, None, "singular centre Jacobian"
    Y = [[grid_round(t) for t in row_] for row_ in Y]
    note = "condition (3.1)"
    jbox = (X[0], X[1], Fr(0), Fr(0), m0, m1) if one_dim else X + (m0, m1)
    for level in (0, 3, 6, 9):
        Phi = hull(F, (cx, cx, cy, cy, m0, m1), min(level, 6))
        A = hull(J, jbox, level)
        if Phi is None or A is None:
            continue
        Phi = [fp.frac(t) for t in Phi]
        A = [[fp.frac(t) for t in row_] for row_ in A]
        rad = []
        for r in range(n):
            lo = hi = Fr(0)
            for s in range(n):
                p, q = sorted((Y[r][s] * Phi[s][0], Y[r][s] * Phi[s][1]))
                lo += p
                hi += q
            e = max(abs(lo), abs(hi))
            th = Fr(0)
            for s in range(n):
                lo = hi = Fr(1 if r == s else 0)
                for m in range(n):
                    p, q = sorted((Y[r][m] * A[m][s][0], Y[r][m] * A[m][s][1]))
                    lo -= q
                    hi -= p
                th += max(abs(lo), abs(hi))
            rad.append(e + w * th)
        if all(x <= incl * w for x in rad):
            if n == 1:
                rad = [rad[0], Fr(0)]
            return True, X, (cx - rad[0], cx + rad[0], cy - rad[1], cy + rad[1]), ""
    return False, X, None, note


def mirror(seg):
    X, Kb = seg["X"], seg["Kb"]
    r = dict(seg)
    r["X"] = (X[0], X[1], -X[3], -X[2])
    r["Kb"] = None if Kb is None else (Kb[0], Kb[1], -Kb[3], -Kb[2])
    r["i"] = 5
    return r


def gpos(s):
    return (s["j"] << D32) + s["lo"], (s["j"] << D32) + s["hi"]


# ------------------------------------------------------------------ main check
def check_version(out_dir, version, plan, model, result):
    edges = [Fr(s) for s in plan["mu_slab_edges"]]
    budget = int(plan["budget_tests_per_slab"])
    incl = Fr(plan["tube"]["inclusion_fraction"])
    depth = int(plan["checker"]["refine_depth_max"])
    nslab = len(edges) - 1
    rows = {j: {i: [] for i in range(1, 6)} for j in range(nslab)}
    opens = {j: [] for j in range(nslab)}
    mirrors = set()
    with open(os.path.join(out_dir, f"TUBES_{version}.jsonl"), encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["t"] == "seg":
                rows[r["j"]][r["i"]].append(r)
            elif r["t"] == "open":
                opens[r["j"]].append(r)
            elif r["t"] == "mirror":
                assert version == "ge" and r["i"] == 5 and r["of"] == 4
                mirrors.add(r["j"])
    report = {"version": version, "slabs": [], "problems": []}
    all_tubes = {i: [] for i in range(1, 6)}
    done = result["slabs_done"]
    for j in range(done):
        slab = Slab(edges, j)
        st = {"slab": j, "problems": []}
        tubes, attempts, seg_bad = {}, 0, 0
        blocked = False
        for i in range(1, 6):
            if version == "ge" and i == 5:
                if j not in mirrors or rows[j][5]:
                    st["problems"].append("tube 5 must be a mirror row")
                tubes[5] = [mirror(s) for s in tubes[4]]
                continue
            segs = []
            for r in rows[j][i]:
                ok, X, Kb, note = check_segment(model, version, slab, r, incl)
                if not ok:
                    seg_bad += 1
                    st["problems"].append(f"tube {i} segment ({r['km']},{r['im']}): {note}")
                segs.append({"i": i, "j": j, "km": r["km"], "im": r["im"], "X": X, "Kb": Kb, "ok": ok,
                             "lo": r["im"] << (D32 - r["km"]), "hi": (r["im"] + 1) << (D32 - r["km"])})
            segs.sort(key=lambda s: s["lo"])
            tubes[i] = segs
            op = [r for r in opens[j] if r["i"] == i]
            pieces = [(s["km"], s["im"]) for s in segs] + [(r["km"], r["im"]) for r in op]
            if not tiles([(0, 0, 0, 0, km, im) for km, im in pieces], (0, 0, 0, 0, 0, 0)):
                st["problems"].append(f"tube {i}: segments and open intervals do not tile the slab")
            attempts += len(segs) + sum(1 for r in op if r["why"] == "OD") + max(len(pieces) - 1, 0)
            blocked = blocked or any(r["why"] == "OB" for r in op)
        for i in range(1, 6):
            all_tubes[i].extend(tubes[i])
        starts = {i: [s["lo"] for s in tubes[i]] for i in tubes}
        hulls = {i: (min(s["X"][0] for s in tubes[i]), max(s["X"][1] for s in tubes[i]),
                     min(s["X"][2] for s in tubes[i]), max(s["X"][3] for s in tubes[i]))
                 for i in tubes if tubes[i]}
        # ledger
        leaves, per_half = {}, {0: [], 1: []}
        unconfirmed = contradicted = bad_rows = 0
        name = os.path.join(out_dir, f"SIGN_LEDGER_{version}_{j:02d}.jsonl.gz")
        with gzip.open(name, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                cell, kind, code = tuple(r[:7]), r[7], r[8]
                leaves[kind] = leaves.get(kind, 0) + 1
                per_half[cell[0]].append(cell[1:])
                if kind == "M":
                    if not (version == "ge" and cell == (1, 0, 0, 0, 0, 0, 0)):
                        bad_rows += 1
                    continue
                if version == "ge" and cell[0] != 0:
                    bad_rows += 1
                    continue
                if kind in ("OB", "OD"):
                    continue
                b = cell_box(slab, cell)
                lo, hi = cell[6] << (D32 - cell[5]), (cell[6] + 1) << (D32 - cell[5])
                if kind in ("F", "N1", "N2"):
                    if not region(b, kind):
                        bad_rows += 1
                elif kind == "T":
                    cur, ok = lo, 1 <= code <= 5
                    if ok:
                        first = max(bisect_right(starts[code], lo) - 1, 0)
                        for s in tubes[code][first:]:
                            if s["hi"] <= cur:
                                continue
                            if s["lo"] > cur or not s["ok"] or not inside(b[:4], s["X"]):
                                ok = False
                                break
                            cur = s["hi"]
                            if cur >= hi:
                                break
                        ok = ok and cur >= hi
                    if not ok:
                        bad_rows += 1
                elif kind == "E":
                    res = 1
                    if version == "naive":
                        if code not in (1, 2, 3, 4):
                            bad_rows += 1
                            continue
                        res = confirm_sign(model.naive_F, (code - 1) // 2, 1 if code % 2 else -1, b, depth)
                    else:
                        q, p = code & 7, code >> 3
                        touches = b[2] == 0
                        if q not in (1, 2, 3, 4) or (p not in (1, 2) if touches else p != 0):
                            bad_rows += 1
                            continue
                        res = confirm_sign(model.ge_Q, (q - 1) // 2, 1 if q % 2 else -1, b, depth)
                        if res == 1 and touches:
                            # phi increases in x (5.4) and has the sign of the quintic (5.5): on a box
                            # inside one axis interval, phi > 0 follows from p > 0 on the left edge
                            # and phi < 0 from p < 0 on the right edge.
                            if model._axis(b) is None:
                                res = 0
                            else:
                                xe = b[0] if p == 1 else b[1]
                                res = confirm_sign(lambda t: (lambda z: None if z is None else z[0])(model.quintic(t)),
                                                   0, 1 if p == 1 else -1, (xe, xe, b[4], b[5]), depth)
                    if res == 0:
                        unconfirmed += 1
                    elif res < 0:
                        contradicted += 1
                else:
                    bad_rows += 1
                    continue
                if kind != "T":
                    for i, hl in hulls.items():
                        if b[1] < hl[0] or b[0] > hl[1] or b[3] < hl[2] or b[2] > hl[3]:
                            continue
                        first = max(bisect_right(starts[i], lo) - 2, 0)
                        for s in tubes[i][first:]:
                            if s["lo"] > hi:
                                break
                            if s["Kb"] is not None and s["hi"] >= lo and inside(s["Kb"], b[:4]):
                                contradicted += 1
        if version == "ge":
            tiling = tiles(per_half[0], (0, 0, 0, 0, 0, 0)) and per_half[1] == [(0, 0, 0, 0, 0, 0)]
        else:
            tiling = tiles(per_half[0], (0, 0, 0, 0, 0, 0)) and tiles(per_half[1], (0, 0, 0, 0, 0, 0))
        roots = 1 if version == "ge" else 2
        tested_leaves = leaves.get("E", 0) + leaves.get("OD", 0)
        n_tree = sum(leaves.values()) - leaves.get("M", 0)
        cell_tests = 0 if blocked else tested_leaves + (n_tree - roots)
        st.update(leaves=leaves, tiling=tiling, tests=attempts + cell_tests, segments_failed=seg_bad,
                  unconfirmed=unconfirmed, contradicted=contradicted, bad_rows=bad_rows,
                  tube_open=len(opens[j]),
                  open_boxes=leaves.get("OB", 0) + leaves.get("OD", 0), excluded_boxes=leaves.get("E", 0))
        if contradicted or not tiling or bad_rows or st["tests"] > budget:
            status = "INCONSISTENT"
        elif leaves.get("OB", 0) or any(r["why"] == "OB" for r in opens[j]):
            status = "BUDGET"
        elif leaves.get("OD", 0) or opens[j] or unconfirmed or seg_bad:
            status = "UNRESOLVED"
        else:
            status = "COVERED"
        st["status"] = status
        report["slabs"].append(st)
    # separation and continuation over all slabs (DERIVATION section 6, items 4 and 5)
    failures = []
    for i, segs in all_tubes.items():
        for s, t in zip(segs, segs[1:]):
            if gpos(s)[1] != gpos(t)[0] or s["Kb"] is None or t["Kb"] is None:
                continue
            if not (inside(s["Kb"], t["X"]) or inside(t["Kb"], s["X"])):
                failures.append(["continuation", i, s["j"], t["j"]])
    for i in range(1, 6):
        for k in range(i + 1, 6):
            B, p = all_tubes[k], 0
            for s in all_tubes[i]:
                slo, shi = gpos(s)
                while p < len(B) and gpos(B[p])[1] < slo:
                    p += 1
                q = p
                while q < len(B) and gpos(B[q])[0] <= shi:
                    if not disjoint(s["X"], B[q]["X"]):
                        failures.append(["separation", [i, k], s["j"], B[q]["j"]])
                    q += 1
    for f in failures:
        for j in set(f[2:]):
            if j < len(report["slabs"]) and report["slabs"][j]["status"] == "COVERED":
                report["slabs"][j]["status"] = "UNRESOLVED"
    report["tube_criteria_failures"] = failures
    order = ["INCONSISTENT", "PARTIAL", "BUDGET", "UNRESOLVED", "COVERED"]
    statuses = [s["status"] for s in report["slabs"]] + (["PARTIAL"] if done < nslab else [])
    report["status"] = min(statuses, key=order.index) if statuses else "PARTIAL"
    # agreement with RESULT.json
    agree = True
    for st, rs in zip(report["slabs"], result["slabs"]):
        same = (st["leaves"] == rs["leaves"] and st["tests"] == rs["tests"]
                and st["open_boxes"] == rs["open_boxes"] and st["excluded_boxes"] == rs["excluded_boxes"]
                and st["tube_open"] == rs["tube_open"] and st["status"] == rs["status"])
        st["agrees_with_result"] = same
        agree = agree and same
    report["agrees_with_result"] = agree and len(report["slabs"]) == len(result["slabs"])
    return report, all_tubes


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out_dir = sys.argv[1]
    with open(os.path.join(out_dir, "RESULT.json"), encoding="utf-8") as f:
        result = json.load(f)
    plan_path = os.path.join(out_dir, "PLAN_INPUTS.json")
    with open(plan_path, encoding="utf-8") as f:
        plan = json.load(f)
    sums_ok = True
    with open(os.path.join(out_dir, "RESULT_SHA256SUMS.txt"), encoding="utf-8") as f:
        for line in f:
            digest, name = line.rstrip("\n").split("  ", 1)
            sums_ok = sums_ok and sha256_file(os.path.join(out_dir, name)) == digest
    model = Model(int(plan["checker"]["fixed_point_bits"]))
    out = {"schema": 1, "state": "DIAGNOSTIC_ONLY",
           "note": "re-reading by the maker's second code path; not an audit",
           "inputs_sha256_matches": sha256_file(plan_path) == result["inputs_sha256"],
           "result_sha256sums_match": sums_ok, "versions": {}}
    tubes = {}
    for version, res in result["versions"].items():
        rep, tubes[version] = check_version(out_dir, version, plan, model, res)
        out["versions"][version] = rep
    if "naive" in tubes and "ge" in tubes:
        bad = []
        for i in range(1, 6):
            B, p = tubes["ge"][i], 0
            for s in tubes["naive"][i]:
                slo, shi = gpos(s)
                while p < len(B) and gpos(B[p])[1] < slo:
                    p += 1
                q = p
                while q < len(B) and gpos(B[q])[0] <= shi:
                    if s["Kb"] is not None and B[q]["Kb"] is not None and disjoint(s["Kb"], B[q]["Kb"]):
                        bad.append([i, s["j"], B[q]["j"]])
                    q += 1
        out["cross_version_position_boxes_disjoint"] = bad
        if bad:
            for rep in out["versions"].values():
                rep["status"] = "INCONSISTENT"
    for version, rep in out["versions"].items():
        rep["status_matches_result"] = rep["status"] == result["versions"][version]["status"]
    out["agreement"] = bool(out["inputs_sha256_matches"] and sums_ok and all(
        rep["agrees_with_result"] and rep["status_matches_result"] for rep in out["versions"].values()))
    with open(os.path.join(out_dir, "INDEPENDENT_CHECK.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
        f.write("\n")
    for version, rep in out["versions"].items():
        un = sum(s["unconfirmed"] for s in rep["slabs"])
        co = sum(s["contradicted"] for s in rep["slabs"])
        print(f"{version}: re-read status {rep['status']}; agrees with RESULT.json: {rep['agrees_with_result']}; "
              f"unconfirmed {un}; contradicted {co}")
    print("agreement:", out["agreement"])
    sys.exit(0 if out["agreement"] else 1)


if __name__ == "__main__":
    main()
