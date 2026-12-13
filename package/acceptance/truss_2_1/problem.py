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
