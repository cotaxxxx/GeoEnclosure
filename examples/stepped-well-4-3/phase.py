"""Bound-state counts from the registered upper-threshold observations."""

from dataclasses import dataclass
from operator import add, mul, neg, sub

from geoenclosure import cover, enclose as en, read

from registration import FIELDS, GRID, N_PROBES

UNARY = {"neg": neg, "abs": abs, "sq": en.sq, "sqrtp": en.sqrtp,
         "exp": en.exp, "sin": en.sin, "cos": en.cos, "atan": en.atan}
BINARY = {"add": add, "sub": sub, "mul": mul, "clip": en.clip}
TOKEN = {read.Sign.POS: "+", read.Sign.NEG: "-", read.Sign.EXACT_ZERO: "0",
         read.Sign.CONTAINS_ZERO: "?"}


class InconsistentCount(ArithmeticError):
    """A certified count contradicts form monotonicity."""


def evaluate(expressions, region):
    """Evaluate only the frozen problem's trees, sharing equal subexpressions."""
    axes = en.from_box(region)
    cache = {}

    def visit(expr):
        if expr in cache:
            return cache[expr]
        op = expr[0]
        if op == "axis":
            v = axes[expr[1]]
        elif op == "q":
            v = en.point(expr[1])
        elif op in UNARY:
            v = UNARY[op](visit(expr[1]))
        else:
            v = BINARY[op](visit(expr[1]), visit(expr[2]))
        if v is None:
            raise ArithmeticError("empty corner intersection")
        cache[expr] = v
        return v

    return tuple(visit(expr) for expr in expressions)


def nodes(angle, value_sign, pi):
    """Zeros over the half well, excluding an uncertified midpoint."""
    if value_sign not in ("+", "-"):
        return None
    high = pi
    for k in range(3):
        side = read.sign(angle - high)
        if side == read.Sign.NEG:
            return k + int(value_sign != ("+" if k % 2 == 0 else "-"))
        if side != read.Sign.POS:
            return None
        if k < 2:
            high = high + pi
    raise ArithmeticError("oscillatory argument outside registered range")


def count_from_wronskian(m, sign):
    """Strictly exclude the upper energy endpoint when F is exactly zero."""
    if sign == "?":
        return None
    if sign == "0":
        return m
    if sign not in ("+", "-"):
        raise ValueError("unknown sign")
    return m + int(sign != ("+" if m % 2 == 0 else "-"))


@dataclass(frozen=True)
class Corner:
    branch: str
    left_nodes: int | None
    right_nodes: int | None
    A: str
    X: str
    F: str
    count: int | None


def endpoint(values, pi, expected):
    v = dict(zip(FIELDS, values, strict=True))
    for axis, exact in zip(("R", "w"), expected, strict=True):
        if v[axis].bounds() != (exact, exact):
            raise ArithmeticError(f"{axis} is not the registered endpoint")
    if 0 in expected:
        return Corner("axis", None, None, "", "", "", 0)
    sign_d = read.sign(v["d"])
    if sign_d == read.Sign.CONTAINS_ZERO:
        return Corner("uncertain", None, None, "", "", "", None)
    branch = {read.Sign.POS: "plus", read.Sign.NEG: "minus",
              read.Sign.EXACT_ZERO: "zero"}[sign_d]
    a, x, f = (TOKEN[read.sign(v[key])] for key in ("A", "X" + branch, "F" + branch))
    left = nodes(v["u"], a, pi)
    if branch == "plus":
        right = nodes(v["z"], x, pi)
    else:
        if x in ("-", "0"):
            raise ArithmeticError("nonpositive value for the nonoscillatory right half")
        right = 0 if x == "+" else None
    count = None
    if left is not None and right is not None:
        count = count_from_wronskian(left + right, f)
    return Corner(branch, left, right, a, x, f, count)


@dataclass(frozen=True)
class Cell:
    lo: Corner
    hi: Corner
    observed: tuple

    @property
    def count(self):
        return self.lo.count if self.lo.count == self.hi.count else None

    @property
    def reason(self):
        if self.lo.count is None or self.hi.count is None:
            return "SIGN"
        if self.lo.count != self.hi.count:
            return "BOUNDARY"
        return "ANSWER" if self.count else "NO_SOLUTION"

    @property
    def decision(self):
        if self.count is None:
            return cover.UNDECIDED(self.reason)
        if self.count == 0:
            return cover.NO_SOLUTION
        return cover.DECIDED(f"roots={self.count}")


def solve_cell(region, expressions):
    values = evaluate(expressions, region)
    if len(values) != N_PROBES:
        raise ValueError("wrong number of observations")
    pi = values[0]
    cut = 1 + len(FIELDS)
    lo = endpoint(values[1:cut], pi, tuple(a for a, b in region.bounds))
    hi = endpoint(values[cut:], pi, tuple(b for a, b in region.bounds))
    if lo.count is not None and hi.count is not None and lo.count > hi.count:
        raise InconsistentCount(f"corner decrease in {region.bounds}: {lo} -> {hi}")
    observed = tuple(tuple(map(str, v.bounds())) for v in values)
    return Cell(lo, hi, observed)


class Rows:
    """Compare every counted pair in a row, even across gaps and out of order."""

    def __init__(self):
        self.by_j = {}

    def add(self, key, count):
        if count is None:
            return
        i, j = key
        row = self.by_j.setdefault(j, {})
        for other, n in row.items():
            if (i - other) * (count - n) < 0:
                raise InconsistentCount(f"R monotonicity: ({other},{j}) N={n}, {key} N={count}")
        row[i] = count


def classifier(header, results, rows):
    def decide(region):
        (a, b), (c, d) = region.bounds
        nr, nw = (b - a) * 4, (d - c) * 64
        if max(nr, nw) > 1:
            return cover.SPLIT(0 if nr >= nw else 1)
        i, j = int(a * 4), int(c * 64)
        if not (nr == nw == 1 and a * 4 == i and c * 64 == j
                and 0 <= i < GRID and 0 <= j < GRID):
            raise ValueError(f"not a grid cell: {region.bounds}")
        key = i, j
        if key in results:
            raise ValueError(f"duplicate cell {key}")
        try:
            cell = solve_cell(region, header.problem.probes)
            rows.add(key, cell.count)
        except InconsistentCount as exc:
            raise InconsistentCount(f"{header.problem.name}, {region.backend}: {exc}") from exc
        results[key] = cell
        return cell.decision

    return decide
