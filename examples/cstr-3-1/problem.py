"""Fixed model definitions and header declarations. No search or reference data."""

from fractions import Fraction

from geoenclosure import box, ledger

MODELS = ("series", "single")
WIDTHS = (Fraction(5, 32), Fraction(5, 128))
ORIGINS = (-12, 0)
MAX_VISITS = 512
MAX_DEPTH = 26
INTERPOLATE_FROM = 8
PRECISION = 128
SAMPLE = tuple((i, j) for i in (6, 19, 32, 44, 57) for j in (8, 24, 40, 56))


def extent(model):
    if model not in MODELS:
        raise ValueError("unknown model")
    return 45 if model == "series" else 15


def windows():
    yield "full", 0, 0, 64
    for i, j in SAMPLE:
        yield f"sample-{i}-{j}", i, j, 1
    yield "patch", 31, 31, 2


def bounds(i, j, size):
    return tuple((str(a + k * w), str(a + (k + size) * w))
                 for a, k, w in zip(ORIGINS, (i, j), WIDTHS))


def probes(model):
    t, beta = ["axis", 0], ["axis", 1]
    one, two = ["q", "1"], ["q", "2"]
    c = ["add", one, beta]

    def fields(theta):
        z = ["q", str(theta)]
        x = ["div", one, ["add", one, ["exp", ["neg", ["add", t, z]]]]]
        gain = one
        h = ["sub", one, x]
        if model == "series":
            v = ["exp", ["neg", ["add", t, ["div", z, two]]]]
            y = ["div", one, ["add", one, ["mul", ["q", "20"], v]]]
            gain = ["add", one, ["mul", two, y]]
            h = ["add", h, ["div", ["mul", y, ["sub", one, y]], gain]]
        heat = ["mul", ["mul", ["q", "15"], x], gain]
        return ["sub", heat, ["mul", c, z]], ["sub", ["mul", z, h], one]

    top = extent(model)
    mid_f, mid_d = fields(Fraction(top, 2))
    return [["exp", t], c, fields(0)[0], mid_f, mid_d, fields(top)[0]]


def cases(model):
    top = extent(model)
    y = "1/(1+20 exp(-t-theta/2))" if model == "series" else "0"
    variables = "(x1,x2,theta)" if model == "series" else "(x1,theta)"
    for name, i, j, size in windows():
        yield name, ledger.Header(
            problem=ledger.Problem(
                f"CSTR 3-1 / {model} / {name} / grid ({i},{j}) size {size}",
                ["t", "beta"],
                f"Da=exp(t), c=1+beta, X=1/(1+exp(-t-theta)), Y={y}. "
                "F=15 X (1+2Y)-c theta, D=theta (1-X+Y (1-Y)/(1+2Y))-1. "
                f"Probes: Da, c, F(0), F({top}/2), D({top}/2), F({top}).",
                probes(model)),
            domain=box.Box(bounds(i, j, size), backend="arb"),
            claim=f"Count all distinct real steady states {variables} of the {model} model "
                  "at every parameter pair in each closed cell.",
            excluded="なし",
            conventions=ledger.Conventions(
                "Include every face in both incident cells. Merge equally oriented temperature "
                "strips before counting. Count distinct states once.",
                "No pole for finite real inputs. Leave possible multiple zeros undecided."),
            budget=2 * size * size - 1,
            limits=f"Per cell at most {MAX_VISITS} temperature strip visits, depth at most "
                   f"{MAX_DEPTH} from 0 on [0,{top}]. At most four corner residuals per visit "
                   f"from depth {INTERPOLATE_FROM}, one sign evaluation per internal run join. "
                   "No parameter subdivision inside a cell.",
            precision_bits=PRECISION)
