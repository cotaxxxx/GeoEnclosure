"""Exact polynomial work for the two signed charts. Coefficients in ascending order."""

from fractions import Fraction as Q
from math import comb, factorial


def add(*terms):
    out = [0] * max(map(len, terms))
    for term in terms:
        for j, value in enumerate(term):
            out[j] += value
    return out


def mul(*terms):
    out = [1]
    for term in terms:
        nxt = [0] * (len(out) + len(term) - 1)
        for j, value in enumerate(out):
            for i, coeff in enumerate(term):
                nxt[i + j] += value * coeff
        out = nxt
    return out


def equation(v, D, k, chart):
    """Numerator after substituting z=Z/J, w=W/J in the compatibility equation."""
    Z, W, J = [chart, 0, -chart], [0, 2], [1, 0, 1]
    if k == 0:  # remove 6 w^2, nonzero on the open charts
        return add(mul([2*v], J), mul([D-6], Z))
    a = add(mul([2*v], W), mul([-k], J))
    b = add(mul([6], W), mul([k], Z))
    c = add(mul([6-D], W), mul([k], Z))
    return add(mul(a, b, J), mul([-6], Z, W, c))


def bernstein(poly, direction):
    # Coefficients on [0,1] of f(direction*x), scaled by a common positive integer.
    n = len(poly) - 1
    scaled = [int(Q(a) * 4096) * direction**i * (factorial(n) // comb(n, i))
              for i, a in enumerate(poly)]
    if any((Q(a) * 4096).denominator != 1 for a in poly):
        raise ArithmeticError("unexpected polynomial denominator")
    return tuple(sum(scaled[i]*comb(j, i) for i in range(j+1)) for j in range(n+1))


def bisect(coeff):
    # de Casteljau at 1/2. Both children scaled uniformly by 2^degree.
    left, right = [], []
    row = coeff
    while row:
        left.append(row[0] << (len(row)-1))
        right.append(row[-1] << (len(row)-1))
        row = [a+b for a, b in zip(row, row[1:])]
    return tuple(left), tuple(reversed(right))


def isolate(poly, direction, depth, tick):
    """Cover each distinct root of f(direction*x) in 0<x<1 once, or return None."""
    start = bernstein(poly, direction)
    if not any(start) or start[0] == 0 or start[-1] == 0:
        return None
    stack = [(0, 0, start)]
    roots = []
    while stack:
        tick()
        j, d, coeff = stack.pop()
        signs = [a > 0 for a in coeff if a]
        changes = sum(a != b for a, b in zip(signs, signs[1:]))
        if not changes:
            continue
        if d == depth:
            if changes != 1:
                return None
            lo, hi = Q(j, 1 << d), Q(j+1, 1 << d)
            roots.append((lo, hi) if direction > 0 else (-hi, -lo))
            continue
        left, right = bisect(coeff)
        if left[-1] == 0:  # the two open children both omit this root
            r = Q(direction*(2*j+1), 1 << (d+1))
            roots.append((r, r))
        stack.append((2*j+1, d+1, right))
        stack.append((2*j, d+1, left))
    return roots
