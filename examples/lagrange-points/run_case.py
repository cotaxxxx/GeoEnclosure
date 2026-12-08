#!/usr/bin/env python3
"""Runner for the Lagrange-point example (naive and GeoEnclosure versions).

Follows PLAN.md and DERIVATION.md.  All decisions that enter the ledger are made
either by exact rational arithmetic (regions, tube membership, Krawczyk condition)
or by reading the sign of an outward-rounded binary64 enclosure from the kernel.

Usage:
    python3 -B run_case.py --inputs PLAN_INPUTS.json OUTPUT_DIRECTORY
"""
import argparse
import ctypes
import gzip
import hashlib
import json
import math
import os
import platform
import sys
import time
from bisect import bisect_right
from collections import deque
from decimal import Decimal
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
INF = math.inf
D32 = 32  # resolution of mu positions inside a slab (>= every mu depth limit)
HALF = Fr(1, 2)
THREE_QUARTERS = Fr(3, 4)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fdown(q):
    """Largest binary64 not above the rational q."""
    f = q.numerator / q.denominator
    return math.nextafter(f, -INF) if Fr(f) > q else f


def fup(q):
    """Smallest binary64 not below the rational q."""
    f = q.numerator / q.denominator
    return math.nextafter(f, INF) if Fr(f) < q else f


def frs(q):
    return f"{q.numerator}/{q.denominator}"


def mag(lo, hi):
    return max(abs(lo), abs(hi))


def scale(y, lo, hi):
    a, b = y * lo, y * hi
    return (a, b) if a <= b else (b, a)


class Kernel:
    def __init__(self, path):
        lib = ctypes.CDLL(path)
        self.b = (ctypes.c_double * 6)()
        self.o = (ctypes.c_double * 6)()
        for name in ("lk_naive_F", "lk_naive_J", "lk_ge_Q", "lk_ge_QJ", "lk_ge_phi", "lk_ge_dphi"):
            fn = getattr(lib, name)
            fn.restype = ctypes.c_int
            fn.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            setattr(self, "_" + name[3:], fn)
        lib.lk_env.restype = ctypes.c_int
        self.env = lib.lk_env()
        self.path = path

    def _call6(self, fn, n, xl, xh, yl, yh, ml, mh):
        b = self.b
        b[0] = xl; b[1] = xh; b[2] = yl; b[3] = yh; b[4] = ml; b[5] = mh
        if not fn(b, self.o):
            return None
        return self.o[:n]

    def _call4(self, fn, xl, xh, ml, mh):
        b = self.b
        b[0] = xl; b[1] = xh; b[2] = ml; b[3] = mh
        if not fn(b, self.o):
            return None
        return self.o[:2]

    def naive_F(self, *a): return self._call6(self._naive_F, 4, *a)
    def naive_J(self, *a): return self._call6(self._naive_J, 6, *a)
    def ge_Q(self, *a): return self._call6(self._ge_Q, 4, *a)
    def ge_QJ(self, *a): return self._call6(self._ge_QJ, 6, *a)
    def ge_phi(self, *a): return self._call4(self._ge_phi, *a)
    def ge_dphi(self, *a): return self._call4(self._ge_dphi, *a)


class Plan:
    def __init__(self, path):
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        self.raw = d
        self.path = path
        self.edges = [Fr(s) for s in d["mu_slab_edges"]]
        assert all(a < b for a, b in zip(self.edges, self.edges[1:]))
        assert d["root_x"] == ["-2", "2"] and d["root_y_upper"] == ["0", "2"] and d["root_y_lower"] == ["-2", "0"]
        assert Fr(d["far_radius_sq"]) == 4
        self.near1 = Fr(d["near1_radius_sq"])
        self.near2cap = Fr(d["near2_radius_sq_cap"])
        self.near2coef = int(d["near2_coefficient"])
        assert self.near1 == Fr(1, 9) and self.near2cap == Fr(1, 100) and self.near2coef == 16
        self.budget = int(d["budget_tests_per_slab"])
        self.maxd = (int(d["max_depth"]["x"]), int(d["max_depth"]["y"]), int(d["max_depth"]["mu"]))
        t = d["tube"]
        self.tdepth = int(t["mu_depth_max"])
        self.grid = int(t["centre_grid_bits"])
        self.steps = int(t["centre_bisection_steps"])
        self.infl = int(t["inflation"])
        self.kmin, self.kmax = int(t["k_min"]), int(t["k_max"])
        self.incl = Fr(t["inclusion_fraction"])
        assert max(self.maxd[2], self.tdepth) <= D32 and self.maxd[0] <= 40 and self.maxd[1] <= 40
        self.cgrid = int(d["classical"]["centre_grid_bits"])
        self.ckmax = int(d["classical"]["k_max"])
        self.literature = d["classical"]["literature_file"]
        # Lemma N1 (DERIVATION section 1): (1 + 27 mu/4)/27 < 1 - mu at the largest mu;
        # the left side grows and the right side falls with mu.  Lemmas F and N2 hold for mu in (0, 1].
        mu_max = self.edges[-1]
        assert 0 < self.edges[0] and mu_max < 1
        assert (1 + Fr(27, 4) * mu_max) / 27 < 1 - mu_max, "Lemma N1 does not hold on this mu range"


