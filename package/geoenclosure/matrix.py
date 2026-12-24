"""Positive definiteness of interval symmetric matrices (added in 1.1.0, fix log 40).

definite(H, S) encloses T = S^T M S, in exact rational arithmetic, for every real
symmetric matrix M with entries in H. If every diagonal lower bound of T exceeds the
sum of the largest magnitudes of the other entries in its row, then T is strictly
diagonally dominant with a positive diagonal, hence positive definite. So is M: if
Sx = 0 then x^T T x = 0, which forces x = 0, so S is invertible and
x^T M x = (S^-1 x)^T T (S^-1 x) > 0 for x != 0. Nothing about S has to be checked.
"""

from dataclasses import dataclass
from fractions import Fraction
from math import isqrt

from ._core import exact_fraction, integer, normalize_fraction_fields, require, sequence, typed
from .enclose import Interval, _significant, fraction

__all__ = ["Definite", "definite", "suggest", "SIZE_MAX"]

SIZE_MAX = 32


@dataclass(frozen=True)
class Definite:
    """The outcome of definite(). bool(result) is result.positive.

    positive is True when every symmetric matrix in H was shown positive definite.
    False means that this S did not show it, not that some matrix is not positive
    definite: try suggest(H), narrower entries or a smaller box."""

    margin: Fraction

    def __post_init__(self):
        typed(self.margin, Fraction, "margin")
        normalize_fraction_fields(self, "margin")

    @property
    def positive(self):
        return self.margin > 0

    def __bool__(self):
        return self.positive


def _square(values, name, size=None):
    rows = [sequence(row, name) for row in sequence(values, name, size)]
    n = len(rows)
    require(1 <= n <= SIZE_MAX, f"{name}: expected 1 to {SIZE_MAX} rows")
    for row in rows:
        require(len(row) == n, f"{name}: expected a square matrix")
    return rows


def _entries(H):
    """Exact endpoint pairs of a symmetric interval matrix."""
    rows = _square(H, "H")
    backend = typed(rows[0][0], Interval, "H").backend
    for row in rows:
        for x in row:
            require(typed(x, Interval, "H").backend == backend, "mixed backends")
    B = [[tuple(map(fraction, x.bounds())) for x in row] for row in rows]
    for i, row in enumerate(B):
        for j in range(i):
            require(row[j] == B[j][i], f"H is not symmetric at ({i}, {j})")
    return B


def _scaled(c, bounds):
    """c times an interval, for an exact rational c."""
    lo, hi = c * bounds[0], c * bounds[1]
    return (lo, hi) if c >= 0 else (hi, lo)


def definite(H, S=None):
    """Try to show that every real symmetric matrix with entries in H is positive definite.

    H is an n by n sequence of Intervals of one backend, equal to its transpose
    (1 <= n <= 32). S is an n by n matrix of exact rationals, the identity if omitted;
    any S is sound, and one with S^T M S near the identity works best (see suggest)."""
    B = _entries(H)
    n = len(B)
    if S is None:
        S = [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
    else:
        S = [[exact_fraction(fraction(v)) for v in row] for row in _square(S, "S", n)]

    def entry(i, j):
        # M is symmetric, so each entry M_kl with k < l occurs once, with both of its
        # coefficients added: the same unknown is never varied twice.
        lo = hi = Fraction(0)
        for k in range(n):
            for m in range(k, n):
                c = S[k][i] * S[m][j]
                if k < m:
                    c += S[m][i] * S[k][j]
                if c:
                    a, b = _scaled(c, B[k][m])
                    lo += a
                    hi += b
        return lo, hi

    low = [None] * n
    others = [Fraction(0)] * n
    for i in range(n):
        low[i] = entry(i, i)[0]
        for j in range(i):
            size = max(map(abs, entry(i, j)))  # T is symmetric as well
            others[i] += size
            others[j] += size
    return Definite(min(a - b for a, b in zip(low, others)))


def _root(x, bits):
    """A rational near the square root of x > 0, to about `bits` significant bits."""
    a, b = x.numerator, x.denominator
    shift = 2 * bits + b.bit_length() - a.bit_length()
    shift += shift & 1
    square = (a << shift) // b if shift >= 0 else a // (b << -shift)
    r = isqrt(square)
    half = shift // 2
    return Fraction(r, 1 << half) if half >= 0 else Fraction(r << -half)


def suggest(H, bits=64):
    """An upper triangular S for definite(H, S), or None.

    From the midpoints C of H, rounded to `bits` significant bits, take C = L D L^T and
    S = L^-T D^(-1/2), so that S^T C S is near the identity. Intermediate values are
    rounded. None when a pivot is not positive. No claim rests on this function:
    definite() checks whatever S it is given."""
    B = _entries(H)
    integer(bits, "bits", 1)
    n, work_bits = len(B), bits + 64

    def near(x, size=work_bits):
        return _significant(x, size, "down")

    C = [[near((a + b) / 2, bits) for a, b in row] for row in B]
    L = [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
    D = []
    for i in range(n):
        for j in range(i):
            rest = sum((L[i][k] * L[j][k] * D[k] for k in range(j)), Fraction(0))
            L[i][j] = near((C[i][j] - rest) / D[j])
        pivot = near(C[i][i] - sum((L[i][k] ** 2 * D[k] for k in range(i)), Fraction(0)))
        if pivot <= 0:
            return None
        D.append(pivot)
    scale = [_root(1 / d, bits) for d in D]
    S = [[Fraction(0)] * n for _ in range(n)]
    for c in range(n):  # solve L^T X = I column by column, then scale the columns
        X = [Fraction(0)] * n
        for i in range(c, -1, -1):
            X[i] = near(int(i == c) - sum((L[k][i] * X[k] for k in range(i + 1, c + 1)),
                                          Fraction(0)))
        for i in range(c + 1):
            S[i][c] = near(X[i] * scale[c])
    return tuple(map(tuple, S))
