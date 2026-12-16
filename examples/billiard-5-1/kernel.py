"""Uniform double-normal counts, using only the public GeoEnclosure API.

No model is evaluated at import time.  The certificate is a deterministic
transcript of interval bounds; it contains no floating-point evidence.
"""
from fractions import Fraction as Q
import math

from geoenclosure import enclose as en
from geoenclosure.read import sign, Sign
from declarations import MODELS, horizontal


GRID_BITS = 80
CONVEX_DEPTH = 12
CONVEX_CALLS = 8191
SUPPORT_STEPS = 20
SUPPORT_BISECTIONS = 12
SUPPORT_PROPOSAL_STEPS = 8
SUPPORT_PROPOSAL_RADII = 8
ANGLE_MIN_DEPTH = 4
ANGLE_MAX_DEPTH = 9
ANGLE_CALLS = 2047
PARAM_DEPTH = 3
PARAM_CALLS = 15


class ConvexityError(RuntimeError):
    pass


class InvariantError(RuntimeError):
    pass


def frac(x):
    return Q(str(x))


def bounds(x):
    return tuple(frac(v) for v in x.bounds())


def point(x):
    return en.point(str(x))


def interval(lo, hi):
    return en.interval(str(lo), str(hi))


def pack(x):
    return [str(v) for v in bounds(x)]


def unpack(x):
    return interval(Q(x[0]), Q(x[1]))


def positive(x):
    return sign(x) == Sign.POS


def negative(x):
    return sign(x) == Sign.NEG


def sgn(x):
    return 1 if positive(x) else (-1 if negative(x) else 0)


