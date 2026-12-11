"""Fixed-point external enclosures; transcendental operations use mpmath interval endpoints."""
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
import json
from mpmath import iv, libmp

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT / "PLAN_INPUTS.json").read_text())
S = CFG["scale_multiplier"] * (1 << CFG["scale_bits"])
GAP = int(Fraction(CFG["gap_turns"]) * S)
ZERO = (0, 0)


def tick(q):
    return round(Fraction(q) * S)


def add(a, b):
    return a[0] + b[0], a[1] + b[1]


def sub(a, b):
    return a[0] - b[1], a[1] - b[0]


def times(n, a):
    return (n*a[0], n*a[1]) if n >= 0 else (n*a[1], n*a[0])


def mul(a, b):
    v = (a[0]*b[0], a[0]*b[1], a[1]*b[0], a[1]*b[1])
    return min(v)//S, -(-max(v)//S)


def exact(n):
    return n, n


def outward(y):
    lo, hi = (y*S)._mpi_
    return libmp.to_int(lo, libmp.round_floor), libmp.to_int(hi, libmp.round_ceiling)


@lru_cache(maxsize=65536)
def at(x, digits):
    if not 0 < x < S:
        raise ValueError("singular chord argument")
    if 2*x > S:
        f, h = at(S-x, digits)
        return times(-1, f), h
    iv.dps = digits
    u = iv.pi * (iv.mpf(x)/S)
    sn, cs = iv.sin(u), iv.cos(u)
    f = iv.sin(2*u)*(1 - 1/(8*sn**3))
    h = 2*iv.pi*(iv.cos(2*u) + (1+cs**2)/(8*sn**3))
    return (ZERO if 2*x == S else outward(f)), outward(h)


@lru_cache(maxsize=65536)
def chord(lo, hi, digits):
    if not lo <= hi:
        raise ValueError("empty chord")
    f0, h0 = at(lo, digits)
    if lo == hi:
        return f0, h0
    f1, h1 = at(hi, digits)
    low = at(S//2, digits)[1][0] if lo <= S//2 <= hi else min(h0[0], h1[0])
    h = low, max(h0[1], h1[1])
    if h[0] >= 0 or h[1] <= 0:
        return (min(f0[0],f1[0]), max(f0[1],f1[1])), h
    left = add(f0, mul(h, (0, hi-lo)))
    right = add(f1, mul(h, (lo-hi, 0)))
    return (max(left[0],right[0]), min(left[1],right[1])), h

