#!/usr/bin/env python3
"""Entrance check: regular N-gon (paper-known solution) residual and
Jacobian determinant in gap variables, and the theta_a bracket
f'(1.88) > 0 > f'(1.90) by interval arithmetic.  No candidate table."""
import argparse, sys
import numpy as np
from mpmath import mp, iv, mpf
from identify import FJ_gaps
mp.dps = 50

def fp_iv(x):
    s = iv.sin(x / 2)
    return iv.cos(x) * (1 - 1 / (8 * abs(s) ** 3)) + \
        iv.sin(x) * (3 * iv.cos(x / 2) / (16 * abs(s) ** 3 * s))

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, required=True)
    N = ap.parse_args().n
    g = np.full(N, 2 * np.pi / N)
    F, J = FJ_gaps(N, g)
    resid = float(np.max(np.abs(F))); det = float(abs(np.linalg.det(J)))
    lo_ok = fp_iv(iv.mpf("1.88")).a > 0
    hi_ok = fp_iv(iv.mpf("1.90")).b < 0
    print(f"regular {N}-gon max|F|={resid:.3e} |det DF|={det:.6e}")
    print(f"theta_a bracket: f'(1.88)>0: {lo_ok}, f'(1.90)<0: {hi_ok}")
    ok = resid < 1e-12 and det > 1e-3 and lo_ok and hi_ok
    print("ENTRANCE", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)