def rounded(x):
    """Explicit outward coarsening limits rational numerator growth."""
    lo, hi = bounds(x)
    scale = 1 << GRID_BITS
    a = lo.numerator * scale // lo.denominator
    b = -((-hi.numerator * scale) // hi.denominator)
    return interval(Q(a, scale), Q(b, scale))


def intersection(x, y):
    z = en.clip(x, y)
    if z is None:
        raise InvariantError("A proved enclosure intersection became empty")
    return z


def cell_bounds(i, j):
    return ((Q(i, 640), Q(i + 1, 640)),
            (Q(-1, 40) + Q(j, 1280), Q(-1, 40) + Q(j + 1, 1280)))


def text_box(bb):
    return [[str(l), str(h)] for l, h in bb]


def load_box(bb):
    return tuple((Q(l), Q(h)) for l, h in bb)


def polynomial_curvature(a, b, c, x):
    """x=cos(phi), r=P(x), exact algebra before public interval evaluation."""
    one = point(1)
    xx = en.sq(x)
    xxx = xx * x
    xxxx = en.sq(xx)
    p = one + a * (point(2) * xx - one)
    p = p + b * (point(8) * xxxx - point(8) * xx + one)
    p = p + point(c) * (point(4) * xxx - point(3) * x)
    dp = point(4) * a * x + b * (point(32) * xxx - point(16) * x)
    dp = dp + point(c) * (point(12) * xx - point(3))
    ddp = point(4) * a + b * (point(96) * xx - point(16))
    ddp = ddp + point(24 * c) * x
    sin2 = one - xx
    rpp = sin2 * ddp - x * dp
    n = en.sq(p) + point(2) * sin2 * en.sq(dp) - p * rpp
    return {"r": rounded(p), "N": rounded(n)}


def prove_convexity(bb, c):
    a, b = (interval(*v) for v in bb)
    leaves = []
    calls = 0

    def visit(lo, hi, depth, path):
        nonlocal calls
        calls += 1
        if calls > CONVEX_CALLS:
            raise ConvexityError("convexity call budget exhausted")
        obs = polynomial_curvature(a, b, c, interval(lo, hi))
        if positive(obs["r"]) and positive(obs["N"]):
            leaves.append({"path": path, "x": [str(lo), str(hi)],
                           "r": pack(obs["r"]), "N": pack(obs["N"])})
            return
        if depth == CONVEX_DEPTH:
            raise ConvexityError("strict convexity not proved at registered depth")
        mid = (lo + hi) / 2
        visit(lo, mid, depth + 1, path + "0")
        visit(mid, hi, depth + 1, path + "1")

    visit(Q(-1), Q(1), 0, "")
    eta = min(Q(row["N"][0]) for row in leaves)
    return {"calls": calls, "eta": str(eta), "leaves": leaves}


class Width:
    def __init__(self, bb, c, eta, replay_seeds=None):
        self.bb = bb
        self.a, self.b = (interval(*v) for v in bb)
        self.c = c
        self.eta = Q(eta)
        if self.eta <= 0:
            raise ConvexityError("nonpositive certified curvature lower bound")
        self.pi = rounded(point(4) * en.atan(point(1)))
        self.supports = {}
        self.support_seeds = {}
        self.replay_seeds = replay_seeds
        self.at_points = {}
        self.r_lower = Q(171, 200)
        self.r_upper = Q(229, 200)
        self.s_upper = Q(2305, 1600)
        n_upper = self.r_upper ** 2 + 2 * Q(9, 25) ** 2 + self.r_upper * Q(49, 50)
        self.d_bounds = (self.eta / self.s_upper, n_upper / self.r_lower ** 2)

    def geometry(self, phi, c):
        a, b = self.a, self.b
        c2, c3, c4 = (en.cos(point(k) * phi) for k in (2, 3, 4))
        s2, s3, s4 = (en.sin(point(k) * phi) for k in (2, 3, 4))
        r = point(1) + a * c2 + b * c4 + point(c) * c3
        r = rounded(intersection(r, interval(self.r_lower, self.r_upper)))
        rp = rounded(-point(2) * a * s2 - point(4) * b * s4 - point(3 * c) * s3)
        rpp = rounded(-point(4) * a * c2 - point(16) * b * c4 - point(9 * c) * c3)
        s = rounded(en.sq(r) + en.sq(rp))
        n_raw = rounded(en.sq(r) + point(2) * en.sq(rp) - r * rpp)
        # eta was proved over the original whole cell and all polar angles.
        nl, nh = bounds(n_raw)
        n = interval(max(nl, self.eta), nh)
        return r, rp, rpp, s, n

    def normal_angle(self, phi, c):
        r, rp, _, _, _ = self.geometry(phi, c)
        return rounded(phi - en.atan(rounded(rp / r)))

    def proposed_support(self, t, c, target, initial):
        """Floating point proposes only; strict interval end signs certify.

        A failed or nonfinite proposal is discarded.  No floating-point
        value, residual or convergence flag can certify an enclosure.
        """
        a = float(sum(self.bb[0]) / 2)
        b = float(sum(self.bb[1]) / 2)
        cc = float(c)
        theta = float(t) * math.pi
        phi = theta
        for _ in range(SUPPORT_PROPOSAL_STEPS):
            r = 1 + a * math.cos(2 * phi) + b * math.cos(4 * phi) + cc * math.cos(3 * phi)
            rp = -2 * a * math.sin(2 * phi) - 4 * b * math.sin(4 * phi) - 3 * cc * math.sin(3 * phi)
            rpp = -4 * a * math.cos(2 * phi) - 16 * b * math.cos(4 * phi) - 9 * cc * math.cos(3 * phi)
            derivative = (r * r + 2 * rp * rp - r * rpp) / (r * r + rp * rp)
            if derivative <= 0 or not math.isfinite(derivative):
                return initial, None
            phi -= (phi - math.atan(rp / r) - theta) / derivative
            if not math.isfinite(phi) or abs(phi - theta) > 0.5:
                return initial, None
        center = Q.from_float(phi)
        tl, th = bounds(target)
        for exponent in range(SUPPORT_PROPOSAL_RADII):
            radius = Q(1 << exponent, 256)
            lo, hi = center - radius, center + radius
            left = self.normal_angle(point(lo), c)
            right = self.normal_angle(point(hi), c)
            if bounds(left)[1] < tl and bounds(right)[0] > th:
                return intersection(initial, interval(lo, hi)), [str(lo), str(hi)]
        return initial, None

    def inverse(self, t, c):
        key = (Q(t), Q(c))
        if key in self.supports:
            return self.supports[key]
        if t == 0:
            result = point(0)  # r'(0)=0 for the complete parameter family.
            self.supports[key] = result
            self.support_seeds[key] = None
            return result
        target = rounded(point(t) * self.pi)
        x = rounded(target + interval(Q(-1, 2), Q(1, 2)))
        if self.replay_seeds is None:
            x, seed = self.proposed_support(t, c, target, x)
        else:
            if key not in self.replay_seeds:
                raise InvariantError("missing prerecord support seed during replay")
            seed = self.replay_seeds[key]
            if seed is not None:
                lo, hi = (Q(v) for v in seed)
                tl, th = bounds(target)
                if not (bounds(self.normal_angle(point(lo), c))[1] < tl
                        and bounds(self.normal_angle(point(hi), c))[0] > th):
                    raise InvariantError("recorded support proposal lacks strict interval endpoint signs")
                x = intersection(x, interval(lo, hi))
        self.support_seeds[key] = seed
        proposed = seed is not None
        for _ in range(SUPPORT_STEPS):
            lo, hi = bounds(x)
            middle = (lo + hi) / 2
            _, _, _, s, n = self.geometry(x, c)
            derivative = intersection(rounded(n / s), interval(*self.d_bounds))
            image = rounded(point(middle) - (self.normal_angle(point(middle), c) - target) / derivative)
            new = rounded(intersection(x, image))
            # Coarsening may widen by one grid unit; retain the old enclosure.
            new = intersection(x, new)
            ll, hh = bounds(new)
            x = new
            if hh - ll <= Q(1, 1 << 60):
                break
            if hh - ll >= (hi - lo) * Q(49, 50):
                break
        # Monotone endpoint tests give additional certified bounds even when
        # parameter uncertainty prevents a sign at the center.
        if not proposed:
            lo, hi = bounds(x)
            tl, th = bounds(target)
            left, right = lo, hi
            for _ in range(SUPPORT_BISECTIONS):
                mid = (left + right) / 2
                if bounds(self.normal_angle(point(mid), c))[1] < tl:
                    left = mid
                else:
                    right = mid
            new_lo = left
            left, right = lo, hi
            for _ in range(SUPPORT_BISECTIONS):
                mid = (left + right) / 2
                if bounds(self.normal_angle(point(mid), c))[0] > th:
                    right = mid
                else:
                    left = mid
            x = rounded(intersection(x, interval(new_lo, right)))
        self.supports[key] = x
        return x

    def support_geometry(self, lo, hi, c):
        phi = en.hull(self.inverse(lo, c), self.inverse(hi, c))
        r, rp, rpp, s, n = self.geometry(phi, c)
        root_s = rounded(en.sqrtp(s))
        return {
            "phi": phi, "r": r, "rp": rp, "rpp": rpp, "S": s, "N": n,
            "R": rounded(s * root_s / n),
            "h": rounded(en.sq(r) / root_s),
            "hp": rounded(r * rp / root_s),
        }

    def raw(self, lo, hi):
        p = self.support_geometry(lo, hi, self.c)
        m = self.support_geometry(lo, hi, -self.c)
        w = rounded(p["h"] + m["h"])
        f = rounded(p["hp"] + m["hp"])
        h = rounded(p["R"] + m["R"] - w)
        product = rounded((p["R"] - w) * (m["R"] - w))
        return p, m, {"W": w, "F": f, "H": h, "B": product}

    def point_f(self, t):
        if t == 0 or t == Q(1, 2):
            return point(0)  # Exact reflection symmetry of the width.
        if t not in self.at_points:
            self.at_points[t] = self.raw(t, t)[2]["F"]
        return self.at_points[t]

    def band(self, lo, hi):
        p, m, obs = self.raw(lo, hi)
        center = (lo + hi) / 2
        f0 = self.point_f(center)
        delta = rounded(interval(lo - center, hi - center) * self.pi)
        tightened = rounded(f0 + obs["H"] * delta)
        obs["F"] = intersection(obs["F"], tightened)
        if lo == 0:
            obs["F"] = intersection(obs["F"], rounded(obs["H"] * interval(lo, hi) * self.pi))
        if hi == Q(1, 2):
            obs["F"] = intersection(obs["F"], rounded(obs["H"] * interval(lo - hi, Q(0)) * self.pi))
        return {
            "t": [str(lo), str(hi)],
            "plus": {k: pack(v) for k, v in p.items()},
            "minus": {k: pack(v) for k, v in m.items()},
            "observed": {k: pack(v) for k, v in obs.items()},
            "midpoint_F": pack(f0),
        }


def interval_sign(pair):
    return 1 if Q(pair[0]) > 0 else (-1 if Q(pair[1]) < 0 else 0)


def stability(h, b):
    hs, bs = interval_sign(h), interval_sign(b)
    if hs < 0:
        return "h"
    if hs > 0 and bs > 0:
        return "e"
    if hs > 0 and bs < 0:
        return "i"
    return None


def summarize_bands(leaves):
    """Derive root groups from a complete, ordered, closed angular cover."""
    roots = []
    discarded = []
    k = 0
    while k < len(leaves):
        if interval_sign(leaves[k]["observed"]["F"]):
            k += 1
            continue
        start = k
        while k + 1 < len(leaves) and not interval_sign(leaves[k + 1]["observed"]["F"]):
            k += 1
        end = k
        group = leaves[start:end + 1]
        signs = {interval_sign(row["observed"]["H"]) for row in group}
        if 0 in signs or len(signs) != 1:
            return None, roots, discarded, "SIGN"
        hs = next(iter(signs))
        left_edge = Q(group[0]["t"][0]) == 0
        right_edge = Q(group[-1]["t"][1]) == Q(1, 2)
        if left_edge and right_edge:
            return None, roots, discarded, "BOUNDARY"
        left = None if left_edge else interval_sign(leaves[start - 1]["observed"]["F"])
        right = None if right_edge else interval_sign(leaves[end + 1]["observed"]["F"])
        if not left_edge and not right_edge and left == right:
            discarded.append({"first": start, "last": end, "H_sign": hs,
                              "left_sign": left, "right_sign": right})
            k += 1
            continue
        if left_edge:
            if right != hs:
                raise InvariantError("endpoint zero conflicts with derivative sign")
            weight, endpoint = 1, "zero"
        elif right_edge:
            if left != -hs:
                raise InvariantError("endpoint zero conflicts with derivative sign")
            weight, endpoint = 1, "half"
        else:
            if left != -hs or right != hs:
                raise InvariantError("bracket conflicts with derivative sign")
            weight, endpoint = 2, None
        types = {stability(row["observed"]["H"], row["observed"]["B"]) for row in group}
        if None in types or len(types) != 1:
            return None, roots, discarded, "BOUNDARY"
        kind = next(iter(types))
        roots.append({"first": start, "last": end, "H_sign": hs,
                      "left_sign": left, "right_sign": right,
                      "weight": weight, "endpoint": endpoint, "kind": kind})
        k += 1
    if {r["endpoint"] for r in roots if r["endpoint"] is not None} != {"zero", "half"}:
        raise InvariantError("a mandatory endpoint root was lost")
    counts = [sum(r["weight"] for r in roots if r["kind"] == kind) for kind in ("e", "h", "i")]
    if counts[1] != counts[0] + counts[2] or counts[1] < 1:
        raise InvariantError("n_h=n_e+n_i and n_h>=1 failed")
    return counts, roots, discarded, "ANSWER"


def count_box(bb, c, eta):
    a, b = (interval(*v) for v in bb)
    hh = horizontal(a, b, c)
    obs = {k: pack(v) for k, v in hh.items()}
    if not positive(hh["N0"]) or not positive(hh["Npi"]) or not positive(hh["L"]):
        raise ConvexityError("horizontal positivity was not established")
    h_kind = stability(obs["H0"], obs["P0"])
    result = {"kind": "attempt", "box": text_box(bb), "horizontal": obs,
              "leaves": [], "supports": [], "roots": [], "discarded": [],
              "counts": None, "reason": "BOUNDARY", "angle_calls": 0}
    if h_kind is None:
        return result
    width = Width(bb, c, eta)
    leaves = []
    calls = 0

    def visit(lo, hi, depth, path):
        nonlocal calls
        calls += 1
        if calls > ANGLE_CALLS:
            raise InvariantError("registered complete-tree angle budget was exceeded")
        row = width.band(lo, hi)
        row["path"] = path
        ff = interval_sign(row["observed"]["F"])
        ready = stability(row["observed"]["H"], row["observed"]["B"]) is not None
        if ff or depth == ANGLE_MAX_DEPTH or (depth >= ANGLE_MIN_DEPTH and ready):
            leaves.append(row)
            return
        mid = (lo + hi) / 2
        visit(lo, mid, depth + 1, path + "0")
        visit(mid, hi, depth + 1, path + "1")

    visit(Q(0), Q(1, 2), 0, "")
    counts, roots, discarded, reason = summarize_bands(leaves)
    if counts is not None:
        horizontal_root = next(r for r in roots if r["endpoint"] == "zero")
        if horizontal_root["kind"] != h_kind:
            raise InvariantError("horizontal native and angular certificates disagree")
    result.update({"leaves": leaves, "roots": roots, "discarded": discarded,
                   "counts": counts, "reason": reason, "angle_calls": calls,
                   "supports": [{"t": str(t), "c": str(cc), "phi": pack(v),
                                 "seed": width.support_seeds[(t, cc)]}
                                for (t, cc), v in sorted(width.supports.items())]})
    return result


def split_box(bb, depth):
    axis = depth % 2  # normalized grid side lengths: alternate a, b, a.
    lo, hi = bb[axis]
    mid = (lo + hi) / 2
    left, right = list(bb), list(bb)
    left[axis], right[axis] = (lo, mid), (mid, hi)
    return axis, tuple(left), tuple(right)


def certify_cell(i, j, model, backend):
    if type(i) is not int or type(j) is not int or not (0 <= i < 64 and 0 <= j < 64):
        raise ValueError("invalid cell")
    c = MODELS[model]
    bb = cell_bounds(i, j)
    convex = prove_convexity(bb, c)
    parameter_calls = 0

    def visit(domain, depth):
        nonlocal parameter_calls
        parameter_calls += 1
        if parameter_calls > PARAM_CALLS:
            raise InvariantError("registered complete-tree parameter budget was exceeded")
        attempt = count_box(domain, c, convex["eta"])
        if attempt["counts"] is not None or depth == PARAM_DEPTH:
            return attempt
        axis, left, right = split_box(domain, depth)
        first = visit(left, depth + 1)
        if first["counts"] is None:
            second = {"kind": "unvisited", "box": text_box(right),
                      "counts": None, "reason": "INCOMPLETE"}
        else:
            second = visit(right, depth + 1)
        both = first["counts"] is not None and first["counts"] == second["counts"]
        return {"kind": "split", "box": text_box(domain), "axis": axis,
                "attempt": attempt, "children": [first, second],
                "counts": first["counts"] if both else None,
                "reason": "ANSWER" if both else (first["reason"] if first["counts"] is None else "BOUNDARY")}

    tree = visit(bb, 0)
    counts = tree["counts"]
    return {"i": i, "j": j, "model": model, "backend": backend,
            "box": text_box(bb), "convexity": convex,
            "parameter_calls": parameter_calls, "tree": tree,
            "status": "COUNTED" if counts is not None else "UNDECIDED",
            "counts": counts, "reason": tree["reason"]}
