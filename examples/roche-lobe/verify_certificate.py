#!/usr/bin/env python3
"""Independent re-reading of a run directory (PLAN.md, "独立した読み直し").

  python3 -I -B verify_certificate.py [--jobs N] RUN_DIR      ->  RUN_DIR/INDEPENDENT_CHECK.json

Integers and rationals only.  It does not import the runner or load the kernel.  It rebuilds
  1. the tiling of [0, 1/2] by the leaves and the BAND leaves,
  2. every DEC leaf, with its own copy of the formulas of DERIVATION section 7 in fixed-point
     interval arithmetic (2^-160, rounded outward), its own bracketing, and its own bisection of
     the leaf (up to 6 levels),
  3. at the midpoint of every DEC leaf, the order C1 > C2 > C3 > C4 from the potential as written
     (DERIVATION (8.1), (8.2); exact rationals; no scaling, no distance form), and that the values
     recorded in the ledger are compatible with it,
  4. the counts and statuses of RESULT.json.
Verdict: AGREES / NOT_ALL_READ / INCONSISTENT.  This is a re-reading by the maker's own code, not an audit.
"""
import argparse
import gzip
import json
import os
import sys
import time
from fractions import Fraction as Fr

BITS = 160
ONE = 1 << BITS
LEVELS = 6
STEPS = 24


class Undef(Exception):
    pass


