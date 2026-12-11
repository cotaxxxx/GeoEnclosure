#!/usr/bin/env python3
"""Solver for the coorbital central-configuration check bundle (N=4, 6).

Gap variables g_1..g_{N-1} (g_N = 2*pi - sum), equations F_i, i=2..N.
Interval branch-and-bound with Krawczyk exclusion/certification.
Float64 intervals with outward rounding (nextafter + absolute widening).
Evidence grade: DIAGNOSTIC_ONLY. See PLAN.md / DERIVATION.md.

Usage: python3 -B solver.py --n 6 --outdir runs/n6_solver
Writes ledger.jsonl (one line per box), result.json.
Exit codes: 0 = domain covered, 3 = cap hit (undecided boxes remain).
"""
import argparse, gzip, json, os, sys, time
import numpy as np
from mpmath import iv, mp

PI = np.pi
WIDEN = 1e-13        # absolute widening per interval operation
FWIDEN = 1e-12       # absolute widening for f/f' endpoint values (libm assumption)


def theta_a_enclosure():
    """Enclose theta_a (unique zero of f' in (0,pi)) and fmax = f(theta_a)
    using mpmath.iv bisection. Returns (tha_lo, tha_hi, fmax_ub)."""
    iv.dps = 30
    def fp_iv(x):
        s = iv.sin(x / 2)
        return iv.cos(x) + 1 / (4 * s**3) - 1 / (8 * s)
    lo, hi = iv.mpf("1.8"), iv.mpf("1.9")
    assert fp_iv(lo).a > 0 and fp_iv(hi).b < 0
    for _ in range(80):
        mid = (lo + hi) / 2
        if fp_iv(mid).a > 0:
            lo = mid
        elif fp_iv(mid).b < 0:
            hi = mid
        else:
            break
    tha = iv.mpf([lo.a, hi.b])
    s = iv.sin(tha / 2)
    fmax = iv.sin(tha) - iv.cos(tha / 2) / (4 * s**2)
    return float(tha.a), float(tha.b), float(fmax.b)


THA_LO, THA_HI, FMAX_UB = theta_a_enclosure()


def f_pt(th):
    return np.sin(th) - np.cos(th / 2) / (4 * np.sin(th / 2) ** 2)


def fp_pt(th):
    s = np.sin(th / 2)
    return np.cos(th) + 1 / (4 * s**3) - 1 / (8 * s)


def out(lo, hi, w=WIDEN):
    return np.nextafter(lo, -np.inf) - w, np.nextafter(hi, np.inf) + w


def f_range(dlo, dhi):
    """Range enclosure of f on [dlo,dhi] subset of (0,2pi). Arrays."""
    fa, fb = f_pt(dlo), f_pt(dhi)
    flo = np.minimum(fa, fb) - FWIDEN
    fhi = np.maximum(fa, fb) + FWIDEN
    has_max = (dlo <= THA_HI) & (dhi >= THA_LO)
    has_min = (dlo <= 2 * PI - THA_LO) & (dhi >= 2 * PI - THA_HI)
    fhi = np.where(has_max, np.maximum(fhi, FMAX_UB), fhi)
    flo = np.where(has_min, np.minimum(flo, -FMAX_UB), flo)
    return out(flo, fhi)


def fp_range(dlo, dhi):
    pa, pb = fp_pt(dlo), fp_pt(dhi)
    plo = np.minimum(pa, pb) - FWIDEN
    phi = np.maximum(pa, pb) + FWIDEN
    has_pi = (dlo <= PI) & (dhi >= PI)
    plo = np.where(has_pi, np.minimum(plo, -7.0 / 8.0), plo)
    return out(plo, phi)


