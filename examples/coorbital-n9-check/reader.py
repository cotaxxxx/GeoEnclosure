#!/usr/bin/env python3
"""Reader for the coorbital central-configuration check bundle (N=4, 6).

Independent of solver.py: angle variables alpha_2..alpha_N (alpha_1=0),
equations F_i for i=1..N-1, bisection by Jacobian contribution score,
float64 intervals with outward rounding and larger widening than solver.
Does not read any solver output; bisects the whole domain itself.
Evidence grade: DIAGNOSTIC_ONLY. See PLAN.md / DERIVATION.md.

Usage: python3 -B reader.py --n 6 --outdir runs/n6_reader
Writes ledger.jsonl, result.json. Exit 0 = covered, 3 = cap hit.
"""
import argparse, gzip, json, os, sys, time
import numpy as np
from mpmath import iv

PI = np.pi
WIDEN = 1e-11
FWIDEN = 1e-11


def theta_a_enclosure():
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
    fa, fb = f_pt(dlo), f_pt(dhi)
    flo = np.minimum(fa, fb) - FWIDEN
    fhi = np.maximum(fa, fb) + FWIDEN
    fhi = np.where((dlo <= THA_HI) & (dhi >= THA_LO), np.maximum(fhi, FMAX_UB), fhi)
    flo = np.where((dlo <= 2 * PI - THA_LO) & (dhi >= 2 * PI - THA_HI),
                   np.minimum(flo, -FMAX_UB), flo)
    return out(flo, fhi)


def fp_range(dlo, dhi):
    pa, pb = fp_pt(dlo), fp_pt(dhi)
    plo = np.minimum(pa, pb) - FWIDEN
    phi = np.maximum(pa, pb) + FWIDEN
    plo = np.where((dlo <= PI) & (dhi >= PI), np.minimum(plo, -7.0 / 8.0), plo)
    return out(plo, phi)


def batch_FJ(N, LO, HI):
    """Interval F (B,m,2), J (B,m,m,2); equations i=1..N-1 (0-indexed
    satellites 0..N-2), variables alpha_2..alpha_N."""
    delta = 2 * PI / (3 * N)
    m = N - 1
    B = LO.shape[0]
    alo = np.concatenate([np.zeros((B, 1)), LO], axis=1)
    ahi = np.concatenate([np.zeros((B, 1)), HI], axis=1)
    dlo = np.zeros((B, N, N)); dhi = np.zeros((B, N, N))
    for i in range(N):
        for j in range(N):
            if j > i:
                dlo[:, i, j] = np.maximum(alo[:, j] - ahi[:, i], (j - i) * delta)
                dhi[:, i, j] = np.minimum(ahi[:, j] - alo[:, i],
                                           2 * PI - (N - (j - i)) * delta)
            elif j < i:
                dlo[:, i, j] = np.maximum(2 * PI - (ahi[:, i] - alo[:, j]),
                                           (N - (i - j)) * delta)
                dhi[:, i, j] = np.minimum(2 * PI - (alo[:, i] - ahi[:, j]),
                                           2 * PI - (i - j) * delta)
    dlo = np.clip(dlo, delta, 2 * PI - delta)
    dhi = np.clip(dhi, delta, 2 * PI - delta)
    dhi = np.maximum(dhi, dlo)
    flo, fhi = f_range(dlo, dhi)
    plo, phi = fp_range(dlo, dhi)
    for i in range(N):
        flo[:, i, i] = 0; fhi[:, i, i] = 0; plo[:, i, i] = 0; phi[:, i, i] = 0
    rows = list(range(m))  # satellites 0..N-2
    Flo, Fhi = out(flo[:, rows].sum(2), fhi[:, rows].sum(2))
    Fint = np.stack([Flo, Fhi], axis=2)
    Jlo = np.zeros((B, m, m)); Jhi = np.zeros((B, m, m))
    for ri, i in enumerate(rows):
        for k in range(1, N):
            if k != i:
                Jlo[:, ri, k - 1] = plo[:, i, k]
                Jhi[:, ri, k - 1] = phi[:, i, k]
        if i >= 1:
            Jlo[:, ri, i - 1] = -phi[:, i].sum(1)
            Jhi[:, ri, i - 1] = -plo[:, i].sum(1)
    Jlo, Jhi = out(Jlo, Jhi)
    return Fint, np.stack([Jlo, Jhi], axis=3)


