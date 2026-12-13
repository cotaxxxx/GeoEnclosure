"""Grid bounds for angles in radians and exact critical-point tests."""

from fractions import Fraction
from functools import lru_cache

from ._transcendental import _ceil, _grid


def _series(n, d, scale, kind):
    """Alternating series at 0 <= n/d <= 1/2, in units of 1/scale."""
    index = 0 if kind == "cos" else 1
    lo = hi = 0
    positive = True
    if index == 0:
        lower = upper = scale
    else:
        lower, upper = scale * n // d, _ceil(scale * n, d)
    n2, d2 = n * n, d * d
    while upper > 1:
        if positive:
            lo, hi = lo + lower, hi + upper
        else:
            lo, hi = lo - upper, hi - lower
        if kind == "atan":
            mul, div = n2 * index, d2 * (index + 2)
        else:
            mul, div = n2, d2 * (index + 1) * (index + 2)
        lower, upper = lower * mul // div, _ceil(upper * mul, div)
        index += 2
        positive = not positive
    # The whole tail has the sign of its first term and at most its magnitude.
    return (lo, hi + upper) if positive else (lo - upper, hi)


@lru_cache(maxsize=8)
def _pi(scale):
    """Enclose scale*pi by Machin's identity at the requested scale."""
    a, b = _series(1, 5, scale, "atan")
    c, d = _series(1, 239, scale, "atan")
    return 16 * a - 4 * d, 16 * b - 4 * c


def _half_pi_floor(q):
    """Exact floor of 2q/pi for a rational endpoint on either backend."""
    if not q:
        return 0
    if not isinstance(q, Fraction):
        q = Fraction(int(q.p), int(q.q))
    n, d = abs(q.numerator), q.denominator
    w = 64
    while True:
        scale = 1 << w
        lo, hi = _pi(scale)
        top = 2 * n * scale
        k = top // (d * hi)
        # Both bounds are strict. The ratio is never integral for q != 0.
        if k == (top - 1) // (d * lo):
            return k if q > 0 else -k - 1
        w *= 2


def extrema(a, b, cosine):
    """Does the closed interval contain a minimum and/or a maximum?"""
    first, last = -_half_pi_floor(-a), _half_pi_floor(b)
    peak = 0 if cosine else 1
    return (first + (peak + 2 - first) % 4 <= last,
            first + (peak - first) % 4 <= last)


def atan_bounds(q, p):
    if not q:
        return Fraction(0), Fraction(0)
    n, d = abs(q.numerator), q.denominator
    reciprocal = n > d
    if reciprocal:
        n, d = d, n
    quarter = 2 * n > d
    if quarter:
        n, d = d - n, d + n

    def bounds(scale):
        lo, hi = _series(n, d, scale, "atan")
        if quarter or reciprocal:
            a, b = _pi(scale)
            if quarter:
                lo, hi = a // 4 - hi, _ceil(b, 4) - lo
            if reciprocal:
                lo, hi = a // 2 - hi, _ceil(b, 2) - lo
        return (-hi, -lo) if q < 0 else (lo, hi)

    return _grid(p, 32, bounds)


def circular_bounds(q, p, cosine):
    if not q:
        value = Fraction(int(cosine))
        return value, value
    n, d = abs(q.numerator), q.denominator
    halvings = 0
    while 2 * n > d:
        d <<= 1
        halvings += 1

    def bounds(scale):
        if not halvings and cosine:
            return _series(n, d, scale, "cos")
        a, b = _series(n, d, scale, "sin")
        if halvings:
            c, e = _series(n, d, scale, "cos")
            for _ in range(halvings):
                # Simultaneous double angle formulas, including sign changes.
                products = a*c, a*e, b*c, b*e
                a, b = 2 * min(products) // scale, _ceil(2 * max(products), scale)
                low = 0 if c <= 0 <= e else min(c*c, e*e)
                c, e = (2 * low // scale - scale,
                        _ceil(2 * max(c*c, e*e), scale) - scale)
            if cosine:
                return c, e
        return (-b, -a) if q < 0 else (a, b)

    return _grid(p, 32 + 2 * halvings, bounds)