class FI:
    """Fixed-point interval [lo, hi] / 2^BITS, rounded outward."""
    __slots__ = ("lo", "hi")

    def __init__(self, lo, hi):
        self.lo, self.hi = lo, hi

    @staticmethod
    def of(x, y=None):
        y = x if y is None else y
        x, y = Fr(x), Fr(y)
        return FI((x.numerator * ONE) // x.denominator, -((-y.numerator * ONE) // y.denominator))

    def __add__(self, o):
        o = lift(o)
        return FI(self.lo + o.lo, self.hi + o.hi)

    __radd__ = __add__

    def __neg__(self):
        return FI(-self.hi, -self.lo)

    def __sub__(self, o):
        o = lift(o)
        return FI(self.lo - o.hi, self.hi - o.lo)

    def __rsub__(self, o):
        return lift(o) - self

    def __mul__(self, o):
        o = lift(o)
        p = (self.lo * o.lo, self.lo * o.hi, self.hi * o.lo, self.hi * o.hi)
        return FI(min(p) >> BITS, -((-max(p)) >> BITS))

    __rmul__ = __mul__

    def __truediv__(self, o):
        o = lift(o)
        if o.lo <= 0 <= o.hi:
            raise Undef
        num = (self.lo << BITS, self.hi << BITS)
        lo = min(n // d for n in num for d in (o.lo, o.hi))
        hi = max(-((-n) // d) for n in num for d in (o.lo, o.hi))
        return FI(lo, hi)

    def __rtruediv__(self, o):
        return lift(o) / self

    def sqr(self):
        a, b = self.lo * self.lo, self.hi * self.hi
        if self.lo >= 0:
            return FI(a >> BITS, -((-b) >> BITS))
        if self.hi <= 0:
            return FI(b >> BITS, -((-a) >> BITS))
        return FI(0, -((-max(a, b)) >> BITS))

    def cube(self):
        return self.sqr() * self


def lift(x):
    return x if isinstance(x, FI) else FI.of(x)


def icbrt_floor(n):
    if n < 2:
        return n
    r = 1 << ((n.bit_length() + 2) // 3)
    while True:
        s = (2 * r + n // (r * r)) // 3
        if s >= r:
            break
        r = s
    while r * r * r > n:
        r -= 1
    while (r + 1) ** 3 <= n:
        r += 1
    return r


def eps_interval(a, b):
    """Fixed-point interval containing the cube roots of [a, b] (rationals, 0 <= a <= b)."""
    lo = icbrt_floor((a.numerator << (3 * BITS)) // a.denominator)
    hi = icbrt_floor(-((-b.numerator << (3 * BITS)) // b.denominator)) + 1
    return FI(lo, hi)


# ---------------------------------------------------------------- formulas of DERIVATION section 7

def delta1(q, t, e):
    et = e * t
    w = 1 - et
    return (1 - e.cube()) * t.cube() * (3 - 3 * et + et.sqr() + q * w.sqr()) - w.cube() * (1 + et + (1 + q) * et.sqr())


def delta2(q, t, e):
    et = e * t
    w = 1 + et
    return (1 - e.cube()) * t.cube() * (3 + 3 * et + et.sqr() + q * w.sqr()) - (1 - et) * w.sqr() * (1 + et + (1 + q) * et.sqr())


def delta3(q, s, m):
    sg = 1 - m * s
    sp = 1 + sg
    return sg.cube() * (sp.sqr() + sp + 1 + q * sp.sqr()) - (1 - m) * s * sp.sqr() * (sg.sqr() + sg + 1 + q * sg.sqr())


def kq(q, r):
    return 1 + 1 / r + 1 / r.sqr() + q


def delta_b(q, sg, nu):
    return 2 * (1 - nu) * (sg - 1) * kq(q, sg) + 2 * nu * sg * kq(q, 1 + sg)


def lambda12(t, e):
    den = 1 - e.sqr() * t.sqr()
    if den.lo <= 0:
        raise Undef
    return 4 * (1 - e.cube()) * t.cube() / den


def psi3(q, s, m):
    ms = m * s
    w = 1 - ms
    return (1 - m) * m * s.sqr() * ((3 - ms) / w + q) + w.sqr() * ((4 - ms) / (2 - ms) + q)


def psi2(q, t, e):
    et = e * t
    return (1 - e.cube()) * t.sqr() * ((3 + et) / (1 + et) + q) + 2 / t + e.cube() * t.sqr() + e * (q * (1 - et).sqr() - 3)


def hfun(q, sg):
    return 1 + 2 * sg + q * (2 * sg - 1) - 2 / (sg * (1 + sg))


def certainly(fun, z, sign):
    try:
        v = fun(FI.of(z))
    except Undef:
        return False
    return v.hi < 0 if sign < 0 else v.lo > 0


def own_bracket(fun, lo, hi):
    """lo certainly negative, hi certainly positive (checked); two binary searches of STEPS steps."""
    if not (certainly(fun, lo, -1) and certainly(fun, hi, +1)):
        return None
    a, b = lo, hi
    for _ in range(STEPS):
        m = (a + b) / 2
        if certainly(fun, m, -1):
            a = m
        else:
            b = m
    c, d = a, hi
    for _ in range(STEPS):
        m = (c + d) / 2
        if certainly(fun, m, +1):
            d = m
        else:
            c = m
    return a, d


def read_box(q, a, b):
    """Reads [a, b] once.  Returns ('C', bounds) | ('U', why) | ('W', why)."""
    q = Fr(q)
    form_b = a >= Fr(3, 8)
    if not form_b and b > Fr(3, 8):
        return "U", "straddles 3/8"
    E, M = eps_interval(a, b), FI.of(a, b)
    quarter, one, two = Fr(1, 4), Fr(1), Fr(2)
    try:
        t1 = own_bracket(lambda z: delta1(q, z, E), quarter, one)
        s3 = own_bracket(lambda z: -delta3(q, z, M), quarter, one)
        if t1 is None or s3 is None:
            return "U", "start"
        L = lambda12(FI.of(*t1), E)
        P3 = psi3(q, FI.of(*s3), M)
        if L.hi < 0 or P3.hi < 0:
            return "W", "lambda12 or psi3 negative"
        if not (L.lo > 0 and P3.lo > 0):
            return "U", "lambda12 or psi3"
        if form_b:
            nu = FI.of(a, 1 - a)
            sg = own_bracket(lambda z: delta_b(q, z, nu), quarter, two)
            if sg is None:
                return "U", "start sigma"
            H = hfun(q, FI.of(*sg))
            if H.hi < 0:
                return "W", "h negative"
            if not H.lo > 0:
                return "U", "h"
            l23 = H.lo
        else:
            t2 = own_bracket(lambda z: delta2(q, z, E), quarter, two)
            if t2 is None:
                return "U", "start t2"
            trial = (s3[0] + s3[1]) / 2
            low = psi2(q, FI.of(*t2), E).lo - (E * psi3(q, FI.of(trial), M)).hi
            if not low > 0:
                return "U", "form A"
            l23 = low
    except Undef:
        return "U", "undefined"
    return "C", {"l12": L.lo, "l34": P3.lo, "u34": P3.hi, "l23": l23, "form": "B" if form_b else "A"}


def read_leaf(q, a, b, level=0):
    """Reads the leaf, bisecting it here if needed.  Returns (code, number of pieces)."""
    code, _ = read_box(q, a, b)
    if code != "U":
        return code, 1
    if level >= LEVELS or a == b:
        return "U", 1
    m = (a + b) / 2
    c1, n1 = read_leaf(q, a, m, level + 1)
    if c1 != "C":
        return c1, n1
    c2, n2 = read_leaf(q, m, b, level + 1)
    return c2, n1 + n2


# ---------------------------------------------------------------- the potential as written (8.1), (8.2)

def omega_x(q, x, mu):
    d1, d2 = x + mu, x - 1 + mu
    r1, r2 = abs(d1), abs(d2)          # sqrt((x + mu)^2) and sqrt((x - 1 + mu)^2) on the axis
    return ((1 + q) * x - (1 - mu) * d1 / r1 ** 3 - mu * d2 / r2 ** 3
            - q * ((1 - mu) * d1 / r1 + mu * d2 / r2))


def two_omega(q, x, mu):
    r1, r2 = abs(x + mu), abs(x - 1 + mu)
    return 2 * ((1 + q) * x * x / 2 + (1 - mu) / r1 + mu / r2 - q * ((1 - mu) * r1 + mu * r2)
                + q * (1 + mu * (1 - mu)) / 2)


def written_values(q, mu, halvings=90):
    """Exact brackets of the three collinear points at one rational mu > 0, and enclosures of C1..C3.
    Uses only the formulas as written and that F(x) = 2 Omega(x, 0) is convex between the singularities
    (F'' = 2(1+q) + 4(1-mu)/r1^3 + 4 mu/r2^3 > 0 for q > -1)."""
    q, mu = Fr(q), Fr(mu)

    def scan(make, sign):
        for j in range(1, 400):
            x = make(Fr(1, 1 << j))
            v = omega_x(q, x, mu)
            if (v < 0) if sign < 0 else (v > 0):
                return x
        raise RuntimeError("no starting point")

    starts = [(scan(lambda h: -mu + h, -1), scan(lambda h: 1 - mu - h, +1)),
              (scan(lambda h: 1 - mu + h, -1), Fr(2)),
              (Fr(-2), scan(lambda h: -mu - h, +1))]
    out = []
    for lo, hi in starts:
        if not (omega_x(q, lo, mu) < 0 < omega_x(q, hi, mu)):
            raise RuntimeError("starting signs")
        for _ in range(halvings):
            m = (lo + hi) / 2
            v = omega_x(q, m, mu)
            if v < 0:
                lo = m
            elif v > 0:
                hi = m
            else:
                lo = hi = m
                break
        # enclosure of the value at the stationary point x* in [lo, hi] of a convex function F = 2 Omega:
        #   F(x*) <= min(F(lo), F(hi));   F(x*) >= F(lo) + F'(lo) (hi - lo)   (tangent at lo, F'(lo) <= 0)
        flo, fhi = two_omega(q, lo, mu), two_omega(q, hi, mu)
        lower = flo + 2 * omega_x(q, lo, mu) * (hi - lo)
        out.append((lower, min(flo, fhi)))
    return out, 3 - mu + mu * mu


def written_check(q, mu):
    """At one rational mu in (0, 1/2]: the order from the potential as written.
    Returns (ok, D) with D the exact enclosures of C1-C2, C2-C3, C3-C4."""
    C, c4 = written_values(q, mu)
    D = [(C[0][0] - C[1][1], C[0][1] - C[1][0]), (C[1][0] - C[2][1], C[1][1] - C[2][0]),
         (C[2][0] - c4, C[2][1] - c4)]
    if Fr(mu) == Fr(1, 2):
        ok = D[0][0] > 0 and D[2][0] > 0 and D[1][0] <= 0 <= D[1][1]
    else:
        ok = all(d[0] > 0 for d in D)
    return ok, D


# ---------------------------------------------------------------- the run directory

def bounds(k, i):
    return Fr(i, 1 << (k + 1)), Fr(i + 1, 1 << (k + 1))


def recorded_compatible(base, row, a, b, mid, D):
    """The values recorded for a DEC leaf against the exact as-written values at the leaf midpoint."""
    if base == "naive":
        rec = [Fr(float.fromhex(v)) for v in row]
        return all(not (rec[2 * j + 1] < D[j][0] or rec[2 * j] > D[j][1]) for j in range(3))
    form = row[0]
    l12, l34, u34, l23 = (Fr(float.fromhex(v)) for v in row[1:])
    ok = D[0][1] >= mid * l12 and not (D[2][1] < mid * l34 or D[2][0] > mid * u34)
    if form == "A":
        e = eps_interval(mid, mid)
        low = Fr(e.lo, ONE) ** 2 * l23
    else:
        low = (1 - 2 * mid) * l23
    return ok and D[1][1] >= low


def check_leaf(task):
    q, base, k, i, row = task
    a, b = bounds(k, i)
    code, pieces = read_leaf(q, a, b)
    mid = (a + b) / 2
    wok, D = written_check(q, mid)
    rec = recorded_compatible(base, row, a, b, mid, D)
    return code, pieces, wok, rec


def check_version(run, case, name, base, q, bands, jobs):
    path = os.path.join(run, f"LEDGER_{case}_{name}.jsonl.gz")
    rows = [json.loads(x) for x in gzip.open(path, "rt")]
    res = {"leaves": len(rows), "problems": []}
    kinds = {"D": 0, "B": 0, "O": 0, "X": 0, "S": 0}
    spans = []
    tests = 0
    for r in rows:
        k, i, kind = r[0], r[1], r[2]
        if not (isinstance(k, int) and isinstance(i, int) and 0 <= k <= 48 and 0 <= i < (1 << k) and kind in kinds):
            res["problems"].append(f"bad leaf {r[:3]}")
            continue
        kinds[kind] += 1
        a, b = bounds(k, i)
        spans.append((a, b))
        if kind == "B" and not any(c <= a and b <= d for c, d in bands):
            res["problems"].append(f"BAND leaf not in a band: {k},{i}")
        if kind != "B":
            tests += r[3]
    spans.sort()
    pos = Fr(0)
    for a, b in spans:
        if a != pos:
            res["problems"].append(f"tiling breaks at {pos}")
            break
        pos = b
    if pos != Fr(1, 2) and not res["problems"]:
        res["problems"].append("tiling does not end at 1/2")
    res["kinds"] = kinds
    res["tests_on_leaves"] = tests
    tasks = [(q, base, r[0], r[1], r[4:]) for r in rows if r[2] == "D"]
    t0 = time.time()
    if jobs > 1 and len(tasks) > 64:
        import multiprocessing
        with multiprocessing.Pool(jobs) as pool:
            out = pool.map(check_leaf, tasks, chunksize=max(1, len(tasks) // (jobs * 16)))
    else:
        out = [check_leaf(t) for t in tasks]
    res["reread"] = {"count": len(out), "confirmed": sum(o[0] == "C" for o in out),
                     "opposite": sum(o[0] == "W" for o in out), "unread": sum(o[0] == "U" for o in out),
                     "leaves_bisected_here": sum(o[1] > 1 for o in out), "pieces_max": max([o[1] for o in out], default=0),
                     "as_written_not_confirmed": sum(not o[2] for o in out),
                     "recorded_values_not_compatible": sum(not o[3] for o in out),
                     "seconds": round(time.time() - t0, 2)}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("run")
    args = ap.parse_args()
    run = args.run
    result = json.load(open(os.path.join(run, "RESULT.json")))
    inputs = json.load(open(os.path.join(run, "INPUTS.json")))
    base_of = {v: v for v in inputs["versions"]}
    amend = os.path.join(run, "AMENDMENT_1_INPUTS.json")
    if os.path.isfile(amend):
        for name, spec in json.load(open(amend))["versions_added"].items():
            base_of[name] = spec["base"]
    case = result["case"]
    q = Fr(result["q"])
    declared = Fr(inputs["problem"]["q"]) if result["problem"] == "real" else Fr(inputs["artificial"]["problems"][result["problem"]]["q"])
    bands = [(Fr(a), Fr(b)) for a, b in inputs["cases"][case]["bands"]]
    out = {"schema": 1, "state": "DIAGNOSTIC_ONLY", "what": "re-reading by the maker's own code; not an audit",
           "problem": result["problem"], "q": str(q), "case": case, "versions": {}}
    bad = unread = False
    if q != declared:
        bad = True
        out["q_mismatch"] = True
    for name, r in result["versions"].items():
        v = check_version(run, case, name, base_of[name], q, bands, args.jobs)
        k = v["kinds"]
        mine = {"DEC": k["D"], "BAND": k["B"], "OPEN_BUDGET": k["O"], "OPEN_DEPTH": k["X"], "OPEN_STOPPED": k["S"]}
        if mine != r["leaves"]:
            v["problems"].append("leaf counts differ from RESULT.json")
        nopen = k["O"] + k["X"] + k["S"]
        expect = "PARTIAL" if k["S"] else "BUDGET" if k["O"] else "UNRESOLVED" if k["X"] else "COVERED"
        if r["status"] not in (expect, "MISMATCH", "INCONSISTENT") or (r["status"] == "COVERED" and nopen):
            v["problems"].append(f"status {r['status']} does not match the leaves ({expect})")
        rr = v["reread"]
        if v["problems"] or rr["opposite"] or rr["as_written_not_confirmed"] or rr["recorded_values_not_compatible"]:
            bad = True
        if rr["unread"]:
            unread = True
        v["status_in_result"] = r["status"]
        out["versions"][name] = v
        print(f"{name}: {rr}  problems {v['problems']}", flush=True)
    out["verdict"] = "INCONSISTENT" if bad else "NOT_ALL_READ" if unread else "AGREES"
    with open(os.path.join(run, "INDEPENDENT_CHECK.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(out["verdict"])
    sys.exit(0 if out["verdict"] == "AGREES" else 1)


if __name__ == "__main__":
    main()
