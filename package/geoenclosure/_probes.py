"""Closed, data-only grammar for reproducible observations in ledger §7."""

from operator import add, mul, neg, sub, truediv

from ._core import qstr, integer, rational, require, sequence, typed
from .enclose import (_in_range, atan, clip, cos, exp, from_box, hull, interval,
                      logp, point, sin, sq, sqrtp)

UNARY = {"neg": neg, "abs": abs, "sq": sq, "sqrtp": sqrtp, "exp": exp, "logp": logp,
         "sin": sin, "cos": cos, "atan": atan}
BINARY = {"add": add, "sub": sub, "mul": mul, "div": truediv, "clip": clip, "hull": hull}
V01_STATES = ("DIV_ZERO", "SQRT_DOMAIN", "EMPTY")
V02_STATES = V01_STATES + ("EXP_RANGE", "LOG_DOMAIN")
STATES = V02_STATES + ("TRIG_RANGE",)


def freeze(probes, dim, *, version=3):
    found_axis = False

    def expression(node):
        nonlocal found_axis
        node = sequence(node, "probe")
        require(node, "empty probe")
        op = typed(node[0], str, "operation")
        if op == "axis":
            _, axis = sequence(node, op, 2)
            require(integer(axis, "axis") < dim, "probe axis out of range")
            found_axis = True
            return node
        if op in ("q", "range"):
            sequence(node, op, 2 if op == "q" else 3)
            values = [rational(typed(v, str, "probe Q"), "stdlib") for v in node[1:]]
            require(values[0] <= values[-1], "reversed probe range")
            return node
        require(version >= 2 or op not in ("exp", "logp"), f"{op} is invalid in format 0.1")
        require(version >= 3 or op not in ("sin", "cos", "atan"),
                f"{op} is invalid in format 0.{version}")
        require(op in UNARY or op in BINARY, f"unknown operation {op!r}")
        sequence(node, op, 2 if op in UNARY else 3)
        return (op, *(expression(child) for child in node[1:]))

    frozen = tuple(expression(node) for node in sequence(probes, "probes"))
    require(found_axis, "probes must refer to an axis")
    return frozen


def observe(probes, box):
    axes = from_box(box)

    def evaluate(node):
        op = node[0]
        if op == "axis":
            return axes[node[1]]
        if op == "q":
            return point(node[1])
        if op == "range":
            return interval(*node[1:])
        left = evaluate(node[1])
        if isinstance(left, str):
            return left
        if op in UNARY:
            if op == "sqrtp" and left.lo < 0:
                return "SQRT_DOMAIN"
            if op == "exp" and not _in_range(left):
                return "EXP_RANGE"
            if op == "logp" and left.lo <= 0:
                return "LOG_DOMAIN"
            if op in ("sin", "cos") and not _in_range(left):
                return "TRIG_RANGE"
            return UNARY[op](left)
        right = evaluate(node[2])
        if isinstance(right, str):
            return right
        if op == "div" and right.lo <= 0 <= right.hi:
            return "DIV_ZERO"
        value = BINARY[op](left, right)
        return "EMPTY" if value is None else value

    results = []
    for node in probes:
        value = evaluate(node)
        results.append(value if isinstance(value, str) else tuple(map(qstr, value.bounds())))
    return tuple(results)