class Slab:
    """One mu slab [a, b]; mu positions are counted in units of (b - a) / 2^32."""

    def __init__(self, plan, j):
        self.j = j
        self.a, self.b = plan.edges[j], plan.edges[j + 1]
        self.wf = float(self.b - self.a)
        s = 0
        while not (Fr(1, 2 ** s) <= Fr(1, 10) and 4 * Fr(1, 2 ** (3 * s)) <= self.a):
            s += 1
        self.tau = math.ldexp(1.0, -s)
        self._pts = {}

    def point(self, km, im):
        """(rational, float below, float above) of the mu grid point im / 2^km of the slab."""
        while km > 0 and im % 2 == 0:
            km -= 1
            im //= 2
        key = (km, im)
        r = self._pts.get(key)
        if r is None:
            q = self.a + (self.b - self.a) * Fr(im, 2 ** km)
            r = (q, fdown(q), fup(q))
            self._pts[key] = r
        return r


def axis_centre(i, mu, steps):
    """Floating-point bisection for the collinear point i at the mass ratio mu (not rigorous)."""
    if i == 1:
        lo, hi, s1, s2 = -mu, 1.0 - mu, 1.0, -1.0
    elif i == 2:
        lo, hi, s1, s2 = 1.0 - mu, 2.0, 1.0, 1.0
    else:
        lo, hi, s1, s2 = -2.0, -mu, -1.0, -1.0
    for _ in range(steps):
        mid = 0.5 * (lo + hi)
        if mid <= lo or mid >= hi:
            break
        u = mid + mu
        v = u - 1.0
        f = mid - s1 * (1.0 - mu) / (u * u) - s2 * mu / (v * v)
        if f > 0.0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


