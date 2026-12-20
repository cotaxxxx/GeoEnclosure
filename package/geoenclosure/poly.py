"""Polynomials of one variable whose coefficients may be intervals (added in 0.5.0).

Coefficients come lowest degree first, as for enclose.horner. Each is an
Interval (for example one that depends on the parameters of a cell) or a QInput.
Every function here encloses or decides for every value of every coefficient in
its interval at once.

- enclose(c, x): Horner's rule intersected with the mean-value form at the
  midpoint of x. Narrower than Horner alone where the polynomial is small and x
  is short, as near a root.
- derivative(c): the coefficients of the derivative.
- near_zero(c, eps): a strict sign of the polynomial on (0, eps], or None.
- tail(c, X): a strict sign of the polynomial on [X, oo), or None.

near_zero and tail are exact rational tests on the coefficient bounds. They
cover the two ends that roots1d.isolate cannot take: an end at 0 where the
polynomial vanishes, and a half-infinite interval.
"""

from ._core import qtype, rational, require, select, sequence, typed, work
from .enclose import Interval, clip, horner, point
from .read import Sign

__all__ = ["enclose", "derivative", "near_zero", "tail"]


def _terms(coefficients):
    terms = sequence(coefficients, "coefficients")
    require(terms, "no coefficients")
    return [c if isinstance(c, Interval) else point(c) for c in terms]


def derivative(coefficients):
    """Coefficients of the derivative, lowest degree first. A constant gives [0]."""
    backend = select()
    with work(backend):
        terms = _terms(coefficients)
        if len(terms) == 1:
            return [point(0)]
        return [point(k) * c for k, c in enumerate(terms) if k > 0]


def enclose(coefficients, x):
    """Enclose the polynomial over x: Horner's rule intersected with the mean-value form."""
    typed(x, Interval, "x")
    with work(x.backend):
        terms = _terms(coefficients)
        for c in terms:
            x._same(c)
        plain = horner(terms, x)
        if len(terms) == 1:
            return plain
        m = point(x.midpoint())
        mean = horner(terms, m) + horner(derivative(terms), x) * (x - m)
        both = clip(plain, mean)
        if both is None:
            raise ArithmeticError("Horner and mean-value enclosures do not meet")
        return both


def _bounds(terms):
    return [t.bounds() for t in terms]


def _sup_abs(lo, hi):
    return max(-lo, hi)


def _strict(lo, hi):
    if lo > 0:
        return Sign.POS
    if hi < 0:
        return Sign.NEG
    return None


def near_zero(coefficients, eps):
    """Return the strict sign of the polynomial on (0, eps], or None.

    Let m be the first index whose coefficient has a strict sign s. If every
    lower coefficient has the weak sign s (it lies in [0, oo) for POS, or in
    (-oo, 0] for NEG) and inf|c_m| > sum over k > m of sup|c_k| eps**(k - m),
    then p(x) has the strict sign s for every x in (0, eps]. Exact rationals only.
    """
    backend = select()
    Q = qtype(backend)
    e = rational(eps, backend)
    require(e > 0, "eps must be positive")
    with work(backend):
        bounds = _bounds(_terms(coefficients))
        for m, (lo, hi) in enumerate(bounds):
            s = _strict(lo, hi)
            if s is not None:
                break
            weak_pos, weak_neg = lo >= 0, hi <= 0
            if not (weak_pos or weak_neg):
                return None
        else:
            return None
        for lo, hi in bounds[:m]:
            if (s == Sign.POS and lo < 0) or (s == Sign.NEG and hi > 0):
                return None
        lo, hi = bounds[m]
        lead = lo if s == Sign.POS else -hi
        rest, power = Q(0), Q(1)
        for lo_k, hi_k in bounds[m + 1:]:
            power = power * e
            rest = rest + _sup_abs(lo_k, hi_k) * power
        return s if lead > rest else None


def tail(coefficients, X):
    """Return the strict sign of the polynomial on [X, oo) for X > 0, or None.

    With n the degree, if the leading coefficient has a strict sign s and
    inf|c_n| > sum over k < n of sup|c_k| X**(k - n), then p(x) has the strict
    sign s for every x >= X. Exact rationals only.
    """
    backend = select()
    Q = qtype(backend)
    x = rational(X, backend)
    require(x > 0, "X must be positive")
    with work(backend):
        bounds = _bounds(_terms(coefficients))
        lo, hi = bounds[-1]
        s = _strict(lo, hi)
        if s is None:
            return None
        lead = lo if s == Sign.POS else -hi
        rest, power = Q(0), Q(1)
        for lo_k, hi_k in reversed(bounds[:-1]):
            power = power / x
            rest = rest + _sup_abs(lo_k, hi_k) * power
        return s if lead > rest else None
