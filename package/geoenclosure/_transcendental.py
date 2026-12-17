"""Certified dyadic endpoints for stdlib. All internal bounds are scaled integers."""

from fractions import Fraction


def _ceil(a, b):
    return -(-a // b)


def _grid(p, guard, bounds):
    """Refine enclosures of a known irrational until its grid cell is unique."""
    w = p + guard
    while True:
        lo, hi = bounds(1 << w)
        # lo < 2**w * f < hi by irrationality. Right shifts floor even for ln(q) < 0.
        k = lo >> (w - p)
        if k == (hi - 1) >> (w - p):
            return Fraction(k, 1 << p), Fraction(k + 1, 1 << p)
        w *= 2


def exp_bounds(q, p):
    if not q:
        return Fraction(1), Fraction(1)
    n, d = abs(q.numerator), q.denominator
    halvings = 0
    while 2 * n > d:
        d <<= 1
        halvings += 1

    def bounds(scale):
        # exp(n/d), 0 < n/d <= 1/2. Bound each term by rounding outwards.
        lo = hi = term_lo = term_hi = scale
        j = 1
        while True:
            term_lo = term_lo * n // (d * j)
            term_hi = _ceil(term_hi * n, d * j)
            if term_hi <= 1:
                hi += 2 * term_hi  # Include this term and the tail, ratio <= 1/2.
                break
            lo += term_lo
            hi += term_hi
            j += 1
        for _ in range(halvings):
            lo = lo * lo // scale
            hi = _ceil(hi * hi, scale)
        if q < 0:
            return scale * scale // hi, _ceil(scale * scale, lo)
        return lo, hi

    # Allow for growth on squaring. Only the grid test determines acceptance.
    growth = _ceil(3 * q.numerator, 2 * q.denominator) if q > 0 else 0
    return _grid(p, 32 + growth, bounds)


def _log_series(a, b, scale):
    """Bound 2 atanh(a/b) for 0 <= a/b <= 1/3."""
    lo = hi = 0
    power_lo, power_hi = scale * a // b, _ceil(scale * a, b)
    a2, b2 = a * a, b * b
    odd = 1
    while power_hi > 1:
        lo += 2 * power_lo // odd
        hi += _ceil(2 * power_hi, odd)
        power_lo = power_lo * a2 // b2
        power_hi = _ceil(power_hi * a2, b2)
        odd += 2
    # Remaining terms, including the first omitted one, have ratio <= 1/9.
    return lo, hi + _ceil(9 * power_hi, 4 * odd)


def log_bounds(q, p):
    if q == 1:
        return Fraction(0), Fraction(0)
    n, d = q.numerator, q.denominator
    if q < 1:
        n, d = d, n
    e = n.bit_length() - d.bit_length()
    if n < d << e:
        e -= 1
    d <<= e  # Now 1 <= n/d < 2.

    def bounds(scale):
        lo, hi = _log_series(n - d, n + d, scale)
        if e:
            low2, high2 = _log_series(1, 3, scale)
            lo += e * low2
            hi += e * high2
        return (-hi, -lo) if q < 1 else (lo, hi)

    return _grid(p, 32 + e.bit_length(), bounds)
