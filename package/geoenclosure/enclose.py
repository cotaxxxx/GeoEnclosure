"""Closed intervals. Arb arithmetic rounds individual endpoint operations outwards."""

from dataclasses import dataclass
from fractions import Fraction
from math import isqrt
from operator import mul, truediv

from ._core import (bits, decimal as _digits, exact_fraction, flint_module, integer,
                    normalize_fraction_fields, precision, qtype, rational, require, select,
                    sequence, typed, work)
from ._transcendental import exp_bounds, log_bounds
from ._trig import atan_bounds, circular_bounds, extrema
from .box import Box

__all__ = ["Interval", "precision", "interval", "point", "from_arb", "from_box", "dyadic",
           "fraction", "exact", "decimal", "decimals", "significant", "coarsen",
           "sq", "powi", "horner", "sqrtp", "exp", "logp", "sin", "cos", "atan", "clip", "hull"]


def _finite(x):
    if not x.is_finite():
        raise ArithmeticError("nonfinite Arb value")
    return x


def _rounded(a, b, backend):
    if backend == "arb":
        a, b = _finite(a).lower(), _finite(b).upper()
    return Interval(a, b, backend)


def _negate(x):
    # Python's unary - on an arb can round at the *current* context precision.
    return -x if isinstance(x, Fraction) else x.neg(exact=True)


@dataclass(frozen=True)
class Interval:
    lo: object
    hi: object
    backend: str

    def __post_init__(self):
        if self.backend == "stdlib":
            # Direct construction (including callback results) bypasses interval().
            for x in (self.lo, self.hi):
                typed(x, Fraction, "endpoint")
            normalize_fraction_fields(self, "lo", "hi")
        else:
            require(self.backend == "arb", "unknown backend")
            arb = flint_module().arb
            for x in (self.lo, self.hi):
                require(_finite(typed(x, arb, "endpoint")).is_exact(), "inexact endpoint")
        require(self.lo <= self.hi, "reversed interval")

    def __setstate__(self, state):
        # Validate and normalize before any operation can use restored endpoints.
        self.__init__(**state)

    def bounds(self):
        if self.backend == "arb":
            return self.lo.fmpq(), self.hi.fmpq()
        return self.lo, self.hi

    def midpoint(self):
        """Exact rational midpoint of the stored endpoints (added in 0.4.0)."""
        lo, hi = self.bounds()
        return (lo + hi) / 2

    def _same(self, y):
        require(self.backend == typed(y, Interval, "operand").backend, "mixed backends")

    def __add__(self, y):
        self._same(y)
        with work(self.backend):
            return _rounded(self.lo + y.lo, self.hi + y.hi, self.backend)

    def __sub__(self, y):
        self._same(y)
        with work(self.backend):
            return _rounded(self.lo - y.hi, self.hi - y.lo, self.backend)

    def _corners(self, y, operation):
        with work(self.backend):
            values = [operation(a, b) for a in (self.lo, self.hi) for b in (y.lo, y.hi)]
            if self.backend == "arb":
                low = min(_finite(v).lower() for v in values)
                high = max(v.upper() for v in values)
            else:
                low, high = min(values), max(values)
            return Interval(low, high, self.backend)

    def __mul__(self, y):
        self._same(y)
        return self._corners(y, mul)

    def __truediv__(self, y):
        self._same(y)
        if y.lo <= 0 <= y.hi:
            raise ZeroDivisionError("interval divisor contains zero")
        return self._corners(y, truediv)

    def __neg__(self):
        return Interval(_negate(self.hi), _negate(self.lo), self.backend)

    def __abs__(self):
        a = _negate(self.lo) if self.lo < 0 else self.lo
        b = _negate(self.hi) if self.hi < 0 else self.hi
        low = type(a)(0) if self.lo <= 0 <= self.hi else min(a, b)
        return Interval(low, max(a, b), self.backend)


def interval(lo, hi):
    backend = select()
    a, b = rational(lo, backend), rational(hi, backend)
    require(a <= b, "reversed interval")
    if backend == "stdlib":
        return Interval(a, b, backend)
    with work(backend):
        arb = flint_module().arb
        return _rounded(arb(a), arb(b), backend)


def point(q):
    return interval(q, q)


def from_arb(value):
    require(select() == "arb", "from_arb needs the arb backend")
    typed(value, flint_module().arb, "value")
    with work("arb"):
        return _rounded(value, value, "arb")


def dyadic(q, bits, direction):
    """Round q to the grid 2**-bits, "down" or "up" (added in 0.5.0).

    Use it to give root-window ends and other endpoints short denominators before
    exact arithmetic on stdlib, for example an end obtained from sqrtp. The result
    is an exact rational of the active backend: down <= q <= up, with equality
    only when q is already on the grid.
    """
    backend = select()
    q = rational(q, backend)
    integer(bits, "bits")
    require(direction in ("down", "up"), 'direction: expected "down" or "up"')
    a, b = (q.numerator, q.denominator) if isinstance(q, Fraction) else (int(q.p), int(q.q))
    s = 1 << bits
    k = (a * s) // b if direction == "down" else -((-a * s) // b)
    return qtype(backend)(k, s)


