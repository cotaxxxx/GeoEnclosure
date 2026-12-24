"""Write probe expressions of the ledger with operators (added in 1.1.0, fix log 28).

    from geoenclosure.expr import axis, trees
    x = axis(0)
    probes = trees(x**2 - "3/8", 1 / (x + 2))

builds the same data as the hand-written trees of LEDGER_FORMAT.md, sections 7, 9 and
10. (x**2 is powi, which needs format 0.4; sq(x) works in every format.) An Expr holds
one tree and computes nothing. Nothing is simplified or reordered:
x - y is ["sub", x, y], because another order of evaluation can round differently.
Which operations a ledger format accepts is checked by ledger.Header, as before.
"""

from dataclasses import dataclass

from ._core import exact_fraction, integer, qstr, require, sequence
from .enclose import POWI_MAX, fraction

__all__ = ["Expr", "axis", "q", "rng", "wit", "var", "sq", "sqrtp", "exp", "logp", "sin",
           "cos", "atan", "lo", "hi", "mid", "clip", "hull", "clip_ok", "split", "horner",
           "poly_mv", "polynomial", "trees"]


@dataclass(frozen=True)
class Expr:
    """One expression. `tree` is the nested tuple that ledger.Problem takes.

    Use the functions of this module to build one. Expr(tree) accepts only nonempty
    nested tuples of strings and integers, so that an Expr can never change; whether the
    tree is a valid probe is checked by ledger.Problem."""

    tree: tuple

    def __post_init__(self):
        pending = [self.tree]
        while pending:
            node = pending.pop()
            if type(node) is not tuple or not node:
                raise TypeError("Expr: expected nonempty nested tuples; use the functions of "
                                "geoenclosure.expr")
            for item in node:
                if type(item) is tuple:
                    pending.append(item)
                elif type(item) not in (str, int):
                    raise TypeError(f"Expr: expected str or int in a tree, got "
                                    f"{type(item).__name__}")

    def __bool__(self):
        raise TypeError("an expression has no truth value: it is data for the ledger, "
                        "not a computed result")

    def __add__(self, other):
        return _node("add", self, other)

    def __radd__(self, other):
        return _node("add", other, self)

    def __sub__(self, other):
        return _node("sub", self, other)

    def __rsub__(self, other):
        return _node("sub", other, self)

    def __mul__(self, other):
        return _node("mul", self, other)

    def __rmul__(self, other):
        return _node("mul", other, self)

    def __truediv__(self, other):
        return _node("div", self, other)

    def __rtruediv__(self, other):
        return _node("div", other, self)

    def __neg__(self):
        return _node("neg", self)

    def __abs__(self):
        return _node("abs", self)

    def __pow__(self, n):
        """powi, for a built-in integer 0 <= n <= 1024 (format 0.4)."""
        integer(n, "power")
        require(n <= POWI_MAX, f"power: maximum {POWI_MAX}")
        return _make(("powi", self.tree, n))


def _make(tree):
    """An Expr from a tree built here out of checked parts, without walking it again."""
    e = object.__new__(Expr)
    object.__setattr__(e, "tree", tree)
    return e


def _exact(value):
    return exact_fraction(fraction(value))


def _lift(value):
    return value if isinstance(value, Expr) else q(value)


def _node(op, *children):
    return _make((op, *(_lift(child).tree for child in children)))


def axis(i):
    """Axis i of the box, counted from 0."""
    return _make(("axis", integer(i, "axis")))


def q(value):
    """A rational constant: int, rational string, Fraction or flint.fmpq."""
    return _make(("q", qstr(_exact(value))))


def rng(low, high):
    """The fixed interval [low, high] of two rationals (the operation "range")."""
    low, high = _exact(low), _exact(high)  # before comparing: fixed-width products wrap
    require(low <= high, "reversed range")
    return _make(("range", qstr(low), qstr(high)))


def wit(k):
    """Witness k of the leaf (format 0.4)."""
    return _make(("wit", integer(k, "witness index")))


def var():
    """The variable of a scan (format 0.5, scan expressions only)."""
    return _make(("var",))


def _unary(op, text):
    def build(x):
        return _node(op, x)
    build.__name__ = build.__qualname__ = op
    build.__doc__ = text
    return build


sq = _unary("sq", "Square.")
sqrtp = _unary("sqrtp", "Square root of a nonnegative quantity.")
exp = _unary("exp", "Exponential (format 0.2).")
logp = _unary("logp", "Natural logarithm of a positive quantity (format 0.2).")
sin = _unary("sin", "Sine in radians (format 0.3).")
cos = _unary("cos", "Cosine in radians (format 0.3).")
atan = _unary("atan", "Arctangent in radians (format 0.3).")
lo = _unary("lo", "Lower end, as a point (format 0.4).")
hi = _unary("hi", "Upper end, as a point (format 0.4).")
mid = _unary("mid", "Midpoint, as a point (format 0.4).")


def clip(x, y):
    """Intersection of two enclosures of one quantity."""
    return _node("clip", x, y)


def hull(x, y):
    """Smallest interval holding both."""
    return _node("hull", x, y)


def clip_ok(x, y):
    """Intersection that keeps the defined side when the other is a state (format 0.5)."""
    return _node("clip_ok", x, y)


def split(n, x):
    """Hull over n equal parts of every axis (format 0.5)."""
    return _make(("split", integer(n, "split parts", 2), _lift(x).tree))


def horner(x, *coefficients):
    """c0 + c1 x + ... by Horner's rule, lowest degree first (format 0.4)."""
    require(coefficients, "horner: expected at least one coefficient")
    return _node("horner", x, *coefficients)


def poly_mv(x, *coefficients):
    """Horner's rule intersected with the mean-value form (format 0.5)."""
    require(coefficients, "poly_mv: expected at least one coefficient")
    return _node("poly_mv", x, *coefficients)


def polynomial(coefficients, x):
    """horner(x, *coefficients) for a sequence of numbers or expressions."""
    return horner(x, *sequence(coefficients, "coefficients"))


def trees(*expressions):
    """The tuple of trees to pass as ledger.Problem(probes=...)."""
    require(expressions, "trees: expected at least one expression")
    for e in expressions:
        if not isinstance(e, Expr):
            raise TypeError(f"trees: expected Expr, got {type(e).__name__}")
    return tuple(e.tree for e in expressions)
