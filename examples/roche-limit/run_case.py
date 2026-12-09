#!/usr/bin/env python3
"""Runner for the Roche-limit example (naive version and the two GeoEnclosure versions).

Follows PLAN.md and DERIVATION.md.  All decisions that enter the ledger are made
either by exact rational arithmetic (OUT, KBOX, the Krawczyk condition (5.2)) or by
reading the sign of an outward-rounded binary64 enclosure from the kernel.

Usage:
    python3 -B run_case.py --inputs PLAN_INPUTS.json [--bundle-commit SHA --judge-execution ID] OUTPUT_DIRECTORY

Three versions are run, one after the other, under the same conditions (PLAN_ADDENDUM.json):
naive, ge (GeoEnclosure, amended enclosure) and ge0 (GeoEnclosure as pre-registered).

The Roche problem itself ("artificial": false in the inputs) is refused unless
--judge-execution is given: it is run once, on the research PC, after the audit.
"""
import argparse
import ctypes
import gzip
import hashlib
import io
import json
import math
import os
import platform
import sys
import time
from collections import deque
from decimal import Decimal
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
INF = math.inf
HALF = Fr(1, 2)
KINDS = {"O": "OUT", "K": "KBOX", "E": "EXCL", "B": "OPEN_BUDGET", "D": "OPEN_DEPTH", "S": "OPEN_STOPPED"}
# what the sign was read from (PLAN.md)
CODES = {"naive": {1: "N1>0", 2: "N1<0", 3: "N2>0", 4: "N2<0"},
         "ge": {1: "Psi>0", 2: "Psi<0", 3: "Psi_b<0,S>0", 4: "Psi_b<0,S<0", 5: "S>0", 6: "S<0"}}
CODES["ge0"] = CODES["ge"]          # same measured quantities and readings; only the enclosure of J13, J23 differs
GE_LIKE = ("ge", "ge0")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ledger_writer(path):
    """Text writer of a gzip file whose bytes depend only on the content (no name, no time in the header)."""
    raw = open(path, "wb")
    gz = gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=6, mtime=0)
    text = io.TextIOWrapper(gz, encoding="utf-8", newline="\n")

    class Writer:
        def write(self, s):
            text.write(s)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            text.close()
            gz.close()
            raw.close()
            return False

    return Writer()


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


def exact_float(q):
    f = q.numerator / q.denominator
    if Fr(f) != q:
        raise ValueError(f"{q} is not a binary64 number")
    return f


class Kernel:
    def __init__(self, path, levels, panels):
        lib = ctypes.CDLL(path)
        self.box = (ctypes.c_double * 4)()
        self.pq = (ctypes.c_double * 2)()
        self.out = (ctypes.c_double * 32)()
        for name in ("rk_naive", "rk_ge", "rk_ge0"):
            fn = getattr(lib, name)
            fn.restype = ctypes.c_int
            fn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
        self.fn = {"naive": lib.rk_naive, "ge": lib.rk_ge, "ge0": lib.rk_ge0}
        lib.rk_env.restype = ctypes.c_int
        lib.rk_set_mesh.restype = ctypes.c_int
        self.env = lib.rk_env()
        if not lib.rk_set_mesh(levels, panels):
            raise ValueError("the kernel refused the quadrature mesh")
        self.lib = lib
        self.path = path

    def set_problem(self, p, q):
        self.pq[0] = p
        self.pq[1] = q

    def ev(self, version, bl, bh, cl, ch, order):
        """16 intervals (lo, hi) as a flat list of 32 floats, or None if the box cannot be evaluated."""
        b = self.box
        b[0] = bl; b[1] = bh; b[2] = cl; b[3] = ch
        if not self.fn[version](b, self.pq, order, self.out):
            return None
        return self.out[:32]