def fraction(q):
    """The exact value of a backend rational (Fraction or flint.fmpq), an int or a
    rational string, as a Python Fraction (added in 0.6.0). Use it to pass values
    between processes or backends; exact() converts back."""
    if isinstance(q, Fraction):
        return q
    if isinstance(q, int) and not isinstance(q, bool):
        return Fraction(q)
    if isinstance(q, str):
        return Fraction(rational(q, "stdlib"))
    if type(q).__name__ == "fmpq" and isinstance(q, flint_module().fmpq):
        return Fraction(int(q.p), int(q.q))
    raise TypeError(f"fraction: expected Fraction, flint.fmpq, int or a rational string, "
                    f"got {type(q).__name__}")


def exact(q):
    """q (a Fraction, flint.fmpq, int or rational string) as an exact rational of the
    active backend (added in 0.6.0). The inverse of fraction()."""
    backend = select()
    if isinstance(q, (int, str)) and not isinstance(q, bool):
        return rational(q, backend)
    # Built from the integers, so the length limit on decimal strings does not apply
    # (corrected in 1.1.0, fix log 46).
    q = exact_fraction(fraction(q))
    return qtype(backend)(q.numerator, q.denominator)


DECIMAL_PLACES_MAX = 4096


def _step(a, b, direction):
    """a / b rounded to an integer towards -infinity ("down") or +infinity ("up"), b > 0."""
    return a // b if direction == "down" else -(-a // b)


def _direction(value):
    typed(value, str, "direction")
    require(value in ("down", "up"), 'direction: expected "down" or "up"')


def decimal(q, places, direction):
    """q rounded outward to a decimal string with exactly `places` digits after the point
    (added in 1.1.0, fix log 37). "down" rounds towards -infinity and "up" towards
    +infinity, so the string is never above, respectively below, q. No exponent, and no
    sign on zero. Takes what fraction() takes, on either backend."""
    q = exact_fraction(fraction(q))
    integer(places, "places")
    require(places <= DECIMAL_PLACES_MAX, f"places: maximum {DECIMAL_PLACES_MAX}")
    _direction(direction)
    k = _step(q.numerator * 10 ** places, q.denominator, direction)
    text = _digits(abs(k)).zfill(places + 1)
    if places:
        text = text[:-places] + "." + text[-places:]
    return "-" + text if k < 0 else text


def decimals(x, places):
    """The endpoints of x as decimal strings, lower rounded down and upper rounded up
    (added in 1.1.0)."""
    lo, hi = typed(x, Interval, "x").bounds()
    return decimal(lo, places, "down"), decimal(hi, places, "up")


def _significant(q, size, direction):
    """A Fraction rounded to `size` significant bits."""
    a, b = q.numerator, q.denominator
    if not a:
        return q
    m = abs(a)
    e = m.bit_length() - b.bit_length()  # 2**(e-1) < |q| < 2**(e+1)
    if (m < b << e) if e >= 0 else (m << -e < b):
        e -= 1
    # Now 2**e <= |q| < 2**(e+1). Round to the grid 2**(e+1-size) = 2**-shift.
    shift = size - 1 - e
    if shift >= 0:
        return Fraction(_step(a << shift, b, direction), 1 << shift)
    return Fraction(_step(a, b << -shift, direction) << -shift)


def significant(q, bits, direction):
    """Round q to `bits` significant binary digits, "down" or "up" (added in 1.1.0, fix
    log 39). With 2**e <= |q| < 2**(e+1) the grid is 2**(e+1-bits), so the error is at
    most |q| * 2**(1-bits) whatever the size of q, where dyadic() has one absolute grid.
    The sign is kept, and a nonzero q never becomes 0. The result is an exact rational of
    the active backend: down <= q <= up, with equality only when q is on the grid."""
    backend = select()
    q = exact_fraction(fraction(q))
    integer(bits, "bits", 1)
    _direction(direction)
    r = _significant(q, bits, direction)
    return qtype(backend)(r.numerator, r.denominator)


def coarsen(x, bits):
    """An interval that contains x, with endpoints rounded outward to `bits` significant
    binary digits (added in 1.1.0). On arb an endpoint with more digits than the working
    precision is rounded outward once more."""
    with work(typed(x, Interval, "x").backend):
        lo, hi = x.bounds()
        return interval(significant(lo, bits, "down"), significant(hi, bits, "up"))


def from_box(box):
    with work(typed(box, Box, "box").backend):
        return tuple(interval(a, b) for a, b in box.bounds)


def sq(x):
    a = abs(typed(x, Interval, "x"))
    with work(a.backend):
        result = _rounded(a.lo * a.lo, a.hi * a.hi, a.backend)
        return _nonnegative(result)