def batch_FJ(N, LO, HI):
    """Interval F (B,m,2) and J (B,m,m,2) over feasible part of boxes.
    LO,HI: (B,m) gap-variable boxes. Enclosures valid on box intersect
    {sum <= 2*pi-delta} (see DERIVATION.md 4.1/4.3)."""
    delta = 2 * PI / (3 * N)
    m = N - 1
    B = LO.shape[0]
    glo = np.concatenate([LO, np.maximum(delta, 2 * PI - HI.sum(1, keepdims=True))], axis=1)
    ghi = np.concatenate([HI, np.minimum(2 * PI - (N - 1) * delta,
                                           2 * PI - LO.sum(1, keepdims=True))], axis=1)
    Plo = np.concatenate([np.zeros((B, 1)), np.cumsum(glo, axis=1)], axis=1)
    Phi = np.concatenate([np.zeros((B, 1)), np.cumsum(ghi, axis=1)], axis=1)
    dlo = np.zeros((B, N, N)); dhi = np.zeros((B, N, N))
    for i in range(N):
        for j in range(N):
            if j > i:
                dlo[:, i, j] = Plo[:, j] - Plo[:, i]
                dhi[:, i, j] = np.minimum(Phi[:, j] - Phi[:, i],
                                           2 * PI - (Plo[:, N] - (Plo[:, j] - Plo[:, i])))
            elif j < i:
                dlo[:, i, j] = 2 * PI - (Phi[:, i] - Phi[:, j])
                dhi[:, i, j] = 2 * PI - (Plo[:, i] - Plo[:, j])
    dlo = np.clip(dlo, delta, 2 * PI - delta)
    dhi = np.clip(dhi, delta, 2 * PI - delta)
    dhi = np.maximum(dhi, dlo)
    flo, fhi = f_range(dlo, dhi)
    plo, phi = fp_range(dlo, dhi)
    for i in range(N):
        flo[:, i, i] = 0; fhi[:, i, i] = 0; plo[:, i, i] = 0; phi[:, i, i] = 0
    Flo, Fhi = out(flo[:, 1:].sum(2), fhi[:, 1:].sum(2))
    Fint = np.stack([Flo, Fhi], axis=2)
    dAlo = plo.copy(); dAhi = phi.copy()
    for i in range(N):
        dAlo[:, i, i] = -phi[:, i].sum(1)
        dAhi[:, i, i] = -plo[:, i].sum(1)
    Jint = np.zeros((B, m, m, 2))
    for t in range(m):
        Jint[:, :, t, 0] = dAlo[:, 1:, t + 1:].sum(2)
        Jint[:, :, t, 1] = dAhi[:, 1:, t + 1:].sum(2)
    Jint[:, :, :, 0], Jint[:, :, :, 1] = out(Jint[:, :, :, 0], Jint[:, :, :, 1])
    return Fint, Jint


def point_FJ(N, X):
    m = N - 1
    B = X.shape[0]
    gaps = np.concatenate([X, 2 * PI - X.sum(1, keepdims=True)], axis=1)
    a = np.concatenate([np.zeros((B, 1)), np.cumsum(gaps[:, :-1], axis=1)], axis=1)
    F = np.zeros((B, m)); dA = np.zeros((B, N, N))
    for i in range(N):
        for j in range(N):
            if j == i:
                continue
            d = (a[:, j] - a[:, i]) % (2 * PI)
            if i >= 1:
                F[:, i - 1] += f_pt(d)
            dA[:, i, j] += fp_pt(d)
            dA[:, i, i] -= fp_pt(d)
    J = np.zeros((B, m, m))
    for t in range(m):
        J[:, :, t] = dA[:, 1:, t + 1:].sum(2)
    return F, J


def krawczyk(N, LO, HI):
    """One Krawczyk step on a batch. Returns Klo, Khi, Fint, feasible.

    The centre X is the box midpoint, except for boxes whose midpoint
    violates sum <= 2*pi-delta; only those boxes have their centre moved
    toward LO along the diagonal until the sum condition holds. (Fix
    2026-12-11: previously the move was applied to every box in the batch
    with t=1 for boxes not needing it, putting their centres at the HI
    corner. See FIX_NOTE_2.md.)
    feasible[b] is True iff the centre of box b is feasible (all gaps
    >= delta, sum <= 2*pi-delta, inside the box). Boxes whose centre is
    not feasible must not be excluded or certified from this step."""
    delta = 2 * PI / (3 * N)
    m = N - 1
    Fint, Jint = batch_FJ(N, LO, HI)
    X = (LO + HI) / 2
    over = X.sum(1) > (2 * PI - delta)
    if over.any():
        t = (2 * PI - delta - LO[over].sum(1)) / (HI - LO)[over].sum(1)
        X[over] = LO[over] + t[:, None] * (HI - LO)[over]
    feasible = (np.all(X >= delta, axis=1)
                & (X.sum(1) <= 2 * PI - delta + 1e-12)
                & np.all(X >= LO, axis=1) & np.all(X <= HI, axis=1))
    Fx, Jx = point_FJ(N, X)
    Y = np.linalg.inv(Jx)
    # widen Y and Fx for rounding in point evaluation / inversion
    Ylo, Yhi = out(Y - 1e-12, Y + 1e-12)
    Fxlo, Fxhi = out(Fx - FWIDEN, Fx + FWIDEN)
    def imul(Alo, Ahi, Blo, Bhi):
        prods_lo = np.minimum(np.minimum(Alo * Blo, Alo * Bhi),
                              np.minimum(Ahi * Blo, Ahi * Bhi))
        prods_hi = np.maximum(np.maximum(Alo * Blo, Alo * Bhi),
                              np.maximum(Ahi * Blo, Ahi * Bhi))
        return prods_lo, prods_hi
    # (YJ)[b,i,j] = sum_k Y[b,i,k]*J[b,k,j]; axes (b,i,k,j)
    plo_, phi_ = imul(Ylo[:, :, :, None], Yhi[:, :, :, None],
                      Jint[:, None, :, :, 0], Jint[:, None, :, :, 1])
    YJlo, YJhi = out(plo_.sum(2), phi_.sum(2))
    Alo, Ahi = -YJhi, -YJlo
    for r in range(m):
        Alo[:, r, r] += 1; Ahi[:, r, r] += 1
    # base = X - Y*Fx (interval)
    plo2, phi2 = imul(Ylo, Yhi, Fxlo[:, None, :].repeat(m, axis=1),
                      Fxhi[:, None, :].repeat(m, axis=1))
    base_lo, base_hi = out(X - phi2.sum(2), X - plo2.sum(2))
    dlo, dhi = LO - X, HI - X
    prods = np.stack([Alo * dlo[:, None, :], Alo * dhi[:, None, :],
                      Ahi * dlo[:, None, :], Ahi * dhi[:, None, :]])
    Klo, Khi = out(base_lo + prods.min(0).sum(2), base_hi + prods.max(0).sum(2))
    return Klo, Khi, Fint, feasible


