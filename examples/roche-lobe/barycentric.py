"""Producer mathematics: polynomial Bernstein bounds and barycentric stationarity."""
from fractions import Fraction as Q
from math import comb
from protocol import CFG, pack

# Coefficients in ascending powers of the mass, derived in DERIVATION.md.
POLYS = ((Q(23, 2), -13), (148, -328, 63, 18, -9), (Q(3, 2),))


def bernstein(poly, l, h):
    n = len(poly) - 1
    powers = [sum(poly[k]*comb(k,j)*l**(k-j)*(h-l)**j for k in range(j,n+1))
              for j in range(n+1)]
    return [sum(powers[j]*Q(comb(i,j), comb(n,j)) for j in range(i+1)) for i in range(n+1)]


def boxes(l, h):
    coefficients = [bernstein(poly, l, h) for poly in POLYS]
    return [(min(row), max(row)) for row in coefficients]


def squared(l, h):
    return (0 if l <= 0 <= h else min(l*l, h*h), max(l*l, h*h))


def point(m):
    w = 1 - m
    roots, values = [], []
    for l, h in ((-m, w), (w, Q(2)), (Q(-2), -m)):
        for _ in range(CFG["steps"]["solver"]):
            x = (l+h)/2
            u, v = x+m, x-w
            force = x - w*u/abs(u)**3 - m*v/abs(v)**3
            if force == 0:
                l = h = x
                break
            if force < 0:
                l = x
            else:
                h = x
        roots.append(pack((l,h)))
        lo, hi = squared(l,h)
        for mass, body in ((w,-m),(m,w)):
            dl, dh = sorted((abs(l-body), abs(h-body)))
            lo += 2*mass/dh
            hi += 2*mass/dl
        values.append(pack((lo,hi)))
    triangle = pack((3-m*w,3-m*w))
    return {"variable":"barycentric x", "roots":roots, "C":values+[triangle, triangle]}