POWI_MAX = 1024


def powi(x, n):
    """Enclose x**n for a built-in integer 0 <= n <= 1024 from the endpoints (added in 0.4.0).

    Odd n is monotone. Even n uses |x|, so an interval containing 0 starts at 0.
    The bound on n keeps exact powers and Arb conversions within reach.
    """
    typed(x, Interval, "x")
    integer(n, "n")
    require(n <= POWI_MAX, f"n: maximum {POWI_MAX}")
    with work(x.backend):
        if n == 0:
            return point(1)
        if n % 2:
            return _rounded(x.lo ** n, x.hi ** n, x.backend)
        a = abs(x)
        return _nonnegative(_rounded(a.lo ** n, a.hi ** n, a.backend))


def horner(coefficients, x):
    """Enclose c0 + c1*x + ... + cn*x**n by Horner's rule (added in 0.4.0).

    Coefficients come lowest degree first. Each is an Interval (for example one
    that depends on parameters) or a QInput. The result encloses the polynomial
    over x and over every coefficient value, possibly with overestimation.
    """
    typed(x, Interval, "x")
    terms = sequence(coefficients, "coefficients")
    require(terms, "no coefficients")
    with work(x.backend):
        terms = [c if isinstance(c, Interval) else point(c) for c in terms]
        for c in terms:
            x._same(c)
        result = terms[-1]
        for c in reversed(terms[:-1]):
            result = result * x + c
        return result


def _nonnegative(x):
    return x if x.lo >= 0 else Interval(type(x.lo)(0), x.hi, x.backend)


def _root(q, upper):
    u, v = q.numerator, q.denominator
    a, b = isqrt(u), isqrt(v)
    if a*a == u and b*b == v:
        return Fraction(a, b)
    scale = 1 << bits()
    k = isqrt((u * scale * scale) // v)
    return Fraction(k + int(upper), scale)


def sqrtp(x):
    require(typed(x, Interval, "x").lo >= 0, "negative sqrt argument")
    with work(x.backend):
        if x.backend == "arb":
            return _nonnegative(_rounded(x.lo.sqrt(), x.hi.sqrt(), "arb"))
        return Interval(_root(x.lo, False), _root(x.hi, True), "stdlib")


def _monotone(x, bounds):
    left = bounds(x.lo, bits())
    right = left if x.lo == x.hi else bounds(x.hi, bits())
    return Interval(left[0], right[1], "stdlib")


def _in_range(x):
    return x.lo >= -1024 and x.hi <= 1024


def exp(x: Interval) -> Interval:
    """Enclose exp(x) on [-1024, 1024]."""
    require(_in_range(typed(x, Interval, "x")), "exp argument outside [-1024, 1024]")
    with work(x.backend):
        if x.backend == "arb":
            return _rounded(x.lo.exp(), x.hi.exp(), "arb")
        return _monotone(x, exp_bounds)


def logp(x: Interval) -> Interval:
    """Enclose the natural logarithm on a strictly positive interval."""
    require(typed(x, Interval, "x").lo > 0, "nonpositive log argument")
    with work(x.backend):
        if x.backend == "arb":
            return _rounded(x.lo.log(), x.hi.log(), "arb")
        return _monotone(x, log_bounds)


def _circular(x, cosine):
    require(_in_range(typed(x, Interval, "x")), "angle outside [-1024, 1024]")

    def endpoint(v):
        if x.backend == "arb":
            value = _finite(v.cos() if cosine else v.sin())
            return value.lower(), value.upper()
        return circular_bounds(v, bits(), cosine)

    with work(x.backend):
        a, b = endpoint(x.lo)
        if x.lo == x.hi:
            return Interval(a, b, x.backend)
        c, d = endpoint(x.hi)
        trough, peak = extrema(*x.bounds(), cosine)
        lo = type(a)(-1) if trough else min(a, c)
        hi = type(b)(1) if peak else max(b, d)
        return Interval(lo, hi, x.backend)


def sin(x: Interval) -> Interval:
    """Enclose sine on [-1024, 1024] radians."""
    return _circular(x, False)


def cos(x: Interval) -> Interval:
    """Enclose cosine on [-1024, 1024] radians."""
    return _circular(x, True)


def atan(x: Interval) -> Interval:
    """Enclose the principal arctangent in radians."""
    with work(typed(x, Interval, "x").backend):
        if x.backend == "arb":
            return _rounded(x.lo.atan(), x.hi.atan(), "arb")
        return _monotone(x, atan_bounds)


def clip(x, y):
    typed(x, Interval, "x")._same(y)
    a, b = max(x.lo, y.lo), min(x.hi, y.hi)
    return None if b < a else Interval(a, b, x.backend)


def hull(x, y):
    typed(x, Interval, "x")._same(y)
    return Interval(min(x.lo, y.lo), max(x.hi, y.hi), x.backend)
