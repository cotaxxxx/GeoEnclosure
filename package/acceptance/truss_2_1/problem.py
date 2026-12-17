"""Experiment 2-1. Two elastic bars under a prescribed planar dead load."""

from fractions import Fraction
from itertools import product

from geoenclosure import box, cover, enclose as en, ledger

# Exact mesh addresses. P = (2a,2b) before reflection.
HALF_WIDTHS = {
    1: (Fraction(3, 10), Fraction(3, 400)),
    2: (Fraction(3, 2), Fraction(3, 2)),
}
SECTORS = 256
STRATA = (36, 44, 52, 60)


def _ranges():
    yield "full", 0, 0, 64
    for i, j in product(STRATA, repeat=2):
        yield f"sample-{i}-{j}", i, j, 1
    yield "central", 31, 31, 2
    yield "corner", 62, 62, 2


def _axis(w, start, size):
    return tuple(str(w * (k - 32) / 32) for k in (start, start + size))


def _probes():
    # The two seams of the positive branch, in increasing core coordinate.
    a, b = (["div", ["abs", ["axis", i]], ["q", "2"]] for i in (0, 1))
    length = ["sqrtp", ["q", "26/25"]]
    norm = ["add", ["sq", a], ["sq", b]]

    def seam(op):
        h = [op, ["q", "1"], b]
        T = ["sqrtp", ["div", ["add", ["sq", h], ["sq", a]], ["q", "2"]]]
        return ["sub", ["sub", ["q", "1"], norm], ["mul", length, T]]

    return [a, b, norm, length, ["neg", seam("add")], seam("sub")]


def cases():
    for region, widths in HALF_WIDTHS.items():
        scope = ("Both lengths in [4L/5,6L/5], endpoints included."
                 if region == 1 else "All finite positions with both lengths positive.")
        charts = 1 if region == 1 else 3
        for name, i, j, size in _ranges():
            bounds = [_axis(w, start, size) for w, start in zip(widths, (i, j))]
            yield f"r{region}-{name}", ledger.Header(
                problem=ledger.Problem(
                    f"Experiment 2-1 / range {region} / {name} / grid ({i},{j}) size {size}",
                    ["Px", "Py"],
                    "A=(-1,0), B=(1,0), r=|p-A|, s=|p-B|, L=sqrt(26/25). "
                    "Solve 2p-L*((p-A)/r+(p-B)/s)=P. " + scope +
                    " Probes: a=|Px|/2, b=|Py|/2, a^2+b^2, L, core F(-1), core F(1).",
                    _probes()),
                domain=box.Box(bounds, backend="arb"),
                claim="Count distinct equilibria in the stated position domain for every load "
                      "in each closed cell of the original 64 by 64 grid.",
                excluded="なし",
                conventions=ledger.Conventions(
                    "Both incident cells include shared loads. Count coincident positions once. "
                    "Join projective chart endpoints before counting. " + scope,
                    "At a support the force is undefined. Neither support is an equilibrium."),
                limits=f"Per terminal load cell, at most {charts * SECTORS} fixed angular sector tests "
                       f"({charts} charts of {SECTORS}), at most two endpoint sign tests per sector. "
                       "No recursive inner search or depth limit (なし).",
                budget=2 * size * size - 1, precision_bits=128)


def _value(u, a, b, length, branch):
    """Return the signed auxiliary T and the reduced residual F on a chart."""
    one = en.point(1)
    u2, a2, b2 = en.sq(u), en.sq(a), en.sq(b)
    if branch == "core":
        T = en.sqrtp((en.sq(one - b*u) + a2*u2) / (one + u2))
        f = b*(one - u2) + u*(one - a2 - b2 - length*T)
    else:
        T = en.sqrtp((en.sq(u - b) + a2) / (one + u2))
        if branch == "minus":
            T = -T
        f = u*(one - a2 - b2 - length*T) - b*(one - u2)
    return T, f


