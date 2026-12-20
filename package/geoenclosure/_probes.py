"""Closed, data-only grammar for reproducible observations in ledger §7."""

from operator import add, mul, neg, sub, truediv

from ._core import qstr, integer, rational, require, sequence, typed
from .enclose import (POWI_MAX, _in_range, atan, clip, cos, exp, from_box, horner,
                      hull, interval, logp, point, powi, sin, sq, sqrtp)

UNARY = {"neg": neg, "abs": abs, "sq": sq, "sqrtp": sqrtp, "exp": exp, "logp": logp,
         "sin": sin, "cos": cos, "atan": atan}
BINARY = {"add": add, "sub": sub, "mul": mul, "div": truediv, "clip": clip, "hull": hull}
# Format 0.4 (package 0.5.0): witnesses, interval ends and midpoints, powers, Horner.
ENDS = ("lo", "hi", "mid")
V01_STATES = ("DIV_ZERO", "SQRT_DOMAIN", "EMPTY")
V02_STATES = V01_STATES + ("EXP_RANGE", "LOG_DOMAIN")
STATES = V02_STATES + ("TRIG_RANGE",)
V04_STATES = STATES + ("NO_WITNESS",)


def freeze(probes, dim, *, version=3, witnesses=0):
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
        if op in ("wit", "powi", "horner") or op in ENDS:
            require(version >= 4, f"{op} is invalid in format 0.{version}")
        if op == "wit":
            _, k = sequence(node, op, 2)
            require(integer(k, "witness index") < witnesses, "witness index out of range")
            return node
        if op in ENDS:
            sequence(node, op, 2)
            return (op, expression(node[1]))
        if op == "powi":
            _, child, n = sequence(node, op, 3)
            require(integer(n, "powi exponent") <= POWI_MAX, f"powi exponent: maximum {POWI_MAX}")
            return (op, expression(child), n)
        if op == "horner":
            require(len(node) >= 3, "horner: expected a variable and at least one coefficient")
            return (op, *(expression(child) for child in node[1:]))
        require(op in UNARY or op in BINARY, f"unknown operation {op!r}")
        sequence(node, op, 2 if op in UNARY else 3)
        return (op, *(expression(child) for child in node[1:]))

    frozen = tuple(expression(node) for node in sequence(probes, "probes"))
    require(found_axis, "probes must refer to an axis")
    return frozen


def evaluate(probes, box, witness=()):
    """Enclose every expression on the box; return Intervals and state strings."""
    axes = from_box(box)

    def end(x, op):
        lo, hi = x.bounds()
        q = lo if op == "lo" else hi if op == "hi" else (lo + hi) / 2
        return point(q)

    def value(node):
        op = node[0]
        if op == "axis":
            return axes[node[1]]
        if op == "q":
            return point(node[1])
        if op == "range":
            return interval(*node[1:])
        if op == "wit":
            w = witness[node[1]]
            return "NO_WITNESS" if w is None else interval(*w)
        left = value(node[1])
        if isinstance(left, str):
            return left
        if op in ENDS:
            return end(left, op)
        if op == "powi":
            return powi(left, node[2])
        if op == "horner":
            coefficients = []
            for child in node[2:]:
                c = value(child)
                if isinstance(c, str):
                    return c
                coefficients.append(c)
            return horner(coefficients, left)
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
        right = value(node[2])
        if isinstance(right, str):
            return right
        if op == "div" and right.lo <= 0 <= right.hi:
            return "DIV_ZERO"
        result = BINARY[op](left, right)
        return "EMPTY" if result is None else result

    return tuple(value(node) for node in probes)


def observe(probes, box, witness=()):
    return tuple(v if isinstance(v, str) else tuple(map(qstr, v.bounds()))
                 for v in evaluate(probes, box, witness))


def sign_of(observed, required):
    """True when a recorded result has the strict sign POS or NEG that a rule requires."""
    if isinstance(observed, str):
        return False
    lo, hi = (rational(v, "stdlib") if isinstance(v, str) else v for v in observed)
    return lo > 0 if required == "POS" else hi < 0

