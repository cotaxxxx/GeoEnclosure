#!/usr/bin/env python3
"""Regression test for the solver Krawczyk centre bug (FIX_NOTE_2.md).

The audit found that solver.py discarded, at depth 7, the box
  g1,g2 in [delta, 4*delta], g3,g4,g5 in [delta, 7*delta]   (delta=pi/9)
which contains the regular hexagon (all gaps pi/3), because when any box
in a batch needed its centre moved for feasibility, every box's centre
was moved to its HI corner.

This test puts that box in a batch together with a box whose midpoint
violates sum <= 2*pi-delta (so the adjustment path is taken) and checks
that the hexagon box is neither F-excluded nor Krawczyk-excluded, and
that its centre is feasible.
"""
import sys
import numpy as np
import solver

PI = np.pi
N = 6
delta = 2 * PI / (3 * N)

# hexagon box from the audit
lo_hex = np.array([delta, delta, delta, delta, delta])
hi_hex = np.array([4 * delta, 4 * delta, 7 * delta, 7 * delta, 7 * delta])
assert np.all(lo_hex <= PI / 3) and np.all(PI / 3 <= hi_hex)

# a box whose midpoint sum exceeds 2*pi-delta (adjustment path)
lo_big = np.full(5, delta)
hi_big = np.full(5, 2 * PI - 5 * delta)

LO = np.stack([lo_hex, lo_big])
HI = np.stack([hi_hex, hi_big])
Klo, Khi, Fint, feasible = solver.krawczyk(N, LO, HI)

f_excl = bool(np.any((Fint[0, :, 0] > 0) | (Fint[0, :, 1] < 0)))
k_excl = bool(np.any(Khi[0] < LO[0]) or np.any(Klo[0] > HI[0]))
print("hexagon box: feasible centre:", bool(feasible[0]),
      "F-excluded:", f_excl, "Krawczyk-excluded:", k_excl)
ok = bool(feasible[0]) and not f_excl and not k_excl
print("REGRESSION", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
