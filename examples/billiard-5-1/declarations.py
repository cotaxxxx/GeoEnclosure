"""Preregistered declarations for the primary billiard 5-1 bundle.

Only GeoEnclosure's documented public modules are imported here.  Importing
this module performs no interval evaluation and constructs no Header.
"""

from fractions import Fraction

from geoenclosure import box, enclose as en, ledger


PINNED_COMMIT = "10bfc1eb4b60d84594215f904a4f7efd394906e5"
MODELS = {"main": Fraction(1, 50), "check": Fraction(0)}
PRECISION = 128
PRODUCTION_BACKEND = "stdlib"
OUTER_BUDGET = 8191

# Set to the final, explicit inner rules and limits before preregistration.
# Refusing an unfinished declaration is preferable to emitting a vague header.
INNER_LIMITS = (
    "Outer binary tiling: six a bisections then six b bisections, 8191 calls; "
    "smoke skips maximal subtrees with no preregistered selected cell. "
    "Per original cell, strict convexity uses x=cos(phi) in [-1,1], "
    "dyadic lower-first bisection, max depth 12 and 8191 calls; failure aborts. "
    "Parameter subcells alternate a,b,a, max depth 3 and 15 attempts; "
    "an undecided left child leaves the right child explicitly unvisited. "
    "Normal-angle t=theta/pi in [0,1/2]: lower-first dyadic tree, max depth 9 "
    "and 2047 band calls per parameter attempt; nonzero F excludes a band; "
    "a band with strict stable H,B may stop from depth 4; otherwise split. "
    "Connected candidate leaves are grouped before counting. Support inversion "
    "uses 8 floating-point Newton proposal steps, at most 8 dyadic-radius "
    "trials certified exclusively by public interval endpoint signs; "
    "then at most 20 interval-Newton steps, and, only if the proposal was "
    "not certified, 12 monotone bisections per endpoint. Outward 80-bit "
    "dyadic coarsening and API precision 128 apply throughout the proof. "
    "No refinement after these registered limits; unresolved boundaries stay "
    "UNDECIDED. Record all actual variable observations in the companion ledger."
)

PROBE_NAMES = ("N0", "Npi", "L", "H0", "P0")


def rational_text(value):
    """A canonical Q string accepted by both documented backends."""
    return str(Fraction(value))


def q(value):
    return ["q", rational_text(value)]


def add(left, right):
    return ["add", left, right]


def sub(left, right):
    return ["sub", left, right]


def mul(left, right):
    return ["mul", left, right]


def div(left, right):
    return ["div", left, right]


def horizontal_probes(c):
    """Fixed public expression trees for the horizontal double normal.

    u = r(0), v = r(pi), A = r(0)-r''(0), B = r(pi)-r''(pi).
    At both endpoints r' is exactly zero.  N is the positive-curvature
    numerator, H0 is the second derivative of width in the normal angle,
    and P0 is g1*g2.  The kernel uses these exact expression trees too.
    """
    a, b = ["axis", 0], ["axis", 1]
    common_r = add(add(q(1), a), b)
    u, v = add(common_r, q(c)), sub(common_r, q(c))
    common_A = add(add(q(1), mul(q(5), a)), mul(q(17), b))
    A = add(common_A, q(10 * Fraction(c)))
    B = sub(common_A, q(10 * Fraction(c)))
    N0, Npi = mul(u, A), mul(v, B)
    R0, Rpi = div(["sq", u], A), div(["sq", v], B)
    length = add(u, v)
    H0 = sub(add(R0, Rpi), length)
    P0 = mul(sub(q(1), div(length, R0)), sub(q(1), div(length, Rpi)))
    return (N0, Npi, length, H0, P0)