def point_FJ(N, X):
    m = N - 1
    B = X.shape[0]
    a = np.concatenate([np.zeros((B, 1)), X], axis=1)
    F = np.zeros((B, m)); J = np.zeros((B, m, m))
    for ri, i in enumerate(range(m)):
        for j in range(N):
            if j == i:
                continue
            d = (a[:, j] - a[:, i]) % (2 * PI)
            F[:, ri] += f_pt(d)
            if j >= 1:
                J[:, ri, j - 1] += fp_pt(d)
            if i >= 1:
                J[:, ri, i - 1] -= fp_pt(d)
    return F, J


def krawczyk(N, LO, HI):
    m = N - 1
    Fint, Jint = batch_FJ(N, LO, HI)
    X = (LO + HI) / 2
    Fx, Jx = point_FJ(N, X)
    Y = np.linalg.inv(Jx)
    Ylo, Yhi = out(Y - 1e-11, Y + 1e-11)
    Fxlo, Fxhi = out(Fx - FWIDEN, Fx + FWIDEN)

    def imul(Alo, Ahi, Blo, Bhi):
        plo = np.minimum(np.minimum(Alo * Blo, Alo * Bhi),
                         np.minimum(Ahi * Blo, Ahi * Bhi))
        phi = np.maximum(np.maximum(Alo * Blo, Alo * Bhi),
                         np.maximum(Ahi * Blo, Ahi * Bhi))
        return plo, phi

    plo_, phi_ = imul(Ylo[:, :, :, None], Yhi[:, :, :, None],
                      Jint[:, None, :, :, 0], Jint[:, None, :, :, 1])
    YJlo, YJhi = out(plo_.sum(2), phi_.sum(2))
    Alo, Ahi = -YJhi, -YJlo
    for r in range(m):
        Alo[:, r, r] += 1; Ahi[:, r, r] += 1
    plo2, phi2 = imul(Ylo, Yhi, Fxlo[:, None, :].repeat(m, axis=1),
                      Fxhi[:, None, :].repeat(m, axis=1))
    base_lo, base_hi = out(X - phi2.sum(2), X - plo2.sum(2))
    dlo, dhi = LO - X, HI - X
    prods = np.stack([Alo * dlo[:, None, :], Alo * dhi[:, None, :],
                      Ahi * dlo[:, None, :], Ahi * dhi[:, None, :]])
    Klo, Khi = out(base_lo + prods.min(0).sum(2), base_hi + prods.max(0).sum(2))
    return Klo, Khi, Fint, Jint


def try_certify_inflated(N, lo, hi):
    delta = 2 * PI / (3 * N)
    c = (lo + hi) / 2
    rad = (hi - lo) / 2
    for _ in range(30):
        rad = rad * 2 + 1e-10
        LO = (c - rad)[None, :]; HI = (c + rad)[None, :]
        try:
            Klo, Khi, _, _ = krawczyk(N, LO, HI)
        except np.linalg.LinAlgError:
            return None
        if np.all(Klo[0] > LO[0]) and np.all(Khi[0] < HI[0]):
            ok = Klo[0][0] > delta and Khi[0][-1] < 2 * PI - delta
            ok = ok and all(Klo[0][k + 1] - Khi[0][k] > delta
                            for k in range(len(lo) - 1))
            if ok:
                return LO[0].copy(), HI[0].copy()
        if rad.max() > 0.05:
            return None
    return None