class Engine:
    def __init__(self, plan, kernel, version):
        assert version in ("naive", "ge")
        self.plan, self.K, self.version = plan, kernel, version

    # ---------------------------------------------------------------- tubes
    def attempt(self, i, mlo, mhi, grid, kmax):
        """One Krawczyk attempt for point i on mu in [mlo, mhi] (rationals).

        Returns a dict with ok=True and the record on success, ok=False otherwise."""
        K, plan, ge = self.K, self.plan, self.version == "ge"
        ml, mh = fdown(mlo), fup(mhi)
        mm = float((mlo + mhi) / 2)
        scale2 = 2 ** grid
        collinear = i in (1, 2, 3)
        if collinear:
            cxi, cyi = round(axis_centre(i, mm, plan.steps) * scale2), 0
        else:
            cxi = round((0.5 - mm) * scale2)
            cyi = math.isqrt(3 << (2 * grid - 2))
            if i == 5:
                cyi = -cyi
        cx, cy = cxi / scale2, cyi / scale2
        assert Fr(cx) == Fr(cxi, scale2) and Fr(cy) == Fr(cyi, scale2)
        fail = {"ok": False}
        one_dim = ge and collinear
        # enclosure of F at the centre over the mu interval, and the point Jacobian at mid mu
        if one_dim:
            o = K.ge_phi(cx, cx, ml, mh)
            a = K.ge_dphi(cx, cx, mm, mm)
            if o is None or a is None:
                return fail
            ac = 0.5 * (a[0] + a[1])
            if not (ac != 0.0 and math.isfinite(1.0 / ac)):
                return fail
            Y = [[Fr(1.0 / ac)]]
            Phi = [(Fr(o[0]), Fr(o[1]))]
        else:
            if ge:
                o = K.ge_Q(cx, cx, cy, cy, ml, mh)
                a = K.ge_QJ(cx, cx, cy, cy, mm, mm)
                if o is None or a is None:
                    return fail
                a11, a12, a21, a22 = (0.5 * (a[0] + a[1]), 0.5 * (a[2] + a[3]),
                                      0.5 * (a[4] + a[5]), 0.5 * (a[2] + a[3]))
            else:
                o = K.naive_F(cx, cx, cy, cy, ml, mh)
                a = K.naive_J(cx, cx, cy, cy, mm, mm)
                if o is None or a is None:
                    return fail
                a11, a12, a22 = 0.5 * (a[0] + a[1]), 0.5 * (a[2] + a[3]), 0.5 * (a[4] + a[5])
                a21 = a12
            det = a11 * a22 - a12 * a21
            if det == 0.0 or not math.isfinite(det):
                return fail
            yf = [[a22 / det, -a12 / det], [-a21 / det, a11 / det]]
            if not all(math.isfinite(t) for row in yf for t in row):
                return fail
            Y = [[Fr(t) for t in row] for row in yf]
            Phi = [(Fr(o[0]), Fr(o[1])), (Fr(o[2]), Fr(o[3]))]
        n = len(Y)
        e = []
        for r in range(n):
            lo = hi = Fr(0)
            for s in range(n):
                p, q = scale(Y[r][s], *Phi[s])
                lo += p
                hi += q
            e.append(mag(lo, hi))
        emax = max(e)
        k = kmax
        while k > plan.kmin and Fr(1, 2 ** k) < plan.infl * emax:
            k -= 1
        w = math.ldexp(1.0, -k)
        wq = Fr(1, 2 ** k)
        cxq, cyq = Fr(cxi, scale2), Fr(cyi, scale2)
        # common geometric conditions (DERIVATION section 6, item 6), exact
        if i == 1:
            geo = cxq - wq > -mlo and cxq + wq < 1 - mhi
        elif i == 2:
            geo = cxq - wq > 1 - mlo
        elif i == 3:
            geo = cxq + wq < -mhi
        else:
            ay = abs(cyq)
            geo = (ay - wq > 0 and cxq - wq <= HALF - mhi and HALF - mlo <= cxq + wq
                   and (ay - wq) ** 2 < THREE_QUARTERS < (ay + wq) ** 2)
        if not geo:
            return fail
        xl, xh = cx - w, cx + w
        yl, yh = cy - w, cy + w
        assert Fr(xl) == cxq - wq and Fr(xh) == cxq + wq and Fr(yl) == cyq - wq and Fr(yh) == cyq + wq
        if one_dim:
            a = K.ge_dphi(xl, xh, ml, mh)
            if a is None:
                return fail
            A = [[(Fr(a[0]), Fr(a[1]))]]
            q = K.ge_Q(xl, xh, 0.0, w, ml, mh)          # off-axis part of the box, y in [0, w]
            if q is None or not (q[0] > 0.0 or q[1] < 0.0 or q[2] > 0.0 or q[3] < 0.0):
                return fail
        elif ge:
            a = K.ge_QJ(xl, xh, yl, yh, ml, mh)
            if a is None:
                return fail
            t = [(Fr(a[2 * m]), Fr(a[2 * m + 1])) for m in range(3)]
            A = [[t[0], t[1]], [t[2], t[1]]]
        else:
            a = K.naive_J(xl, xh, yl, yh, ml, mh)
            if a is None:
                return fail
            t = [(Fr(a[2 * m]), Fr(a[2 * m + 1])) for m in range(3)]
            A = [[t[0], t[1]], [t[1], t[2]]]
        th = []
        for r in range(n):
            tot = Fr(0)
            for s in range(n):
                lo = hi = Fr(1 if r == s else 0)
                for m in range(n):
                    p, q = scale(Y[r][m], *A[m][s])
                    lo -= q
                    hi -= p
                tot += mag(lo, hi)
            th.append(tot)
        rad = [e[r] + wq * th[r] for r in range(n)]
        if not all(x <= plan.incl * wq for x in rad):
            return fail
        if n == 1:
            rad = [rad[0], Fr(0)]
        return {"ok": True, "cxi": cxi, "cyi": cyi, "grid": grid, "k": k, "e": e, "th": th,
                "X": (xl, xh, yl, yh),
                "Kb": (cxq - rad[0], cxq + rad[0], cyq - rad[1], cyq + rad[1])}

    def build_tubes(self, slab, st, tube_file):
        """Tube segments for one slab.  Returns {i: [segment, ...]} sorted in mu, and the open list.

        Each accepted segment is written to the tube file at once; in memory only its box X and an
        outward-rounded binary64 copy of its position box are kept."""
        plan = self.plan
        tubes, opened = {}, []
        ids = (1, 2, 3, 4) if self.version == "ge" else (1, 2, 3, 4, 5)
        for i in ids:
            segs = []
            queue = deque([(0, 0)])
            while queue:
                km, im = queue.popleft()
                if st["tests"] >= plan.budget:
                    opened.append((i, km, im, "OB"))
                    continue
                st["tests"] += 1
                st["tube_attempts"][str(i)] += 1
                mlo, mhi = slab.point(km, im)[0], slab.point(km, im + 1)[0]
                r = self.attempt(i, mlo, mhi, plan.grid, plan.kmax)
                if r["ok"]:
                    tube_file.write(json.dumps({"t": "seg", "i": i, "j": slab.j, "km": km, "im": im,
                                                "cx": r["cxi"], "cy": r["cyi"], "g": r["grid"], "k": r["k"],
                                                "e": [frs(x) for x in r["e"]],
                                                "th": [frs(x) for x in r["th"]]}) + "\n")
                    kb = r["Kb"]
                    segs.append({"i": i, "j": slab.j, "km": km, "im": im, "X": r["X"],
                                 "Kb": (fdown(kb[0]), fup(kb[1]), fdown(kb[2]), fup(kb[3])),
                                 "lo32": im << (D32 - km), "hi32": (im + 1) << (D32 - km)})
                elif km < plan.tdepth:
                    queue.append((km + 1, 2 * im))
                    queue.append((km + 1, 2 * im + 1))
                else:
                    opened.append((i, km, im, "OD"))
            segs.sort(key=lambda s: s["lo32"])
            tubes[i] = segs
        if self.version == "ge":
            tubes[5] = [mirror_segment(s) for s in tubes[4]]
            tube_file.write(json.dumps({"t": "mirror", "i": 5, "of": 4, "j": slab.j}) + "\n")
        for (i, km, im, why) in opened:
            tube_file.write(json.dumps({"t": "open", "i": i, "j": slab.j, "km": km, "im": im, "why": why}) + "\n")
        return tubes, opened

    # ---------------------------------------------------------------- cells
    def cell_test(self, xl, xh, yl, yh, ml, mh):
        """Version-specific sign test.  Returns a positive witness code, or 0."""
        K = self.K
        if self.version == "naive":
            o = K.naive_F(xl, xh, yl, yh, ml, mh)
            if o is None:
                return 0
            if o[0] > 0.0: return 1
            if o[1] < 0.0: return 2
            if o[2] > 0.0: return 3
            if o[3] < 0.0: return 4
            return 0
        o = K.ge_Q(xl, xh, yl, yh, ml, mh)
        if o is None:
            return 0
        if o[0] > 0.0: q = 1
        elif o[1] < 0.0: q = 2
        elif o[2] > 0.0: q = 3
        elif o[3] < 0.0: q = 4
        else: return 0
        if yl > 0.0:
            return q
        assert yl == 0.0
        p = K.ge_phi(xl, xh, ml, mh)
        if p is None:
            return 0
        if p[0] > 0.0: return q + 8
        if p[1] < 0.0: return q + 16
        return 0

    def run_slab(self, slab, out_dir, tube_file):
        plan, version = self.plan, self.version
        st = {"slab": slab.j, "mu": [frs(slab.a), frs(slab.b)], "tests": 0,
              "tube_attempts": {str(i): 0 for i in range(1, 6)},
              "leaves": {}, "depth_max": {"x": 0, "y": 0, "mu": 0}}
        c0, w0 = time.process_time(), time.perf_counter()
        tubes, opened = self.build_tubes(slab, st, tube_file)
        st["tube_segments"] = {str(i): len(tubes[i]) for i in range(1, 6)}
        st["tube_open"] = len(opened)
        st["cpu_tubes_s"] = time.process_time() - c0
        st["wall_tubes_s"] = time.perf_counter() - w0
        c1, w1 = time.process_time(), time.perf_counter()
        hulls = {}
        for i in range(1, 6):
            if tubes[i]:
                hulls[i] = (min(s["X"][0] for s in tubes[i]), max(s["X"][1] for s in tubes[i]),
                            min(s["X"][2] for s in tubes[i]), max(s["X"][3] for s in tubes[i]))
        starts = {i: [s["lo32"] for s in tubes[i]] for i in tubes}
        leaves = st["leaves"]
        inconsistent = []
        name = os.path.join(out_dir, f"SIGN_LEDGER_{version}_{slab.j:02d}.jsonl.gz")
        raw = open(name, "wb")
        gz = gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=6, mtime=0)

        dm = st["depth_max"]

        def leaf(cell, kind, code):
            leaves[kind] = leaves.get(kind, 0) + 1
            if kind != "M":
                if cell[1] > dm["x"]: dm["x"] = cell[1]
                if cell[3] > dm["y"]: dm["y"] = cell[3]
                if cell[5] > dm["mu"]: dm["mu"] = cell[5]
            gz.write((json.dumps(list(cell) + [kind, code], separators=(",", ":")) + "\n").encode())

        tubes_blocked = any(why == "OB" for (_, _, _, why) in opened)
        queue = deque()
        if version == "ge":
            queue.append((0, 0, 0, 0, 0, 0, 0))
            leaf((1, 0, 0, 0, 0, 0, 0), "M", 0)
        else:
            queue.append((0, 0, 0, 0, 0, 0, 0))
            queue.append((1, 0, 0, 0, 0, 0, 0))
        if tubes_blocked:
            while queue:
                leaf(queue.popleft(), "OB", 0)
        maxd, budget = plan.maxd, plan.budget
        while queue:
            cell = queue.popleft()
            h, kx, ix, ky, iy, km, im = cell
            xl = -2.0 + math.ldexp(ix, 2 - kx)
            xh = -2.0 + math.ldexp(ix + 1, 2 - kx)
            yb = -2.0 if h else 0.0
            yl = yb + math.ldexp(iy, 1 - ky)
            yh = yb + math.ldexp(iy + 1, 1 - ky)
            mq0, ml, _ = slab.point(km, im)
            mq1, _, mh = slab.point(km, im + 1)
            lo32, hi32 = im << (D32 - km), (im + 1) << (D32 - km)
            kind, code = classify(plan, xl, xh, yl, yh, mq0, mq1), 0
            if kind is None:
                i = tube_of(tubes, starts, hulls, xl, xh, yl, yh, lo32, hi32)
                if i:
                    kind, code = "T", i
            if kind is None:
                if st["tests"] >= budget:
                    leaf(cell, "OB", 0)
                    continue
                st["tests"] += 1
                code = self.cell_test(xl, xh, yl, yh, ml, mh)
                if code:
                    kind = "E"
            if kind is not None:
                if kind != "T" and holds_kbox(tubes, hulls, xl, xh, yl, yh, lo32, hi32):
                    inconsistent.append(list(cell))
                leaf(cell, kind, code)
                continue
            d = split_direction(slab, kx, ky, km, xl, xh, yl, yh, ml, mh, maxd)
            if d is None:
                leaf(cell, "OD", 0)
            elif d == 0:
                queue.append((h, kx + 1, 2 * ix, ky, iy, km, im))
                queue.append((h, kx + 1, 2 * ix + 1, ky, iy, km, im))
            elif d == 1:
                queue.append((h, kx, ix, ky + 1, 2 * iy, km, im))
                queue.append((h, kx, ix, ky + 1, 2 * iy + 1, km, im))
            else:
                queue.append((h, kx, ix, ky, iy, km + 1, 2 * im))
                queue.append((h, kx, ix, ky, iy, km + 1, 2 * im + 1))
        gz.close()
        raw.close()
        st["cpu_cells_s"] = time.process_time() - c1
        st["wall_cells_s"] = time.perf_counter() - w1
        st["excluded_boxes"] = leaves.get("E", 0)
        st["open_boxes"] = leaves.get("OB", 0) + leaves.get("OD", 0)
        st["inconsistent_cells"] = inconsistent
        st["ledger"] = os.path.basename(name)
        if inconsistent:
            st["status"] = "INCONSISTENT"
        elif leaves.get("OB", 0) or any(why == "OB" for (_, _, _, why) in opened):
            st["status"] = "BUDGET"
        elif leaves.get("OD", 0) or opened:
            st["status"] = "UNRESOLVED"
        else:
            st["status"] = "COVERED"
        return st, tubes


