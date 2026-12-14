"""Strict whole-cell certificates for the two-qubit map."""

from dataclasses import dataclass
from operator import add, mul, sub

from geoenclosure import cover, enclose, read

from registration import GRID, MAX_DEPTH, MAX_TESTS, PROBES

BINARY = {"add": add, "sub": sub, "mul": mul}
SIGNS = {read.Sign.POS: "+", read.Sign.NEG: "-", read.Sign.EXACT_ZERO: "0",
         read.Sign.CONTAINS_ZERO: "?"}


def evaluate(expressions, axes):
    """Evaluate the registered trees. Share identical subexpressions within one box."""
    cache = {}

    def visit(node):
        if node in cache:
            return cache[node]
        op = node[0]
        if op == "axis":
            value = axes[node[1]]
        elif op == "q":
            value = enclose.point(node[1])
        elif op == "sq":
            value = enclose.sq(visit(node[1]))
        else:
            value = BINARY[op](visit(node[1]), visit(node[2]))
        cache[node] = value
        return value

    return tuple(visit(expr) for expr in expressions)


class Contradiction(ArithmeticError):
    """A certified negative minor conflicts with SEP or positive definiteness."""


def certificate(signs):
    """Signs follow D, x, y, z, xy, xz, yz, xyz. Equality gives no strict sign."""
    if len(signs) != len(PROBES) or not set(signs) <= set("+-0?"):
        raise ValueError("wrong sign vector")
    negative = [name for name, s in zip(PROBES[1:], signs[1:]) if s == "-"]
    positive_definite = all(signs[k] == "+" for k in (1, 4, 7))
    if negative and (signs[0] == "+" or positive_definite):
        raise Contradiction(f"signs={signs}, negative minors={negative}")
    if signs[0] == "+":
        return "SEP"
    if signs[0] == "-":
        if negative:
            return "BELL"
        if positive_definite:
            return "ENT"
    return None


def long_axis(region):
    (a, b), (c, d) = region.bounds
    return 0 if b - a >= d - c else 1


def cell_index(region):
    """Return the grid key only at a complete, aligned grid cell."""
    indices = []
    for lo, hi in region.bounds:
        k = int(lo * GRID)
        if not (0 <= k < GRID and lo * GRID == k and hi * GRID == k + 1):
            raise ValueError(f"not a grid cell: {region.bounds}")
        indices.append(k)
    return tuple(indices)


@dataclass(frozen=True)
class Result:
    label: str | None
    reason: str
    visits: tuple
    observed: tuple

    @property
    def status(self):
        return "COUNTED" if self.label else "UNDECIDED"

    @property
    def depth(self):
        return max(len(path) for path, _ in self.visits)


def solve_cell(cell, expressions):
    """Return a class only if the lower-first cover closes with one label."""
    visits = []
    observed = ()

    def descend(region, path):
        nonlocal observed
        if len(visits) >= MAX_TESTS:
            return None, "INNER_LIMIT"
        values = evaluate(expressions, enclose.from_box(region))
        if not path:
            observed = tuple(tuple(map(str, x.bounds())) for x in values)
        signs = "".join(SIGNS[read.sign(x)] for x in values)
        visits.append((path, signs))
        try:
            label = certificate(signs)
        except Contradiction as exc:
            raise Contradiction(f"{exc}, path={path!r}, box={region.bounds}") from exc
        if label is not None:
            return label, "ANSWER"
        if len(path) == MAX_DEPTH:
            return None, "DEPTH"
        low, high = region.split(long_axis(region))
        first = descend(low, path + "0")
        if first[0] is None:
            return first
        second = descend(high, path + "1")
        if second[0] is None:
            return second
        if first[0] != second[0]:
            return None, "BOUNDARY"
        return first

    label, reason = descend(cell, "")
    return Result(label, reason, tuple(visits), observed)


def classifier(header, results):
    """The outer ledger has one leaf per cell. Inner sign tests stay separate."""
    expressions = header.problem.probes

    def decide(region):
        if any((b - a) * GRID > 1 for a, b in region.bounds):
            return cover.SPLIT(long_axis(region))
        key = cell_index(region)
        if key in results:
            raise ValueError(f"duplicate cell {key}")
        try:
            result = solve_cell(region, expressions)
        except Contradiction as exc:
            raise Contradiction(
                f"{header.problem.name}, {region.backend}, cell={key}, {exc}"
            ) from exc
        results[key] = result
        if result.label is None:
            return cover.UNDECIDED(result.reason)
        return cover.DECIDED(result.label)

    return decide