def _sector(u, a, b, length, region, branch):
    """Return zero for a gap, a derivative sign for an active sector, or a reason.

    The derivative bounds below hold at zeros only. See the derivation before
    using these expressions for anything other than the crossing count.
    """
    one = en.point(1)
    u2 = en.sq(u)
    scale = one + u2
    if branch == "minus" and (length / scale).hi < 1:
        return 0
    T, f = _value(u, a, b, length, branch)
    if f.lo > 0 or f.hi < 0:
        return 0

    if branch == "core":
        h = one - b*u
        low, high = h - a, h + a
        if region == 1:
            # At a root the shorter and longer lengths are low/T and high/T.
            low = low - en.point("4/5")*length*T
            high = en.point("6/5")*length*T - high
            if low.hi < 0 or high.hi < 0:
                return 0
            if low.lo <= 0 or high.lo <= 0:
                return "BOUNDARY"
        elif low.hi < 0:
            return 0
        elif low.lo <= 0:
            return "SINGULARITY"
    else:
        # m>1 is equivalent to strictly positive lengths on the reciprocal chart.
        m = T + length/scale
        if m.hi < 1:
            return 0
        if m.lo <= 1 or T.lo <= 0 <= T.hi:
            return "SINGULARITY"

    # At a zero, eliminate T' using F=0. Where u excludes zero, a second
    # identity eliminates T as well. Either strict sign suffices.
    k = en.point("26/25") * u2 / en.sq(scale)
    if u.lo > 0 or u.hi < 0:
        alternate = k - b*(u + one/u)
        if alternate.lo > 0 or alternate.hi < 0:
            direction = 1 if alternate.lo > 0 else -1
            return direction if branch == "core" else -direction

    common = one - en.sq(a) - en.sq(b) - length*T
    change = k - en.point(2)*b*u
    slope = common + change if branch == "core" else common - change
    if slope.lo > 0:
        return 1
    if slope.hi < 0:
        return -1
    return "SIGN"


def _count(tile, region):
    # Reflection is bijective for each load, including loads on the axes.
    two = en.point(2)
    a, b = (abs(x)/two for x in en.from_box(tile))
    a0, b0 = (en.point(abs(x)/2) for x in tile.midpoint())
    length = en.sqrtp(en.point("26/25"))
    branches = ("core",) if region == 1 else ("core", "plus", "minus")
    count = 0
    # Fixed closed sectors, no adaptive inner search. All interior mesh faces
    # and both chart seams must be root-free at the representative load.
    for branch in branches:
        for j in range(SECTORS):
            lo = str(Fraction(2*j - SECTORS, SECTORS))
            hi = str(Fraction(2*j + 2 - SECTORS, SECTORS))
            direction = _sector(en.interval(lo, hi), a, b, length, region, branch)
            if direction == 0:
                continue
            if isinstance(direction, str):
                return cover.UNDECIDED(direction)
            left, right = (_value(en.point(q), a0, b0, length, branch)[1] for q in (lo, hi))
            if left.lo <= 0 <= left.hi or right.lo <= 0 <= right.hi:
                return cover.UNDECIDED("BOUNDARY")
            if (left.hi < 0) != (right.hi < 0):
                if (left.hi < 0) != (direction == 1):
                    raise ArithmeticError("inconsistent simple crossing")
                count += 1
    return cover.DECIDED(f"roots={count}") if count else cover.NO_SOLUTION


def classify(tile, *, region):
    """Request alternating exact bisections down to the original grid widths."""
    widths = HALF_WIDTHS[region]
    multiples = tuple((hi - lo) * 32 * w.denominator / w.numerator
                      for (lo, hi), w in zip(tile.bounds, widths))
    if any(n < 1 or n.denominator != 1 for n in multiples):
        raise ValueError("expected an aligned patch of the original grid")
    if max(multiples) > 1:
        return cover.SPLIT(0 if multiples[0] >= multiples[1] else 1)
    return _count(tile, region)