def mirror_segment(s):
    r = dict(s)
    xl, xh, yl, yh = s["X"]
    a, b, c, d = s["Kb"]
    r.update(i=5, X=(xl, xh, -yh, -yl), Kb=(a, b, -d, -c))
    return r


def classify(plan, xl, xh, yl, yh, mq0, mq1):
    """Exact region test of DERIVATION section 7.2.  Floats only reject clear cases."""
    mx = 0.0 if xl <= 0.0 <= xh else min(xl * xl, xh * xh)
    my = 0.0 if yl <= 0.0 <= yh else min(yl * yl, yh * yh)
    if mx + my >= 3.99:
        X0, X1, Y0, Y1 = Fr(xl), Fr(xh), Fr(yl), Fr(yh)
        qx = Fr(0) if X0 <= 0 <= X1 else min(X0 * X0, X1 * X1)
        qy = Fr(0) if Y0 <= 0 <= Y1 else min(Y0 * Y0, Y1 * Y1)
        if qx + qy >= 4:
            return "F"
    my2 = max(yl * yl, yh * yh)
    if my2 > 0.2:
        return None
    m0, m1 = float(mq0), float(mq1)
    u0, u1 = xl + m0, xh + m1
    if max(u0 * u0, u1 * u1) + my2 <= 0.112:
        U0, U1 = Fr(xl) + mq0, Fr(xh) + mq1
        Y2 = max(Fr(yl) ** 2, Fr(yh) ** 2)
        if max(U0 * U0, U1 * U1) + Y2 <= plan.near1:
            return "N1"
    v0, v1 = u0 - 1.0, u1 - 1.0
    if max(v0 * v0, v1 * v1) + my2 <= 0.0101:
        V0, V1 = Fr(xl) + mq0 - 1, Fr(xh) + mq1 - 1
        R = max(V0 * V0, V1 * V1) + max(Fr(yl) ** 2, Fr(yh) ** 2)
        if R <= plan.near2cap and plan.near2coef * R ** 3 <= mq0 * mq0:
            return "N2"
    return None