def eval_probe(expr, axes):
    """Evaluate the public replay DSL using documented interval functions.

    This is bundle code, not GeoEnclosure's private expression evaluator.
    Invalid/domain expressions raise normally; no state is treated as proof.
    """
    op = expr[0]
    if op == "axis":
        return axes[expr[1]]
    if op == "q":
        return en.point(expr[1])
    if op == "range":
        return en.interval(expr[1], expr[2])
    if op == "neg":
        return -eval_probe(expr[1], axes)
    if op == "abs":
        return abs(eval_probe(expr[1], axes))
    unary = {
        "sq": en.sq,
        "sqrtp": en.sqrtp,
        "exp": en.exp,
        "logp": en.logp,
        "sin": en.sin,
        "cos": en.cos,
        "atan": en.atan,
    }
    if op in unary:
        return unary[op](eval_probe(expr[1], axes))
    left, right = eval_probe(expr[1], axes), eval_probe(expr[2], axes)
    if op == "add":
        return left + right
    if op == "sub":
        return left - right
    if op == "mul":
        return left * right
    if op == "div":
        return left / right
    if op == "clip":
        result = en.clip(left, right)
        if result is None:
            raise ValueError("An empty intersection is not a finite interval")
        return result
    if op == "hull":
        return en.hull(left, right)
    raise ValueError("Unknown public replay operation: " + str(op))


def horizontal(a, b, c):
    """Named horizontal observations in precisely the header's order."""
    return dict(zip(PROBE_NAMES, (eval_probe(p, (a, b))
                                 for p in horizontal_probes(c))))


def make_header(model, backend):
    """Build one complete production-domain header without classifying it."""
    if model not in MODELS:
        raise ValueError("model must be main or check")
    if backend not in ("stdlib", "arb"):
        raise ValueError("backend must be explicit: stdlib or arb")
    if not isinstance(INNER_LIMITS, str) or not INNER_LIMITS.strip():
        raise RuntimeError("Finalize INNER_LIMITS before preregistration")
    c = MODELS[model]
    problem = ledger.Problem(
        name="Billiard 5-1 primary: " + model + "; c=" + rational_text(c),
        axes=("a", "b"),
        formula=(
            "r(phi)=1+a*cos(2*phi)+b*cos(4*phi)+c*cos(3*phi); "
            "c=" + rational_text(c) + ". Count double normals using width "
            "W(theta), theta in [0,pi/2]. Endpoints carry weight 1 and "
            "interior stationary points weight 2. Fixed probes, in order: "
            "N0=u*A, Npi=v*B, L=u+v, H0=u^2/A+v^2/B-L, "
            "P0=(1-L/(u^2/A))*(1-L/(v^2/B)); "
            "u=1+a+b+c, v=1+a+b-c, A=1+5*a+17*b+10*c, "
            "B=1+5*a+17*b-10*c. H0=W''(0); P0=g1*g2 at theta=0. "
            "These quantities are used for the mandatory horizontal orbit. "
            "All variable support, convexity and root-band observations are "
            "recorded with their inputs in certificate-ledger.jsonl, under "
            "the preregistered companion schema and verified separately."
        ),
        probes=horizontal_probes(c),
    )
    domain = box.Box((("0", "1/10"), ("-1/40", "1/40")),
                     backend=backend)
    return ledger.Header(
        problem=problem,
        domain=domain,
        claim=(
            "On each of the 64 by 64 closed parameter cells, COUNTED means "
            "strict convexity and a constant nondegenerate stability tuple "
            "(n_e,n_h,n_i) for every parameter, with g1*g2 neither 0 nor 1. "
            "DECIDED roots=k has k=n_e+n_h+n_i; cells.csv and the companion "
            "certificate ledger bind the tuple to that same cell. Every "
            "counted cell must satisfy n_h=n_e+n_i and n_h>=1."
        ),
        excluded="なし",
        conventions=ledger.Conventions(
            boundaries=(
                "The grid cells are closed: a=[i/640,(i+1)/640], "
                "b=[-1/40+j/1280,-1/40+(j+1)/1280]. Shared parameter faces "
                "belong to both adjacent uniform claims. Native tiling is "
                "binary lower-child-first; zero-measure shared faces do not "
                "alter volume accounting. Theta is normal angle modulo pi; "
                "reflection gives [0,pi/2] with endpoint weights 1, interior "
                "weights 2. Nonoverlapping interior root bands require strict "
                "boundary signs; known endpoint roots are handled separately."
            ),
            singularities=(
                "Opposite support normals exclude coincident endpoints. "
                "Every cell must establish r>0 and N=r^2+2*r'^2-r*r''>0 "
                "before orbit counting; failure stops the run. No division "
                "by a zero-containing interval is accepted as evidence. "
                "Unresolved g1*g2=0 or 1 contacts remain UNDECIDED."
            ),
        ),
        budget=OUTER_BUDGET,
        limits=INNER_LIMITS,
        evidence_grade="DIAGNOSTIC_ONLY",
        precision_bits=PRECISION,
    )