def try_certify_inflated(N, lo, hi):
    """Inflate a single box and test strict Krawczyk inclusion.
    Returns (lo,hi) of certified inflated box or None."""
    delta = 2 * PI / (3 * N)
    c = (lo + hi) / 2
    rad = (hi - lo) / 2
    for _ in range(30):
        rad = rad * 2 + 1e-10
        LO = (c - rad)[None, :]; HI = (c + rad)[None, :]
        if np.any(LO < delta * 0.5):
            pass  # enclosure formulas remain valid; gap bound used only via clamp
        try:
            Klo, Khi, _, feasible = krawczyk(N, LO, HI)
        except np.linalg.LinAlgError:
            return None
        if feasible[0] and np.all(Klo[0] > LO[0]) and np.all(Khi[0] < HI[0]) and Khi[0].sum() < 2 * PI - delta:
            return LO[0].copy(), HI[0].copy()
        if rad.max() > 0.05:
            return None
    return None


def run(N, outdir, cap=2_000_000, depth_max=256):
    os.makedirs(outdir, exist_ok=True)
    delta = 2 * PI / (3 * N)
    m = N - 1
    ledger = gzip.open(os.path.join(outdir, "ledger.jsonl.gz"), "wt", compresslevel=6)
    LO = np.full((1, m), delta); HI = np.full((1, m), 2 * PI - (N - 1) * delta)
    ids = np.array([0]); parents = np.array([-1]); next_id = 1
    decisions = 0; certified = []; depth = 0; t0 = time.time()
    status = "covered"
    while LO.shape[0] > 0:
        if decisions + LO.shape[0] > cap or depth > depth_max:
            status = "cap_hit"
            break
        decisions += LO.shape[0]
        for _ in range(3):
            s_lo = LO.sum(1, keepdims=True)
            HI = np.minimum(HI, 2 * PI - delta - (s_lo - LO))
        alive = ~np.any(HI < LO, axis=1) & (LO.sum(1) <= 2 * PI - delta)
        for idx in np.where(~alive)[0]:
            ledger.write(json.dumps({"id": int(ids[idx]), "parent": int(parents[idx]),
                                     "status": "excluded_constraint",
                                     "lo": LO[idx].tolist(), "hi": HI[idx].tolist()}) + "\n")
        LO, HI, ids, parents = LO[alive], HI[alive], ids[alive], parents[alive]
        if LO.shape[0] == 0:
            break
        cert = np.zeros(LO.shape[0], bool)
        excl = np.zeros(LO.shape[0], bool)
        blocked = np.zeros(LO.shape[0], bool)  # centre infeasible: bisect, no Krawczyk use
        for _ in range(10):
            active = ~cert & ~excl & ~blocked
            if not active.any():
                break
            Klo, Khi, Fint, feasible = krawczyk(N, LO[active], HI[active])
            act_idx = np.where(active)[0]
            # F-interval exclusion does not depend on the centre;
            # Krawczyk exclusion/certification/contraction require a
            # feasible centre (FIX_NOTE_2.md).
            f_excl = np.any((Fint[:, :, 0] > 0) | (Fint[:, :, 1] < 0), axis=1)
            k_excl = np.any(Khi < LO[active], axis=1) | np.any(Klo > HI[active], axis=1)
            new_excl = f_excl | (k_excl & feasible)
            excl[act_idx[new_excl]] = True
            blocked[act_idx[~feasible & ~new_excl]] = True
            keep = ~new_excl & feasible
            if not keep.any():
                break
            kidx = act_idx[keep]
            Klo_k, Khi_k = Klo[keep], Khi[keep]
            strict = (np.all(Klo_k > LO[kidx], axis=1) & np.all(Khi_k < HI[kidx], axis=1)
                      & (Khi_k.sum(1) < 2 * PI - delta))
            cert[kidx[strict]] = True
            nLO = np.maximum(LO[kidx], Klo_k); nHI = np.minimum(HI[kidx], Khi_k)
            shrink = np.max((nHI - nLO) / np.maximum(HI[kidx] - LO[kidx], 1e-300), axis=1)
            LO[kidx], HI[kidx] = nLO, nHI
            if np.all(shrink > 0.95):
                break
        # boxes that are tiny or non-strictly contained: try inflation certify
        rest = ~cert & ~excl
        if rest.any():
            width = (HI - LO).max(1)
            for idx in np.where(rest & (width < 1e-9))[0]:
                got = try_certify_inflated(N, LO[idx], HI[idx])
                if got is not None:
                    LO[idx], HI[idx] = got
                    cert[idx] = True
        for idx in np.where(excl)[0]:
            ledger.write(json.dumps({"id": int(ids[idx]), "parent": int(parents[idx]),
                                     "status": "excluded",
                                     "lo": LO[idx].tolist(), "hi": HI[idx].tolist()}) + "\n")
        for idx in np.where(cert)[0]:
            certified.append((LO[idx].copy(), HI[idx].copy()))
            ledger.write(json.dumps({"id": int(ids[idx]), "parent": int(parents[idx]),
                                     "status": "certified",
                                     "lo": LO[idx].tolist(), "hi": HI[idx].tolist()}) + "\n")
        ledger.flush()
        rest = ~cert & ~excl
        LO, HI, ids, parents = LO[rest], HI[rest], ids[rest], parents[rest]
        if LO.shape[0] == 0:
            break
        width = HI - LO
        k = np.argmax(width, axis=1)
        mid = (LO[np.arange(LO.shape[0]), k] + HI[np.arange(LO.shape[0]), k]) / 2
        for idx in range(LO.shape[0]):
            ledger.write(json.dumps({"id": int(ids[idx]), "parent": int(parents[idx]),
                                     "status": "bisected",
                                     "lo": LO[idx].tolist(), "hi": HI[idx].tolist()}) + "\n")
        ledger.flush()
        LO1, HI1 = LO.copy(), HI.copy(); HI1[np.arange(LO.shape[0]), k] = mid
        LO2, HI2 = LO.copy(), HI.copy(); LO2[np.arange(LO.shape[0]), k] = mid
        child_ids = np.arange(next_id, next_id + 2 * LO.shape[0])
        next_id += 2 * LO.shape[0]
        parents = np.concatenate([ids, ids])
        ids = child_ids
        LO = np.concatenate([LO1, LO2]); HI = np.concatenate([HI1, HI2])
        depth += 1
    undecided_count = 0
    undecided_volume_fraction = 0.0
    if status == "cap_hit":
        root_width = 2 * PI - N * delta
        undecided_volume_fraction = float(np.sum(np.prod(np.maximum(HI - LO, 0.0), axis=1)) / root_width ** m)
        undecided_count = int(LO.shape[0])
        with gzip.open(os.path.join(outdir, "undecided.jsonl.gz"), "wt", compresslevel=6) as uf:
            for idx in range(LO.shape[0]):
                uf.write(json.dumps({"lo": LO[idx].tolist(), "hi": HI[idx].tolist()}) + "\n")
        for idx in range(LO.shape[0]):
            ledger.write(json.dumps({"id": int(ids[idx]), "parent": int(parents[idx]),
                                     "status": "undecided",
                                     "lo": LO[idx].tolist(), "hi": HI[idx].tolist()}) + "\n")
    ledger.close()
    result = {"N": N, "status": status, "decisions": decisions, "depth": depth,
              "certified_boxes": [{"lo": lo.tolist(), "hi": hi.tolist()} for lo, hi in certified],
              "undecided_count": undecided_count,
              "undecided_volume_fraction": undecided_volume_fraction,
              "theta_a_enclosure": [THA_LO, THA_HI], "fmax_ub": FMAX_UB,
              "seconds": time.time() - t0, "evidence_grade": "DIAGNOSTIC_ONLY"}
    with open(os.path.join(outdir, "result.json"), "w") as fh:
        json.dump(result, fh, indent=1)
    print(f"solver N={N} status={status} decisions={decisions} "
          f"certified={len(certified)} undecided={undecided_count} "
          f"depth={depth} seconds={result['seconds']:.1f}")
    return 0 if status == "covered" else 3


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--cap", type=int, default=2_000_000)
    args = ap.parse_args()
    sys.exit(run(args.n, args.outdir, cap=args.cap))