class Plan:
    def __init__(self, path):
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        self.raw = d
        self.path = path
        self.P, self.Q = Fr(d["problem"]["P"]), Fr(d["problem"]["Q"])
        assert self.P > 0 and self.Q > 0
        self.pf, self.qf = exact_float(self.P), exact_float(self.Q)
        self.artificial = bool(d["problem"]["artificial"])
        if not self.artificial:
            assert (self.P, self.Q) == (3, 1), "the Roche problem is (P, Q) = (3, 1)"
        self.b0, self.b1 = [Fr(s) for s in d["root_box"]["b"]]
        self.c0, self.c1 = [Fr(s) for s in d["root_box"]["c"]]
        assert 0 < self.b0 < self.b1 <= 1 and 0 < self.c0 < self.c1 <= 1
        self.mu_bound = Fr(d["needle"]["mu_bound"])
        self.versions = list(d["versions"])
        self.budget = int(d["budget_tests"])
        self.dmax = (int(d["max_depth"]["b"]), int(d["max_depth"]["c"]))
        assert d["split"]["tie"] == "b"
        q = d["quadrature"]
        assert q["lower_rule"] == "G3" and q["upper_rule"] == "L4"
        self.levels, self.panels = int(q["levels"]), int(q["panels_per_level"])
        k = d["kbox"]
        self.trigger = int(k["trigger_depth"])
        self.newton_max = int(k["newton_max_iterations"])
        self.newton_tol = Fr(1, 2 ** int(k["newton_step_bits"]))
        self.grid = 2 ** int(k["centre_grid_bits"])
        self.kmin, self.kmax = int(k["k_min"]), int(k["k_max"])
        self.incl = Fr(k["inclusion_fraction"])
        assert self.incl == HALF
        self.literature = d.get("classical", {}).get("literature_file", "")

    def bounds(self, cell):
        kb, ib, kc, ic = cell
        wb, wc = (self.b1 - self.b0) / (1 << kb), (self.c1 - self.c0) / (1 << kc)
        return self.b0 + ib * wb, self.b0 + (ib + 1) * wb, self.c0 + ic * wc, self.c0 + (ic + 1) * wc


def iv(o, i):
    return Fr(o[2 * i]), Fr(o[2 * i + 1])


def imul(y, a):
    lo, hi = y * a[0], y * a[1]
    return (lo, hi) if lo <= hi else (hi, lo)


def mag(a):
    return max(abs(a[0]), abs(a[1]))


def kcondition(Y, Phi, J, w):
    """The quantities of Lemma K, exactly: e_r, theta_r and whether (5.2) holds for both rows."""
    e, th = [], []
    for r in range(2):
        t = [imul(Y[r][s], Phi[s]) for s in range(2)]
        e.append(mag((t[0][0] + t[1][0], t[0][1] + t[1][1])))
        total = Fr(0)
        for s in range(2):
            t = [imul(Y[r][u], J[u][s]) for u in range(2)]
            d = Fr(1 if r == s else 0)
            total += mag((d - (t[0][1] + t[1][1]), d - (t[0][0] + t[1][0])))
        th.append(total)
    ok = all(e[r] + w * th[r] <= w / 2 for r in range(2))
    return e, th, ok


def cube_root_bounds(lo, hi):
    """binary64 numbers a <= b with a^3 <= lo and hi <= b^3 (lo, hi positive rationals), as tight as possible."""
    a = float(lo) ** (1.0 / 3.0)
    while Fr(a) ** 3 > lo:
        a = math.nextafter(a, -INF)
    while Fr(math.nextafter(a, INF)) ** 3 <= lo:
        a = math.nextafter(a, INF)
    b = float(hi) ** (1.0 / 3.0)
    while Fr(b) ** 3 < hi:
        b = math.nextafter(b, INF)
    while Fr(math.nextafter(b, -INF)) ** 3 >= hi:
        b = math.nextafter(b, -INF)
    return a, b