def tube_of(tubes, starts, hulls, xl, xh, yl, yh, lo32, hi32):
    """Tube i such that the cell lies in every segment box whose mu interval overlaps the cell's
    mu interval with positive length, and these segments cover it (DERIVATION section 6, item 3)."""
    for i, hull in hulls.items():
        if xl < hull[0] or xh > hull[1] or yl < hull[2] or yh > hull[3]:
            continue
        segs = tubes[i]
        n = bisect_right(starts[i], lo32) - 1
        if n < 0:
            continue
        cur, ok = lo32, True
        while n < len(segs):
            s = segs[n]
            if s["lo32"] > cur or s["hi32"] <= cur:
                ok = False
                break
            X = s["X"]
            if xl < X[0] or xh > X[1] or yl < X[2] or yh > X[3]:
                ok = False
                break
            cur = s["hi32"]
            if cur >= hi32:
                break
            n += 1
        if ok and cur >= hi32:
            return i
    return 0


def holds_kbox(tubes, hulls, xl, xh, yl, yh, lo32, hi32):
    """True when the cell contains the position box of a tube segment whose mu interval meets
    the cell's mu interval: a box declared free of zeros would then contain a zero."""
    for i, hull in hulls.items():
        if xh < hull[0] or xl > hull[1] or yh < hull[2] or yl > hull[3]:
            continue
        for s in tubes[i]:
            if s["lo32"] <= hi32 and s["hi32"] >= lo32:
                a, b, c, d = s["Kb"]
                if xl <= a and b <= xh and yl <= c and d <= yh:
                    return True
    return False