def run(N, outdir, cap=2_000_000, depth_max=256):
    os.makedirs(outdir, exist_ok=True)
    delta = 2 * PI / (3 * N)
    m = N - 1
    ledger = gzip.open(os.path.join(outdir, "ledger.jsonl.gz"), "wt", compresslevel=6)
    LO = np.array([[k * delta for k in range(1, N)]])
    HI = np.array([[2 * PI - (N - k) * delta for k in range(1, N)]])
    ids = np.array([0]); parents = np.array([-1]); next_id = 1
    decisions = 0; certified = []; depth = 0; t0 = time.time()
    status = "covered"
    while LO.shape[0] > 0:
        if decisions + LO.shape[0] > cap or depth > depth_max:
            status = "cap_hit"
            break
        decisions += LO.shape[0]
        for _ in range(3):
            LO[:, 0] = np.maximum(LO[:, 0], delta)
            for k in range(1, m):
                LO[:, k] = np.maximum(LO[:, k], LO[:, k - 1] + delta)
            HI[:, -1] = np.minimum(HI[:, -1], 2 * PI - delta)
            for k in range(m - 2, -1, -1):
                HI[:, k] = np.minimum(HI[:, k], HI[:, k + 1] - delta)
        alive = ~np.any(HI < LO, axis=1)
        for idx in np.where(~alive)[0]:
            ledger.write(json.dumps({"id": int(ids[idx]), "parent": int(parents[idx]),
                                     "status": "excluded_constraint",
                                     "lo": LO[idx].tolist(), "hi": HI[idx].tolist()}) + "\n")
        LO, HI, ids, parents = LO[alive], HI[alive], ids[alive], parents[alive]
        if LO.shape[0] == 0:
            break
        cert = np.zeros(LO.shape[0], bool)
        excl = np.zeros(LO.shape[0], bool)
        Jint = None
        for _ in range(6):
            active = ~cert & ~excl
            if not active.any():
                break
            Klo, Khi, Fint, Jint = krawczyk(N, LO[active], HI[active])
            act_idx = np.where(active)[0]
            f_excl = np.any((Fint[:, :, 0] > 0) | (Fint[:, :, 1] < 0), axis=1)
            k_excl = np.any(Khi < LO[active], axis=1) | np.any(Klo > HI[active], axis=1)
            new_excl = f_excl | k_excl
            excl[act_idx[new_excl]] = True
            keep = ~new_excl
            if not keep.any():
                break
            kidx = act_idx[keep]
            Klo_k, Khi_k = Klo[keep], Khi[keep]
            strict = np.all(Klo_k > LO[kidx], axis=1) & np.all(Khi_k < HI[kidx], axis=1)
            # strict gap feasibility of K image
            gap_ok = (Klo_k[:, 0] > delta) & (Khi_k[:, -1] < 2 * PI - delta)
            for k in range(m - 1):
                gap_ok &= (Klo_k[:, k + 1] - Khi_k[:, k] > delta)
            cert[kidx[strict & gap_ok]] = True
            nLO = np.maximum(LO[kidx], Klo_k); nHI = np.minimum(HI[kidx], Khi_k)
            shrink = np.max((nHI - nLO) / np.maximum(HI[kidx] - LO[kidx], 1e-300), axis=1)
            LO[kidx], HI[kidx] = nLO, nHI
            if np.all(shrink > 0.95):
                break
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
        # bisect component maximising Jacobian contribution score
        _, Jint = batch_FJ(N, LO, HI)
        scores = (Jint[:, :, :, 1] - Jint[:, :, :, 0]).sum(1) * (HI - LO)
        k = np.argmax(scores, axis=1)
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
              "certified_boxes": [{"lo": lo.tolist(), "hi": hi.tolist()}
                                  for lo, hi in certified],
              "undecided_count": undecided_count,
              "undecided_volume_fraction": undecided_volume_fraction,
              "theta_a_enclosure": [THA_LO, THA_HI], "fmax_ub": FMAX_UB,
              "seconds": time.time() - t0, "evidence_grade": "DIAGNOSTIC_ONLY"}
    with open(os.path.join(outdir, "result.json"), "w") as fh:
        json.dump(result, fh, indent=1)
    print(f"reader N={N} status={status} decisions={decisions} "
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
