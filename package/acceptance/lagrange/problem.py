"""Worked Example 1. Dimensionless planar circular restricted three-body problem."""

from fractions import Fraction
from operator import neg, sub, truediv

from geoenclosure import box, cover, enclose as en, ledger
from geoenclosure.read import Sign, sign


# The finite brackets stay strictly inside the three components of the punctured real axis.
BRACKETS = (("-2", "-1/128"), ("1/128", "127/128"), ("129/128", "3"))
RANGES = {
    "full": ("1/10000", "1/2"),
    "small-mass": ("1/10000", "1/8192"),
    "near-equal": ("63/128", "1/2"),
}


def _residual(t, mu, q, sub, div, sq, neg):
    # Compute the signed reciprocal squares on the known sides of 0 and 1.
    u = q(t)
    one = q("1")
    delta = sub(u, one)
    left = div(sub(one, mu), sq(u))
    right = div(mu, sq(delta))
    if Fraction(t) < 0:
        left = neg(left)
    if Fraction(t) < 1:
        right = neg(right)
    return sub(sub(sub(u, mu), left), right)


def _probes():
    def node(name):
        return lambda *args: [name, *args]

    mu = ["axis", 0]
    ops = tuple(map(node, ("q", "sub", "div", "sq", "neg")))
    return [mu, ["sub", ["q", "1"], mu],
            *(_residual(t, mu, *ops) for pair in BRACKETS for t in pair),
            ["sub", ["q", "1"], ["sq", ["div", ["q", "1"], ["q", "2"]]]]]


def cases(*, backend=None):
    """Select just stdlib on hosts without python-flint."""
    if backend not in (None, "arb", "stdlib"):
        raise ValueError("unknown backend")
    for selected in (("arb", "stdlib") if backend is None else (backend,)):
        for name, bounds in RANGES.items():
            yield f"{selected}-{name}", ledger.Header(
                problem=ledger.Problem(
                    "Worked Example 1 / planar Lagrange equilibria / " + name,
                    ["mu"],
                    "t=x+mu, r=norm(t,y), s=norm(t-1,y), U=(1-mu)/r^3, V=mu/s^3. "
                    "Solve (t*(1-U-V)+V-mu,y*(1-U-V))=(0,0). "
                    "Probes: masses mu,1-mu, axial Fx at -2,-1/128,1/128,127/128,129/128,3 "
                    "and the squared height of the unit-circle intersections.",
                    _probes()),
                domain=box.Box([bounds], backend=selected),
                claim="Count all distinct finite planar equilibria for every mass in the closed interval.",
                excluded="なし",
                conventions=ledger.Conventions(
                    "Both mass endpoints included. Separate y=0 from y>0 and y<0.",
                    "The two primaries r=0 and s=0 are outside the equation's domain."),
                limits="Three axial brackets, six endpoint tests and one circle-intersection test "
                       "per mass box. No recursive inner search or depth limit (なし).",
                budget=1, precision_bits=128)


def classify(tile):
    """Count roots from separated components. There is no expected-count input."""
    mu, = en.from_box(tile)
    one = en.point(1)
    if sign(mu) != Sign.POS or sign(one - mu) != Sign.POS:
        return cover.UNDECIDED("SINGULARITY")

    # On each axial component Fx' = 1 + 2 U + 2 V > 0 everywhere.
    count = 0
    for bracket in BRACKETS:
        left, right = (_residual(t, mu, en.point, sub, truediv, en.sq, neg) for t in bracket)
        if sign(left) != Sign.NEG or sign(right) != Sign.POS:
            return cover.UNDECIDED("SIGN")
        count += 1

    # With y != 0 the equations give U+V=1 and V=mu, hence r=s=1.
    # Subtracting the two squared radii gives 2t=1.
    t = one / en.point(2)
    height2 = one - en.sq(t)
    if sign(height2) != Sign.POS:
        return cover.UNDECIDED("SIGN")
    height = en.sqrtp(height2)
    for y, side in ((-height, Sign.NEG), (height, Sign.POS)):
        if sign(y) != side:
            return cover.UNDECIDED("OVERLAP")
        count += 1
    return cover.DECIDED(f"roots={count}")