def split_direction(slab, kx, ky, km, xl, xh, yl, yh, ml, mh, maxd):
    """Direction with the largest score (w_x, w_y, S w_mu); DERIVATION section 7.3."""
    xc, yc, mc = 0.5 * (xl + xh), 0.5 * (yl + yh), 0.5 * (ml + mh)
    u = xc + mc
    v = u - 1.0
    r1 = max(math.sqrt(u * u + yc * yc), 1.0 / 3.0)
    r2 = max(math.sqrt(v * v + yc * yc), slab.tau)
    a = 1.0 / (r1 * r1) + 1.0 / (r2 * r2)
    b = 2.0 * (1.0 - mc) / (r1 * r1 * r1) + 2.0 * mc / (r2 * r2 * r2)
    s = (a + b) / (1.0 + b)
    best, d = -1.0, None
    for score, direction, depth in ((math.ldexp(4.0, -kx), 0, kx), (math.ldexp(2.0, -ky), 1, ky),
                                    (s * slab.wf * math.ldexp(1.0, -km), 2, km)):
        if depth < maxd[direction] and score > best:
            best, d = score, direction
    return d


def boxes_disjoint(A, B):
    return A[1] < B[0] or B[1] < A[0] or A[3] < B[2] or B[3] < A[2]


def box_inside(inner, outer):
    return (outer[0] <= inner[0] and inner[1] <= outer[1] and outer[2] <= inner[2] and inner[3] <= outer[3])


def global_position(s):
    return (s["j"] << D32) + s["lo32"], (s["j"] << D32) + s["hi32"]


def tube_criteria(all_tubes):
    """Separation and continuation (DERIVATION section 6, items 4 and 5) over all slabs.

    all_tubes: {i: [segments in increasing mu]}.  Returns a list of failures."""
    failures = []
    for i, segs in all_tubes.items():
        for s, t in zip(segs, segs[1:]):
            if global_position(s)[1] != global_position(t)[0]:
                continue  # a gap: already reported as an open mu interval
            if not (box_inside(s["Kb"], t["X"]) or box_inside(t["Kb"], s["X"])):
                failures.append({"kind": "continuation", "i": i, "slabs": [s["j"], t["j"]],
                                 "at": [s["km"], s["im"], t["km"], t["im"]]})
    ids = sorted(all_tubes)
    for n, i in enumerate(ids):
        for k in ids[n + 1:]:
            A, B = all_tubes[i], all_tubes[k]
            p = 0
            for s in A:
                slo, shi = global_position(s)
                while p < len(B) and global_position(B[p])[1] < slo:
                    p += 1
                q = p
                while q < len(B) and global_position(B[q])[0] <= shi:
                    if not boxes_disjoint(s["X"], B[q]["X"]):
                        failures.append({"kind": "separation", "i": [i, k], "slabs": [s["j"], B[q]["j"]],
                                         "at": [s["km"], s["im"], B[q]["km"], B[q]["im"]]})
                    q += 1
    return failures


STATUS_ORDER = ["INCONSISTENT", "PARTIAL", "BUDGET", "UNRESOLVED", "COVERED"]


def worst(statuses):
    return min(statuses, key=STATUS_ORDER.index) if statuses else "PARTIAL"


def run_version(plan, kernel, version, out_dir, log):
    eng = Engine(plan, kernel, version)
    nslab = len(plan.edges) - 1
    slabs, all_tubes = [], {i: [] for i in range(1, 6)}
    interrupted = False
    c0, w0 = time.process_time(), time.perf_counter()
    with open(os.path.join(out_dir, f"TUBES_{version}.jsonl"), "w", encoding="utf-8") as tf:
        for j in range(nslab):
            try:
                st, tubes = eng.run_slab(Slab(plan, j), out_dir, tf)
            except KeyboardInterrupt:
                interrupted = True
                log(f"{version}: interrupted in slab {j}")
                break
            slabs.append(st)
            for i in range(1, 6):
                all_tubes[i].extend(tubes[i])
            log(f"{version} slab {j:2d} mu=[{float(Fr(st['mu'][0])):.6g},{float(Fr(st['mu'][1])):.6g}] "
                f"{st['status']:<12} tests={st['tests']} excl={st['excluded_boxes']} "
                f"open={st['open_boxes']} wall={st['wall_tubes_s'] + st['wall_cells_s']:.1f}s")
    failures = tube_criteria(all_tubes)
    for f in failures:
        for j in set(f["slabs"]):
            if j < len(slabs) and slabs[j]["status"] == "COVERED":
                slabs[j]["status"] = "UNRESOLVED"
    statuses = [s["status"] for s in slabs]
    if interrupted or len(slabs) < nslab:
        statuses.append("PARTIAL")
    total = {"tests": sum(s["tests"] for s in slabs),
             "tube_attempts": sum(sum(s["tube_attempts"].values()) for s in slabs),
             "tube_segments": sum(sum(s["tube_segments"].values()) for s in slabs),
             "leaves": sum(sum(s["leaves"].values()) for s in slabs),
             "excluded_boxes": sum(s["excluded_boxes"] for s in slabs),
             "open_boxes": sum(s["open_boxes"] for s in slabs),
             "tube_open": sum(s["tube_open"] for s in slabs),
             "depth_max": {d: max([s["depth_max"][d] for s in slabs] or [0]) for d in ("x", "y", "mu")},
             "cpu_s": time.process_time() - c0, "wall_s": time.perf_counter() - w0}
    return {"version": version, "status": worst(statuses), "slabs_done": len(slabs), "slabs_planned": nslab,
            "tube_criteria_failures": failures, "totals": total, "slabs": slabs}, all_tubes


