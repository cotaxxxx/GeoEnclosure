"""Fixed registration. Constructing headers does not run the classifier."""

from fractions import Fraction as Q
from geoenclosure import box, ledger
from model import CURVE_DEPTH, CURVE_LIMIT, POLY_DEPTH, POLY_LIMIT

BETA = "b7445206e534aeaeeff3de729df30db742ed0607"
KAPPAS = {"coupled": Q(1, 2), "independent": Q(0)}
PILOT = (
    (0, 0), (0, 63), (63, 0), (63, 63),
    (31, 31), (31, 32), (32, 31), (32, 32),
    (4, 12), (8, 20), (12, 35), (6, 50),
    (24, 5), (20, 26), (28, 42), (17, 60),
    (35, 9), (46, 28), (39, 37), (43, 57),
    (53, 3), (58, 23), (50, 44), (61, 53),
)
JOBS = [(scope, backend, name)
        for scope, backend in (("full", "arb"), ("pilot", "stdlib"), ("pilot", "arb"))
        for name in KAPPAS]
BITS = 128


def probes(k):
    u, v = ["axis", 0], ["axis", 1]
    def q(x):
        return ["q", str(x)]
    def mul(a, b):
        return ["mul", a, b]
    def sub(a, b):
        return ["sub", a, b]
    def add(a, b):
        return ["add", a, b]
    def sq(a):
        return ["sq", a]
    D, V = mul(q("1/2"), sub(q(3), u)), mul(q(2), v)
    a, b = sub(add(D, V), q(6)), sub(add(q(6), V), D)
    c, s = ["cos", q(1)], ["sin", q(1)]
    g = sub(add(D, mul(V, c)), mul(q(6), sq(c)))
    return [a, b, sub(sq(a), q(k*k)), sub(sq(b), q(k*k)), sub(mul(a, b), q(k*k)),
            *[add(sq(sub(V, q(t))), mul(q(24), D)) for t in (k, -k)],
            *[mul(s, sub(g, mul(q(t), c))) for t in (k, -k)],
            ["sin", ["range", "-4", "4"]], ["cos", ["range", "-4", "4"]]]


def header(scope, backend, name, call):
    k = KAPPAS[name]
    exclusion = "なし"
    if scope == "pilot":
        cells = " ".join(f"{i},{j}" for i, j in PILOT)
        exclusion = [call(ledger.Exclusion, "X_PILOT",
                          "Union of all closed grid cells except these indices (i,j): "+cells,
                          "Only 24 preselected cells per model in the pilot.")]
    return call(ledger.Header,
        problem=call(ledger.Problem, f"Experiment 4-1 {name} {scope} k={k}", ["u", "v"],
            f"E=V(x)+V(y)-({k})sin(x)sin(y), V(x)=(u(1+cos(x))+v(1-cos(2x))+1+cos(3x))/2. "
            "Probes: V''(0), V''(pi), three fixed determinants, two diagonal discriminants, "
            "two signed gradient components at (1,+/-1), sin and cos on [-4,4].", probes(k)),
        domain=call(box.Box, [(-8, 8), (-4, 4)], backend=backend),
        claim="For every parameter in a counted closed cell all stationary points on the torus "
              "are nondegenerate. roots=k gives the total per parameter. See cells.csv for types.",
        excluded=exclusion,
        conventions=call(ledger.Conventions,
            "64x64 closed cells, u first then v. No sums across cells. Four fixed points, "
            "one-axis, equal and unequal cosine orbits with unique lifts as in METHOD.md.",
            "Exclude degeneracy over the cell before counting at its midpoint. "
            "Unresolved cases remain undecided. Stop on Euler mismatch."),
        budget=8191, precision_bits=BITS,
        limits=f"Per cell at most {CURVE_LIMIT} curve nodes to depth {CURVE_DEPTH} and "
               f"{POLY_LIMIT} Bernstein nodes to depth {POLY_DEPTH}, both starting at depth 0. "
               "One 2D Krawczyk test per nonfixed representative, lift radius 2^-24 radians. "
               f"Package beta {BETA}.")
