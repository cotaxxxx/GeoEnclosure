"""Worked Example 1. Dimensionless planar circular restricted three-body problem."""

from fractions import Fraction

from geoenclosure import box, cover, enclose as en, ledger
from geoenclosure.read import Sign, sign


# The finite brackets stay strictly inside the three components of R \\ {0, 1}.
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


def cases():
    for backend in ("arb", "stdlib"):
        for name, bounds in RANGES.items():
            yield f"{backend}-{name}", ledger.Header(
                problem=ledger.Problem(
                    "Worked Example 1 / planar Lagrange equilibria / " + name,
                    ["mu"],
                    "t=x+mu, r=norm(t,y), s=norm(t-1,y), U=(1-mu)/r^3, V=mu/s^3. "
                    "Solve (t*(1-U-V)+V-mu,y*(1-U-V))=(0,0). "
                    "Probes: masses mu,1-mu, axial Fx at -2,-1/128,1/128,127/128,129/128,3 "
                    "and the squared height of the unit-circle intersections.",
                    _probes()),
                domain=box.Box([bounds], backend=backend),
                claim="Count all distinct finite planar equilibria for every mass in the closed interval.",
                excluded="なし",
                conventions=ledger.Conventions(
                    "Both mass endpoints included. Separate y=0 from y>0 and y<0.",
                    "The two primaries r=0 and s=0 are outside the equation's domain."),
                limits="Three axial brackets, six endpoint tests and one circle-intersection test "
                       "per mass box. No recursive inner search or depth limit (なし).",
                budget=1, precision_bits=128)