def cross_version(tubes_a, tubes_b):
    """Position boxes of the two versions for the same point and a common mu must intersect."""
    bad = []
    for i in range(1, 6):
        A, B = tubes_a.get(i, []), tubes_b.get(i, [])
        p = 0
        for s in A:
            slo, shi = global_position(s)
            while p < len(B) and global_position(B[p])[1] < slo:
                p += 1
            q = p
            while q < len(B) and global_position(B[q])[0] <= shi:
                if boxes_disjoint(s["Kb"], B[q]["Kb"]):
                    bad.append({"i": i, "slabs": [s["j"], B[q]["j"]],
                                "at": [s["km"], s["im"], B[q]["km"], B[q]["im"]]})
                q += 1
    return bad


def classical(plan, kernel, lit_path):
    """Cross-checks against classical values (PLAN.md; not part of the claim)."""
    with open(lit_path, encoding="utf-8") as f:
        lit = json.load(f)
    out = {"literature_sha256": sha256_file(lit_path), "entries": []}
    for entry in lit.get("entries", []):
        mu = Fr(Decimal(entry["mu"]))
        rec = {"name": entry["name"], "mu": entry["mu"], "mu_rational": frs(mu), "points": {}}
        ml, mh = fdown(mu), fup(mu)
        for version in ("naive", "ge"):
            eng = Engine(plan, kernel, version)
            minima = saddles = 0
            for i in range(1, 6):
                key = f"L{i}"
                src = 4 if (version == "ge" and i == 5) else i
                r = eng.attempt(src, mu, mu, plan.cgrid, plan.ckmax)
                p = rec["points"].setdefault(key, {})
                if not r["ok"]:
                    p[version] = {"enclosed": False}
                    continue
                if src != i:
                    r = mirror_segment(r)
                kb = r["Kb"]
                box = (fdown(kb[0]), fup(kb[1]), fdown(kb[2]), fup(kb[3]))
                item = {"enclosed": True, "x": [repr(box[0]), repr(box[1])], "y": [repr(box[2]), repr(box[3])],
                        "k": r["k"]}
                ref = (entry.get("values") or {}).get(key)
                if ref is not None:
                    rx, ry = Fr(Decimal(ref[0])), Fr(Decimal(ref[1]))
                    item["literature"] = ref
                    item["literature_inside"] = bool(kb[0] <= rx <= kb[1] and kb[2] <= ry <= kb[3])
                    # the source prints finitely many digits: widen by half a unit of the last one
                    tx, ty = [Fr(0) if Decimal(t) == 0 else Fr(1, 2) * Fr(10) ** Decimal(t).as_tuple().exponent
                              for t in ref]
                    item["literature_within_rounding"] = bool(kb[0] - tx <= rx <= kb[1] + tx
                                                              and kb[2] - ty <= ry <= kb[3] + ty)
                    item["literature_minus_centre"] = [repr(float(rx - (kb[0] + kb[1]) / 2)),
                                                       repr(float(ry - (kb[2] + kb[3]) / 2))]
                h = kernel.naive_J(box[0], box[1], box[2], box[3], ml, mh)
                if h is not None:
                    oxx, oxy, oyy = [(Fr(h[2 * m]), Fr(h[2 * m + 1])) for m in range(3)]
                    prods = [a * b for a in oxx for b in oyy]
                    det_lo = min(prods) - max(oxy[0] ** 2, oxy[1] ** 2)
                    det_hi = max(prods) - (Fr(0) if oxy[0] <= 0 <= oxy[1] else min(oxy[0] ** 2, oxy[1] ** 2))
                    if oxx[0] > 0 and det_lo > 0:
                        item["index"] = 0
                        minima += 1
                    elif det_hi < 0:
                        item["index"] = 1
                        saddles += 1
                    else:
                        item["index"] = None
                p[version] = item
            rec.setdefault("index_sum", {})[version] = {"minima": minima, "saddles": saddles,
                                                        "minima_minus_saddles": minima - saddles}
        out["entries"].append(rec)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=os.path.join(HERE, "PLAN_INPUTS.json"))
    ap.add_argument("--library", default=os.path.join(HERE, "build", "liblagrange_kernel.so"))
    ap.add_argument("--versions", default="naive,ge")
    ap.add_argument("--bundle-commit", default="")
    ap.add_argument("--judge-execution", default="")
    ap.add_argument("out")
    args = ap.parse_args()
    if os.path.exists(args.out) and os.listdir(args.out):
        sys.exit("output directory must be new or empty")
    os.makedirs(args.out, exist_ok=True)
    plan = Plan(args.inputs)
    kernel = Kernel(args.library)
    if kernel.env != 15:
        sys.exit(f"floating-point environment check failed (lk_env = {kernel.env}, need 15)")
    logf = open(os.path.join(args.out, "run.log"), "w", encoding="utf-8")

    def log(msg):
        print(msg, flush=True)
        logf.write(msg + "\n")
        logf.flush()

    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    build_json = os.path.join(os.path.dirname(os.path.abspath(args.library)), "BUILD.json")
    run = {"started": started, "inputs": os.path.basename(args.inputs), "inputs_sha256": sha256_file(args.inputs),
           "label": plan.raw.get("label"), "kernel_sha256": sha256_file(args.library),
           "runner_sha256": sha256_file(os.path.abspath(__file__)), "lk_env": kernel.env,
           "bundle_commit": args.bundle_commit, "judge_execution": args.judge_execution,
           "python": platform.python_version(), "platform": platform.platform(), "machine": platform.machine(),
           "logical_cpus": os.cpu_count()}
    if os.path.isfile(build_json):
        with open(build_json, encoding="utf-8") as f:
            build = json.load(f)
        with open(os.path.join(args.out, "BUILD.json"), "w", encoding="utf-8") as f:
            json.dump(build, f, indent=2)
            f.write("\n")
        run["build_library_sha256_matches"] = build.get("library_sha256") == run["kernel_sha256"]
    with open(os.path.join(args.out, "PLAN_INPUTS.json"), "wb") as f:
        f.write(open(args.inputs, "rb").read())
    results, tubes = {}, {}
    stopped = False
    for version in [v for v in args.versions.split(",") if v]:
        if stopped:   # an interrupt ends the whole run; later versions are recorded as not started
            results[version] = {"version": version, "status": "PARTIAL", "slabs_done": 0,
                                "slabs_planned": len(plan.edges) - 1, "tube_criteria_failures": [],
                                "totals": {"tests": 0, "tube_attempts": 0, "tube_segments": 0, "leaves": 0,
                                           "excluded_boxes": 0, "open_boxes": 0, "tube_open": 0,
                                           "depth_max": {"x": 0, "y": 0, "mu": 0}, "cpu_s": 0.0, "wall_s": 0.0},
                                "slabs": []}
            open(os.path.join(args.out, f"TUBES_{version}.jsonl"), "w").close()
            tubes[version] = {i: [] for i in range(1, 6)}
            continue
        results[version], tubes[version] = run_version(plan, kernel, version, args.out, log)
        stopped = results[version]["slabs_done"] < results[version]["slabs_planned"]
    result = {"schema": 1, "state": "DIAGNOSTIC_ONLY", "label": plan.raw.get("label"),
              "claim_mu_range": plan.raw.get("claim_mu_range"), "inputs_sha256": run["inputs_sha256"],
              "budget_tests_per_slab": plan.budget, "versions": results}
    if "naive" in tubes and "ge" in tubes:
        bad = cross_version(tubes["naive"], tubes["ge"])
        result["cross_version_position_boxes_disjoint"] = bad
        if bad:
            for v in results.values():
                v["status"] = "INCONSISTENT"
    result["comparison"] = [
        {"slab": j, "mu": [frs(plan.edges[j]), frs(plan.edges[j + 1])],
         **{v: ({k: r["slabs"][j][k] for k in ("status", "tests", "excluded_boxes", "open_boxes", "tube_open")}
                | {"tube_segments": sum(r["slabs"][j]["tube_segments"].values()),
                   "leaves": sum(r["slabs"][j]["leaves"].values()),
                   "depth_max": r["slabs"][j]["depth_max"],
                   "cpu_s": r["slabs"][j]["cpu_tubes_s"] + r["slabs"][j]["cpu_cells_s"],
                   "wall_s": r["slabs"][j]["wall_tubes_s"] + r["slabs"][j]["wall_cells_s"]})
            for v, r in results.items() if j < len(r["slabs"])}}
        for j in range(len(plan.edges) - 1)]
    lit = os.path.join(os.path.dirname(os.path.abspath(args.inputs)), plan.literature)
    if os.path.isfile(lit):
        with open(os.path.join(args.out, "CLASSICAL.json"), "w", encoding="utf-8") as f:
            json.dump(classical(plan, kernel, lit), f, indent=2)
            f.write("\n")
    with open(os.path.join(args.out, "RESULT.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    run["ended"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    with open(os.path.join(args.out, "RUN.json"), "w", encoding="utf-8") as f:
        json.dump(run, f, indent=2)
        f.write("\n")
    for v, r in results.items():
        log(f"{v}: {r['status']}  tests={r['totals']['tests']} excluded={r['totals']['excluded_boxes']} "
            f"open={r['totals']['open_boxes']} cpu={r['totals']['cpu_s']:.1f}s wall={r['totals']['wall_s']:.1f}s")
    logf.close()
    names = sorted(n for n in os.listdir(args.out) if n != "RESULT_SHA256SUMS.txt")
    with open(os.path.join(args.out, "RESULT_SHA256SUMS.txt"), "w", encoding="utf-8") as f:
        for n in names:
            f.write(f"{sha256_file(os.path.join(args.out, n))}  {n}\n")


if __name__ == "__main__":
    main()
