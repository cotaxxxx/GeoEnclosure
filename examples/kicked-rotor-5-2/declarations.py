"""Immutable declarations for the primary kicked-rotor experiment 5-2."""
from fractions import Fraction as Q
import json
from pathlib import Path

from geoenclosure import box, ledger

HERE = Path(__file__).resolve().parent
BASE = "10bfc1eb4b60d84594215f904a4f7efd394906e5"
MODELS = {"main": Q(3, 2), "check": Q(0)}
PRODUCTION = "arb"
PRECISION = 128
GRID = 1 << 48
PARAM_DEPTH = 4
PARAM_CALLS = 31
MIN_DEPTH = 6
MAX_DEPTH = 13
BAND_CALLS = 2047
NAMES = ("pi", "R", "M", "Bmin", "D2", "f0", "d0", "S0", "P0", "S1", "P1")
LIMITS = (
    "Six K then six L halvings, lower first, 8191 outer calls. In smoke only, "
    "maximal subtrees without selected cells are INCOMPLETE. Within each cell "
    "bisect K,L,K,L, depth <=4, <=31 attempts. Stop at first undecided child. "
    "At most seven circles per attempt. For each circle bisect x/(2*pi) lower "
    "first, depth <=13, <=2047 band visits including parents. A signed exclusion "
    "can stop at any depth, a simple typed candidate at depth >=6. Test cyclic "
    "groups once per complete circle. Terminal signs on outward 2^-48 grid. "
    "Partial evidence cannot certify a cell. Save variable sign and stability "
    "observations with their bands in angles.jsonl. See METHOD.md."
)


def smoke_cells():
    rows = json.loads((HERE / "prereg/smoke_cells.json").read_bytes())
    if (type(rows) is not list or len(rows) != 24 or
            not all(type(p) is list and len(p) == 2 and
                    all(type(x) is int and 0 <= x < 64 for x in p) for p in rows)):
        raise ValueError("invalid registered selection")
    result = tuple(map(tuple, rows))
    if tuple(sorted(set(result))) != result:
        raise ValueError("smoke cells must be unique and sorted")
    return result


def probes(c):
    """Native ledger DSL. At the angular seam x=0, y=L/2 (mod pi)."""
    def q(n):
        return ["q", str(n)]

    def add(u, v):
        return ["add", u, v]

    def sub(u, v):
        return ["sub", u, v]

    def mul(u, v):
        return ["mul", u, v]

    K, L = ["axis", 0], ["axis", 1]
    R = ["sqrtp", add(["sq", K], ["sq", L])]
    y = ["div", L, q(2)]
    p = add(mul(K, ["sin", y]), mul(L, ["cos", y]))
    d = sub(mul(K, ["cos", y]), mul(L, ["sin", y]))
    h, e = mul(q(c), ["sin", L]), mul(q(2*c), ["cos", L])
    d0 = add(K, q(2*c))
    values = [mul(q(4), ["atan", q(1)]), R, add(R, q(c)),
              sub(q(4-2*c), R), add(R, q(4*c)), L, d0]
    for combine in (add, sub):
        values.extend([add(L, combine(h, p)),
                       mul(add(q(2), d0), add(q(2), combine(e, d)))])
    return tuple(values)


def make_header(model, backend):
    if backend not in ("arb", "stdlib"):
        raise ValueError("choose a single explicit backend")
    c = MODELS[model]
    problem = ledger.Problem(
        name=f"Kicked rotor 5-2 primary {model}, c={c}",
        axes=("K", "L"),
        formula=(
            f"f(x)=K sin(x)+L cos(x)+c sin(2x), c={c}. "
            "T(x,p)=(x+p+f(x),p+f(x)) mod 2*pi. y_k=x+f(x)/2+k*pi. "
            "S_k=f(x)+f(y_k), P_k=(2+f'(x))(2+f'(y_k)). "
            "Native probes in order: pi=4 atan(1), R=sqrt(K^2+L^2), "
            "M=R+c, Bmin=4-2c-R, D2=R+4c, f(0), f'(0), S_0(0), P_0(0), "
            "S_1(0), P_1(0). They bound the lifts, divided difference and "
            "derivatives, and anchor mean-value intervals at the seam. "
            "On the adaptive angular cover angles.jsonl records f, S_k-2*pi*m "
            "or the continuous 2*S_0/f, and the root orientation/type witnesses "
            "f' or P_k (also f for the divided branch)."
        ),
        probes=probes(c),
    )
    return ledger.Header(
        problem=problem,
        domain=box.Box(((0, 2), (0, 2)), backend=backend),
        claim=(
            "COUNTED certifies one constant tuple (f_e,f_h,f_i,n_e,n_h,n_i) "
            "of nondegenerate fixed points and unordered exact period-two orbits "
            "on the entire closed parameter cell. The native label roots=k "
            "uses the sum of the six counts. cells.csv and angles.jsonl give "
            "their breakdown. Require f_h=f_e+f_i and n_h=n_e+n_i-f_i. "
            "No claims about quantum dynamics."
        ),
        excluded="なし",
        conventions=ledger.Conventions(
            boundaries=(
                "Closed K=[i/32,(i+1)/32], L=[j/32,(j+1)/32], i,j=0..63. "
                "Shared faces carry both claims. Angular endpoints 0 and 2*pi "
                "are identical. Count cyclic sign crossings, never one per band. "
                "Both lifts k=0,1 and m=-1,0,1 subject to |m|*pi<=M. "
                "Ordered partners have k'=(k+m) mod 2. Divide totals by two."
            ),
            singularities=(
                "Fixed points f=0 are counted separately. At k=m=0 use "
                "4+integral_0^1 f'(x+t*f(x)/2)dt at and near f=0. "
                "No root with a possible diagonal contact, trace +2 or -2, "
                "or unresolved branch contributes to a counted cell."
            ),
        ),
        budget=8191, limits=LIMITS, precision_bits=PRECISION,
        evidence_grade="DIAGNOSTIC_ONLY",
    )


def registered(model, backend):
    header = make_header(model, backend)
    raw = ledger.header_bytes(header)
    if raw != (HERE / f"prereg/{model}_{backend}.header.jsonl").read_bytes():
        raise ValueError("header bytes differ from preregistration")
    return header, raw
