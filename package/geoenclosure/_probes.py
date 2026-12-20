"""Closed, data-only grammar for reproducible observations in ledger §7."""

from operator import add, mul, neg, sub, truediv

from ._core import qstr, integer, rational, require, sequence, typed
from .enclose import (POWI_MAX, _in_range, atan, clip, cos, exp, from_box, horner,
                      hull, interval, logp, point, powi, sin, sq, sqrtp)
from . import poly as _poly

UNARY = {"neg": neg, "abs": abs, "sq": sq, "sqrtp": sqrtp, "exp": exp, "logp": logp,
         "sin": sin, "cos": cos, "atan": atan}
BINARY = {"add": add, "sub": sub, "mul": mul, "div": truediv, "clip": clip, "hull": hull}
# Format 0.4 (package 0.5.0): witnesses, interval ends and midpoints, powers, Horner.
ENDS = ("lo", "hi", "mid")
V01_STATES = ("DIV_ZERO", "SQRT_DOMAIN", "EMPTY")
V02_STATES = V01_STATES + ("EXP_RANGE", "LOG_DOMAIN")
STATES = V02_STATES + ("TRIG_RANGE",)
V04_STATES = STATES + ("NO_WITNESS",)
# Format 0.5 (package 0.6.0): poly_mv, clip_ok, split, and var inside scans. No new state.
V05_STATES = V04_STATES
SPLIT_MAX, SPLIT_BOXES = 8, 512


def freeze(probes, dim, *, version=3, witnesses=0, var=False, need_axis=True):
    """Validate and freeze probe expressions. `var` allows ["var"] (scan expressions of
    format 0.5); `need_axis` requires at least one ["axis", i] somewhere."""
    found_axis = False
    in_split = False

    def expression(node):
        nonlocal found_axis, in_split
        node = sequence(node, "probe")
        require(node, "empty probe")
        op = typed(node[0], str, "operation")
        if op == "axis":
            _, axis = sequence(node, op, 2)
            require(integer(axis, "axis") < dim, "probe axis out of range")
            found_axis = True
            return node
        if op == "var":
            require(version >= 5 and var, "var is valid only in scan expressions of format 0.5")
            sequence(node, op, 1)
            return node
        if op in ("poly_mv", "clip_ok", "split"):
            require(version >= 5, f"{op} is invalid in format 0.{version}")
        if op == "split":
            _, n, child = sequence(node, op, 3)
            integer(n, "split parts")
            require(2 <= n <= SPLIT_MAX, f"split parts: expected 2 to {SPLIT_MAX}")
            require(n ** dim <= SPLIT_BOXES, f"split: at most {SPLIT_BOXES} sub-boxes")
            # 0.6.0 review: nested splits multiply the work without bound when replayed.
            require(not in_split, "split cannot contain another split")
            in_split = True
            try:
                return (op, n, expression(child))
            finally:
                in_split = False
        if op == "poly_mv":
            require(len(node) >= 3, "poly_mv: expected a variable and at least one coefficient")
            return (op, *(expression(child) for child in node[1:]))
        if op == "clip_ok":
            sequence(node, op, 3)
            return (op, expression(node[1]), expression(node[2]))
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
    require(found_axis or not need_axis, "probes must refer to an axis")
    return frozen


def _parts(x, n):
    lo, hi = x.bounds()
    step = (hi - lo) / n
    return [interval(lo + step * k, hi if k == n - 1 else lo + step * (k + 1)) for k in range(n)]


def _sub_boxes(axes, n):
    boxes = [()]
    for x in axes:
        boxes = [b + (p,) for b in boxes for p in _parts(x, n)]
    return boxes


def evaluate(probes, box, witness=(), var=None):
    """Enclose every expression on the box; return Intervals and state strings.

    `var` is the Interval that ["var"] stands for (scan expressions, format 0.5)."""
    whole = from_box(box)

    def end(x, op):
        lo, hi = x.bounds()
        q = lo if op == "lo" else hi if op == "hi" else (lo + hi) / 2
        return point(q)

    def value(node, axes):
        op = node[0]
        if op == "axis":
            return axes[node[1]]
        if op == "var":
            require(var is not None, "var has no value outside a scan")
            return var
        if op == "split":
            result = None
            for sub in _sub_boxes(axes, node[1]):
                v = value(node[2], sub)
                if isinstance(v, str):
                    return v
                result = v if result is None else hull(result, v)
            return result
        if op == "clip_ok":
            u, v = value(node[1], axes), value(node[2], axes)
            if isinstance(u, str) and isinstance(v, str):
                return u
            if isinstance(u, str):
                return v
            if isinstance(v, str):
                return u
            both = clip(u, v)
            return "EMPTY" if both is None else both
        if op == "q":
            return point(node[1])
        if op == "range":
            return interval(*node[1:])
        if op == "wit":
            w = witness[node[1]]
            return "NO_WITNESS" if w is None else interval(*w)
        left = value(node[1], axes)
        if isinstance(left, str):
            return left
        if op in ENDS:
            return end(left, op)
        if op == "powi":
            return powi(left, node[2])
        if op in ("horner", "poly_mv"):
            coefficients = []
            for child in node[2:]:
                c = value(child, axes)
                if isinstance(c, str):
                    return c
                coefficients.append(c)
            if op == "horner":
                return horner(coefficients, left)
            try:
                return _poly.enclose(coefficients, left)
            except ArithmeticError:
                return "EMPTY"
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
        right = value(node[2], axes)
        if isinstance(right, str):
            return right
        if op == "div" and right.lo <= 0 <= right.hi:
            return "DIV_ZERO"
        result = BINARY[op](left, right)
        return "EMPTY" if result is None else result

    return tuple(value(node, whole) for node in probes)


def observe(probes, box, witness=()):
    return tuple(v if isinstance(v, str) else tuple(map(qstr, v.bounds()))
                 for v in evaluate(probes, box, witness))


def sign_of(observed, required):
    """True when a recorded result has the strict sign POS or NEG that a rule requires."""
    if isinstance(observed, str):
        return False
    lo, hi = (rational(v, "stdlib") if isinstance(v, str) else v for v in observed)
    return lo > 0 if required == "POS" else hi < 0