class Engine:
    def __init__(self, plan, kernel, version, log):
        self.plan, self.kernel, self.version, self.log = plan, kernel, version, log
        self.tests_cells = 0
        self.tests_kbox = 0
        self.evals = [0, 0, 0]
        self.newton_evals = 0
        self.kbox = None
        self.attempts = []

    @property
    def tests(self):
        return self.tests_cells + self.tests_kbox

    def ev(self, bl, bh, cl, ch, order):
        self.evals[order] += 1
        return self.kernel.ev(self.version, fdown(bl), fup(bh), fdown(cl), fup(ch), order)

    def cell_test(self, bl, bh, cl, ch):
        """The sign reading of one box.  Returns the witness code, or 0."""
        o = self.ev(bl, bh, cl, ch, 0)
        if o is None:
            return 0
        if o[10] > 0.0:
            return 1
        if o[11] < 0.0:
            return 2
        o = self.ev(bl, bh, cl, ch, 1)
        if o is None:
            return 0
        if self.version == "naive":
            if o[12] > 0.0:
                return 3
            if o[13] < 0.0:
                return 4
            return 0
        mono = o[15] < 0.0          # Psi_b < 0 on the whole box
        if o[12] > 0.0:
            return 3 if mono else 5
        if o[13] < 0.0:
            return 4 if mono else 6
        return 0

    def point(self, b, c):
        """Float midpoints of F and F' at a point (for the Newton iteration only)."""
        self.newton_evals += 1
        o = self.kernel.ev(self.version, b, b, c, c, 2)
        if o is None:
            return None
        m = [0.5 * (o[2 * i] + o[2 * i + 1]) for i in range(16)]
        return (m[5], m[6]), ((m[7], m[8]), (m[9], m[10]))

    def try_kbox(self, cell):
        """DERIVATION 9.3.  One attempt; registers self.kbox on success."""
        p = self.plan
        bl, bh, cl, ch = p.bounds(cell)
        rec = {"cell": list(cell), "ok": False}
        self.attempts.append(rec)
        b, c = float((bl + bh) / 2), float((cl + ch) / 2)
        lo_b, hi_b, lo_c, hi_c = float(p.b0), float(p.b1), float(p.c0), float(p.c1)
        tol = float(p.newton_tol)
        converged = False
        for it in range(p.newton_max):
            r = self.point(b, c)
            if r is None:
                rec["newton"] = "cannot evaluate"
                return
            (f1, f2), ((a11, a12), (a21, a22)) = r
            det = a11 * a22 - a12 * a21
            if not (math.isfinite(det) and det != 0.0):
                rec["newton"] = "singular"
                return
            db, dc = (a22 * f1 - a12 * f2) / det, (a11 * f2 - a21 * f1) / det
            b, c = b - db, c - dc
            if not (lo_b < b < hi_b and lo_c < c < hi_c):
                rec["newton"] = "left the root box"
                return
            if max(abs(db), abs(dc)) <= tol:
                converged = True
                rec["newton_iterations"] = it + 1
                break
        if not converged:
            rec["newton"] = "no convergence"
            return
        cb, cc = Fr(round(b * p.grid), p.grid), Fr(round(c * p.grid), p.grid)
        rec["centre"] = [frs(cb), frs(cc)]
        if not (cb > cc and p.b0 < cb < p.b1 and p.c0 < cc < p.c1):
            rec["newton"] = "centre not inside b > c"
            return
        o = self.ev(cb, cb, cc, cc, 2)
        if o is None:
            rec["newton"] = "cannot evaluate the centre"
            return
        Phi = [iv(o, 5), iv(o, 6)]
        m = [0.5 * (o[2 * i] + o[2 * i + 1]) for i in (7, 8, 9, 10)]
        det = m[0] * m[3] - m[1] * m[2]
        if not (math.isfinite(det) and det != 0.0):
            rec["newton"] = "singular centre"
            return
        Yf = [[m[3] / det, -m[1] / det], [-m[2] / det, m[0] / det]]
        if not all(math.isfinite(x) for row in Yf for x in row):
            rec["newton"] = "singular centre"
            return
        Y = [[Fr(x) for x in row] for row in Yf]
        rec["Y"] = [[x.hex() for x in row] for row in Yf]
        rec["Phi"] = [[frs(a) for a in t] for t in Phi]
        rec["tries"] = []
        star = best = None
        for k in range(p.kmin, p.kmax + 1):
            w = Fr(1, 1 << k)
            if not (p.b0 <= cb - w and cb + w <= p.b1 and p.c0 <= cc - w and cc + w <= p.c1):
                continue
            if self.tests >= p.budget:
                rec["stopped"] = "budget"
                break
            self.tests_kbox += 1
            o = self.ev(cb - w, cb + w, cc - w, cc + w, 2)
            if o is None:
                rec["tries"].append({"k": k, "ok": False, "reason": "cannot evaluate"})
                if star is not None:
                    break
                continue
            J = [[iv(o, 7), iv(o, 8)], [iv(o, 9), iv(o, 10)]]
            e, th, ok = kcondition(Y, Phi, J, w)
            rec["tries"].append({"k": k, "ok": ok, "e": [frs(x) for x in e], "theta": [frs(x) for x in th]})
            if ok:
                rho = [e[r] + w * th[r] for r in range(2)]
                if star is None:
                    star = k
                if best is None or max(rho) < max(best[1]):
                    best = (k, rho)
            elif star is not None:
                break
        if star is None:
            return
        rec["ok"] = True
        w = Fr(1, 1 << star)
        k_loc, rho = best
        self.kbox = {"centre": (cb, cc), "Y": Y, "k": star, "w": w,
                     "X": (cb - w, cb + w, cc - w, cc + w), "k_location": k_loc, "rho": rho,
                     "L": (cb - rho[0], cb + rho[0], cc - rho[1], cc + rho[1]), "found_at_tests": self.tests}
        self.log(f"  {self.version}: K box at centre ({float(cb):.12f}, {float(cc):.12f}), k = {star}, "
                 f"location k = {k_loc}, after {self.tests} tests")

    def readings(self):
        """Value, coefficient and the extra readings on the K box (not counted as tests)."""
        p, kb = self.plan, self.kbox
        L = kb["L"]
        out = {"position_inside_domain": bool(L[2] > p.c0 and L[3] < L[0] and L[1] < p.b1)}
        o = self.ev(L[0], L[1], L[2], L[3], 0)
        mu = None
        if o is not None:
            m1, m2 = iv(o, 13), iv(o, 14)
            out["mu_first"] = [repr(float(m1[0])), repr(float(m1[1]))]
            out["mu_second"] = [repr(float(m2[0])), repr(float(m2[1]))]
            lo, hi = max(m1[0], m2[0]), min(m1[1], m2[1])
            out["mu_expressions_intersect"] = bool(lo <= hi)
            if lo <= hi:
                mu = (lo, hi)
                out["mu"] = [repr(float(lo)), repr(float(hi))]
                out["mu_above_needle_bound"] = bool(lo > p.mu_bound)
                if lo > 0:
                    a, b = cube_root_bounds(Fr(4) / (3 * hi), Fr(4) / (3 * lo))
                    out["coefficient"] = [repr(a), repr(b)]
            if self.version == "naive":
                s = iv(o, 15)
                out["sum_A"] = [repr(float(s[0])), repr(float(s[1]))]
                out["sum_A_contains_2"] = bool(s[0] <= 2 <= s[1])
        if self.version in GE_LIKE:
            X = kb["X"]
            o = self.ev(X[0], X[1], X[2], X[3], 1)
            if o is not None:
                out["psi_b_on_X"] = [repr(o[14]), repr(o[15])]
                out["psi_b_negative_on_X"] = bool(o[15] < 0.0)
            else:
                out["psi_b_negative_on_X"] = False
        kb["mu"] = mu
        kb["readings"] = out
        return out

    def run(self, ledger_path):
        p = self.plan
        counts = {k: 0 for k in KINDS}
        codes = {}
        depth_max = [0, 0]
        unit = p.dmax[0] + p.dmax[1]
        area = 0
        stopped = False
        queue = deque([(0, 0, 0, 0)])
        t_cpu, t_wall = time.process_time(), time.time()
        with ledger_writer(ledger_path) as f:
            def leaf(cell, kind, code=0):
                nonlocal area
                counts[kind] += 1
                area += 1 << (unit - cell[0] - cell[2])
                depth_max[0] = max(depth_max[0], cell[0])
                depth_max[1] = max(depth_max[1], cell[2])
                if code:
                    codes[code] = codes.get(code, 0) + 1
                    f.write(f"[{cell[0]},{cell[1]},{cell[2]},{cell[3]},\"{kind}\",{code}]\n")
                else:
                    f.write(f"[{cell[0]},{cell[1]},{cell[2]},{cell[3]},\"{kind}\"]\n")

            cell = None
            try:
                while queue:
                    cell = queue.popleft()
                    bl, bh, cl, ch = p.bounds(cell)
                    if bh <= cl:
                        leaf(cell, "O"); cell = None
                        continue
                    X = self.kbox["X"] if self.kbox else None
                    if X and X[0] <= bl and bh <= X[1] and X[2] <= cl and ch <= X[3]:
                        leaf(cell, "K"); cell = None
                        continue
                    if self.tests >= p.budget:
                        leaf(cell, "B"); cell = None
                        continue
                    self.tests_cells += 1
                    code = self.cell_test(bl, bh, cl, ch)
                    if code:
                        leaf(cell, "E", code); cell = None
                        continue
                    kb, ib, kc, ic = cell
                    if self.kbox is None and kb + kc >= p.trigger and self.tests < p.budget:
                        self.try_kbox(cell)
                    split_b = (bh - bl >= ch - cl)
                    if split_b and kb >= p.dmax[0]:
                        split_b = False
                    if not split_b and kc >= p.dmax[1]:
                        if kb < p.dmax[0]:
                            split_b = True
                        else:
                            leaf(cell, "D"); cell = None
                            continue
                    if split_b:
                        queue.append((kb + 1, 2 * ib, kc, ic))
                        queue.append((kb + 1, 2 * ib + 1, kc, ic))
                    else:
                        queue.append((kb, ib, kc + 1, 2 * ic))
                        queue.append((kb, ib, kc + 1, 2 * ic + 1))
                    cell = None
                    if self.tests_cells % 20000 == 0:
                        self.log(f"  {self.version}: {self.tests} tests, queue {len(queue)}")
            except KeyboardInterrupt:
                stopped = True
                if cell is not None:
                    leaf(cell, "S")
                for cell in queue:
                    leaf(cell, "S")
        assert area == 1 << unit, "the leaves do not tile the root box"
        res = {"version": self.version, "tests": self.tests, "tests_boxes": self.tests_cells,
               "tests_kbox": self.tests_kbox, "kernel_evaluations": {"order0": self.evals[0], "order1": self.evals[1],
                                                                    "order2": self.evals[2],
                                                                    "newton_points": self.newton_evals},
               "leaves": {KINDS[k]: v for k, v in counts.items()},
               "excluded_by": {CODES[self.version][c]: n for c, n in sorted(codes.items())},
               "open_boxes": counts["B"] + counts["D"] + counts["S"], "depth_max": {"b": depth_max[0], "c": depth_max[1]},
               "kbox_attempts": len(self.attempts)}
        criteria = {"1_cover": True, "2_leaf_kinds": res["open_boxes"] == 0, "3_kbox": self.kbox is not None,
                    "4_position": False, "5_value": False}
        inconsistent = []
        if self.kbox is not None:
            rd = self.readings()
            criteria["4_position"] = rd["position_inside_domain"]
            criteria["5_value"] = bool(rd.get("mu_above_needle_bound", False))
            if rd.get("mu_expressions_intersect") is False:
                inconsistent.append("the two expressions of mu do not intersect on the position box")
            n = self.leaves_containing_L(ledger_path)
            if n:
                inconsistent.append(f"{n} EXCL/OUT leaves contain the position box")
            if self.version in GE_LIKE:
                criteria["6_graph"] = bool(rd["psi_b_negative_on_X"] and codes.get(5, 0) + codes.get(6, 0) == 0
                                           and res["open_boxes"] == 0)
        elif self.version in GE_LIKE:
            criteria["6_graph"] = False
        if inconsistent:
            status = "INCONSISTENT"
        elif stopped:
            status = "PARTIAL"
        elif counts["B"]:
            status = "BUDGET"
        elif counts["D"]:
            status = "UNRESOLVED"
        elif all(criteria[k] for k in ("1_cover", "2_leaf_kinds", "3_kbox", "4_position", "5_value")):
            status = "COVERED"
        else:
            status = "UNRESOLVED"
        res.update(criteria=criteria, inconsistencies=inconsistent, status=status,
                   cpu_s=time.process_time() - t_cpu, wall_s=time.time() - t_wall)
        return res

    def leaves_containing_L(self, ledger_path):
        p, L = self.plan, self.kbox["L"]
        n = 0
        with gzip.open(ledger_path, "rt", encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                if row[4] not in ("E", "O"):
                    continue
                bl, bh, cl, ch = p.bounds(row[:4])
                if bl <= L[0] and L[1] <= bh and cl <= L[2] and L[3] <= ch:
                    n += 1
        return n

    def kbox_record(self):
        rec = {"version": self.version, "attempts": self.attempts, "kbox": None}
        kb = self.kbox
        if kb is not None:
            rec["kbox"] = {"centre": [frs(x) for x in kb["centre"]], "k": kb["k"],
                           "X": [frs(x) for x in kb["X"]], "k_location": kb["k_location"],
                           "rho": [frs(x) for x in kb["rho"]], "L": [frs(x) for x in kb["L"]],
                           "L_float": [repr(fdown(kb["L"][0])), repr(fup(kb["L"][1])),
                                       repr(fdown(kb["L"][2])), repr(fup(kb["L"][3]))],
                           "found_at_tests": kb["found_at_tests"], "readings": kb.get("readings")}
        return rec


def classical(plan, engines, lit_path):
    """Cross-checks against the literature (PLAN.md; not part of the claim)."""
    with open(lit_path, encoding="utf-8") as f:
        lit = json.load(f)
    out = {"literature_sha256": sha256_file(lit_path), "comparisons": []}
    for entry in lit.get("values", []):
        if entry.get("value") in (None, ""):
            continue
        ref = Fr(Decimal(entry["value"]))
        tol = HALF * Fr(10) ** Decimal(entry["value"]).as_tuple().exponent
        rec = {"quantity": entry["quantity"], "source": entry.get("source"), "value": entry["value"]}
        for version, eng in engines.items():
            kb = eng.kbox
            if kb is None or kb.get("mu") is None:
                rec[version] = None
                continue
            q = entry["quantity"]
            if q == "mu_max":
                lo, hi = kb["mu"]
            elif q == "a2_over_a1":
                lo, hi = kb["L"][0], kb["L"][1]
            elif q == "a3_over_a1":
                lo, hi = kb["L"][2], kb["L"][3]
            elif q == "coefficient":
                c = kb["readings"].get("coefficient")
                if c is None:
                    rec[version] = None
                    continue
                lo, hi = Fr(float(c[0])), Fr(float(c[1]))
            else:
                rec[version] = None
                continue
            rec[version] = {"interval": [repr(float(lo)), repr(float(hi))], "inside": bool(lo <= ref <= hi),
                            "within_rounding_of_printed_digits": bool(lo - tol <= ref <= hi + tol),
                            "literature_minus_centre": repr(float(ref - (lo + hi) / 2))}
        out["comparisons"].append(rec)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=os.path.join(HERE, "PLAN_INPUTS.json"))
    ap.add_argument("--library", default=os.path.join(HERE, "build", "libroche_kernel.so"))
    ap.add_argument("--addendum", default=os.path.join(HERE, "PLAN_ADDENDUM.json"))
    ap.add_argument("--versions", default="")
    ap.add_argument("--bundle-commit", default="")
    ap.add_argument("--judge-execution", default="")
    ap.add_argument("out")
    args = ap.parse_args()
    plan = Plan(args.inputs)
    if not plan.artificial and not args.judge_execution:
        sys.exit("refused: the Roche problem itself is run once, on the research PC, with --judge-execution "
                 "(PLAN.md).  Artificial inputs run without it.")
    if os.path.exists(args.out) and os.listdir(args.out):
        sys.exit("output directory must be new or empty")
    os.makedirs(args.out, exist_ok=True)
    kernel = Kernel(args.library, plan.levels, plan.panels)
    if kernel.env != 15:
        sys.exit(f"floating-point environment check failed (rk_env = {kernel.env}, need 15)")
    kernel.set_problem(plan.pf, plan.qf)
    logf = open(os.path.join(args.out, "run.log"), "w", encoding="utf-8")

    def log(msg):
        print(msg, flush=True)
        logf.write(msg + "\n")
        logf.flush()

    build_json = os.path.join(os.path.dirname(os.path.abspath(args.library)), "BUILD.json")
    run = {"started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "inputs": os.path.basename(args.inputs),
           "inputs_sha256": sha256_file(args.inputs), "label": plan.raw.get("label"),
           "artificial": plan.artificial, "kernel_sha256": sha256_file(args.library),
           "runner_sha256": sha256_file(os.path.abspath(__file__)), "rk_env": kernel.env,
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
    # the versions and their order: PLAN_INPUTS.json, extended by PLAN_ADDENDUM.json (Judge ruling, section 8)
    with open(args.addendum, encoding="utf-8") as f:
        addendum = json.load(f)
    all_versions = list(addendum["versions"])
    assert all_versions[:len(plan.versions)] == plan.versions and set(all_versions) <= set(CODES)
    run["addendum_sha256"] = sha256_file(args.addendum)
    versions = [v for v in (args.versions.split(",") if args.versions else all_versions) if v]
    assert set(versions) <= set(all_versions)
    results, engines = {}, {}
    stopped = False
    for version in versions:
        eng = Engine(plan, kernel, version, log)
        ledger = os.path.join(args.out, f"LEDGER_{version}.jsonl.gz")
        if stopped:   # an interrupt ends the whole run; later versions are recorded as not started
            with ledger_writer(ledger) as f:
                f.write('[0,0,0,0,"S"]\n')
            results[version] = {"version": version, "status": "PARTIAL", "tests": 0, "tests_boxes": 0,
                                "tests_kbox": 0, "leaves": {KINDS[k]: (1 if k == "S" else 0) for k in KINDS},
                                "excluded_by": {}, "open_boxes": 1, "depth_max": {"b": 0, "c": 0},
                                "kbox_attempts": 0, "criteria": {}, "inconsistencies": [], "cpu_s": 0.0,
                                "wall_s": 0.0, "not_started": True}
        else:
            log(f"{version}: start")
            results[version] = eng.run(ledger)
            stopped = results[version]["status"] == "PARTIAL"
            engines[version] = eng
        with open(os.path.join(args.out, f"KBOX_{version}.json"), "w", encoding="utf-8") as f:
            json.dump(eng.kbox_record(), f, indent=1)
            f.write("\n")
    result = {"schema": 1, "state": "DIAGNOSTIC_ONLY", "label": plan.raw.get("label"),
              "artificial": plan.artificial, "problem": {"P": frs(plan.P), "Q": frs(plan.Q)},
              "inputs_sha256": run["inputs_sha256"], "addendum_sha256": run["addendum_sha256"],
              "budget_tests": plan.budget, "versions": results}
    with_k = [v for v in versions if v in engines and engines[v].kbox is not None]
    if len(with_k) >= 2:      # every pair of versions must agree on the position box and on mu
        pairs, pos_all, vals = {}, True, []
        for i, va in enumerate(with_k):
            for vb in with_k[i + 1:]:
                a, b = engines[va].kbox, engines[vb].kbox
                pos = all(max(a["L"][j], b["L"][j]) <= min(a["L"][j + 1], b["L"][j + 1]) for j in (0, 2))
                val = None
                if a.get("mu") and b.get("mu"):
                    val = bool(max(a["mu"][0], b["mu"][0]) <= min(a["mu"][1], b["mu"][1]))
                pairs[f"{va}|{vb}"] = {"position_boxes_intersect": bool(pos), "mu_intervals_intersect": val}
                pos_all = pos_all and pos
                vals.append(val)
        val_all = False if False in vals else (True if all(v is True for v in vals) else None)
        result["cross_version"] = {"position_boxes_intersect": bool(pos_all), "mu_intervals_intersect": val_all,
                                   "pairs": pairs}
        if not pos_all or val_all is False:
            for v in results.values():
                v["status"] = "INCONSISTENT"
                v["inconsistencies"] = v.get("inconsistencies", []) + ["two versions disagree"]
    result["comparison"] = {v: {k: r.get(k) for k in ("status", "tests", "tests_boxes", "tests_kbox", "open_boxes",
                                                      "depth_max", "cpu_s", "wall_s")}
                            | {"leaves": sum(r["leaves"].values()), "excluded_boxes": r["leaves"].get("EXCL", 0)}
                            | ({"mu": engines[v].kbox["readings"].get("mu"),
                                "coefficient": engines[v].kbox["readings"].get("coefficient"),
                                "position": engines[v].kbox_record()["kbox"]["L_float"]}
                               if v in engines and engines[v].kbox is not None else {})
                            for v, r in results.items()}
    lit = os.path.join(os.path.dirname(os.path.abspath(args.inputs)), plan.literature) if plan.literature else ""
    if lit and os.path.isfile(lit):
        with open(os.path.join(args.out, "CLASSICAL.json"), "w", encoding="utf-8") as f:
            json.dump(classical(plan, engines, lit), f, indent=2)
            f.write("\n")
    with open(os.path.join(args.out, "RESULT.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    run["ended"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    with open(os.path.join(args.out, "RUN.json"), "w", encoding="utf-8") as f:
        json.dump(run, f, indent=2)
        f.write("\n")
    for v, r in results.items():
        log(f"{v}: {r['status']}  tests={r['tests']} excluded={r['leaves'].get('EXCL', 0)} "
            f"open={r['open_boxes']} cpu={r['cpu_s']:.1f}s")
    logf.close()
    names = sorted(n for n in os.listdir(args.out) if n != "RESULT_SHA256SUMS.txt")
    with open(os.path.join(args.out, "RESULT_SHA256SUMS.txt"), "w", encoding="utf-8") as f:
        for n in names:
            f.write(f"{sha256_file(os.path.join(args.out, n))}  {n}\n")


if __name__ == "__main__":
    main()
