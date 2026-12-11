#!/usr/bin/env python3
"""Entrance check (PLAN.md section 5): fixed points, once.

Evaluates max|F_i| and |det DF| at the candidate representatives for
N=7 (including the regular heptagon) (mpmath dps=50), and f'(1.88)>0>f'(1.90) by mpmath.iv.
Pass: every candidate max|F_i| < 1e-10 and |det DF| > 1e-3.
"""
import json, os, sys
from mpmath import iv, mp, mpf, matrix

mp.dps = 50
iv.dps = 30


def f_pt(th):
    return mp.sin(th) - mp.cos(th / 2) / (4 * mp.sin(th / 2) ** 2)


def fp_pt(th):
    s = mp.sin(th / 2)
    return mp.cos(th) + 1 / (4 * s**3) - 1 / (8 * s)


def check_candidate(N, gaps):
    a = [mpf(0)]
    for g in gaps[:-1]:
        a.append(a[-1] + g)
    m = N - 1
    F = []
    J = matrix(m, m)
    for i in range(1, N):
        s = mpf(0)
        for j in range(N):
            if j == i:
                continue
            d = (a[j] - a[i]) % (2 * mp.pi)
            s += f_pt(d)
            if j >= 1:
                J[i - 1, j - 1] += fp_pt(d)
            J[i - 1, i - 1] -= fp_pt(d)
        F.append(s)
    return max(abs(x) for x in F), abs(mp.det(J))


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    inputs = json.load(open(os.path.join(here, "PLAN_INPUTS.json")))
    ok = True
    for N in (7,):
        for cand in inputs["candidates_rad"][str(N)]:
            gaps = [mpf(x) for x in cand["gaps"]]
            resid, det = check_candidate(N, gaps)
            passed = resid < mpf("1e-10") and det > mpf("1e-3")
            ok = ok and passed
            print(f"N={N} {cand['label']}: max|F|={mp.nstr(resid, 3)} "
                  f"|det DF|={mp.nstr(det, 6)} {'PASS' if passed else 'FAIL'}")
    def fp_iv(x):
        s = iv.sin(x / 2)
        return iv.cos(x) + 1 / (4 * s**3) - 1 / (8 * s)
    lo_ok = fp_iv(iv.mpf("1.88")).a > 0
    hi_ok = fp_iv(iv.mpf("1.90")).b < 0
    print(f"theta_a bracket: f'(1.88)>0: {lo_ok}, f'(1.90)<0: {hi_ok}")
    ok = ok and lo_ok and hi_ok
    print("ENTRANCE", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
