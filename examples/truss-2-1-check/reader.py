#!/usr/bin/env python3
"""Experiment 2-1 check bundle, implementation 2 (reader).

Scaled coordinates (u, v) = (2x, y/2), bisection by inverse-Jacobian
contribution. Boxes are 4:1 in (x, y) aspect. (A 45-degree rotation was
tried first and abandoned at the artificial-test stage: it mixes the
stiff and soft directions and the load-cell anisotropy destroys the
Krawczyk enclosure. See PLAN.md.)
Certification by parametric Krawczyk with box inflation, including the
near-support H form. See PLAN.md (preregistration).
Deterministic; no randomness. Conclusion wording: diagnostic only.
Written independently of solver.py (no shared module)."""
import argparse
import json
import math
import sys
import time
from collections import deque

import numpy as np

L0 = math.sqrt(26.0) / 5.0
L0_LO = math.nextafter(L0, -math.inf)
L0_HI = math.nextafter(L0, math.inf)
SUPPORTS = (-1.0, 1.0)
# supports in (u, v) = (2x, y/2): A=(-1,0) -> (-2,0), B=(1,0) -> (2,0)
SUPPORTS_UV = ((-2.0, 0.0), (2.0, 0.0))


def widen(lo, hi):
    return lo - (np.abs(lo) * 1e-12 + 1e-15), hi + (np.abs(hi) * 1e-12 + 1e-15)


def xy_hull(boxes):
    """(u,v) boxes -> (x,y) boxes, x = u/2, y = 2v (exact scaling)."""
    xlo = boxes[:, 0] / 2.0
    xhi = boxes[:, 1] / 2.0
    ylo = 2.0 * boxes[:, 2]
    yhi = 2.0 * boxes[:, 3]
    xlo, xhi = widen(xlo, xhi)
    ylo, yhi = widen(ylo, yhi)
    return np.stack([xlo, xhi, ylo, yhi], axis=1)


def sq_iv(lo, hi):
    out_lo = np.where((lo <= 0) & (hi >= 0), 0.0, np.minimum(lo * lo, hi * hi))
    out_hi = np.maximum(lo * lo, hi * hi)
    return out_lo, out_hi


def mul_iv(alo, ahi, blo, bhi):
    with np.errstate(divide="ignore", invalid="ignore"):
        v = np.stack([alo * blo, alo * bhi, ahi * blo, ahi * bhi])
    return np.min(v, axis=0), np.max(v, axis=0)


def div_iv(alo, ahi, blo, bhi):
    # caller guarantees blo > 0 or bhi < 0 where finite result is needed
    with np.errstate(divide="ignore", invalid="ignore"):
        v = np.stack([alo / blo, alo / bhi, ahi / blo, ahi / bhi])
    return np.min(v, axis=0), np.max(v, axis=0)


def r_intervals(boxes):
    boxes = xy_hull(boxes)
    xlo, xhi, ylo, yhi = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    rs = []
    for ax in SUPPORTS:
        dxlo, dxhi = xlo - ax, xhi - ax
        a_lo, a_hi = sq_iv(dxlo, dxhi)
        b_lo, b_hi = sq_iv(ylo, yhi)
        rlo = np.sqrt(np.maximum(a_lo + b_lo, 0.0))
        rhi = np.sqrt(a_hi + b_hi)
        rlo, rhi = widen(rlo, rhi)
        rlo = np.maximum(rlo, 0.0)
        rs.append((rlo, rhi))
    return rs


def u_intervals(boxes, rs):
    boxes = xy_hull(boxes)
    xlo, xhi, ylo, yhi = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    us = []
    for k, ax in enumerate(SUPPORTS):
        rlo, rhi = rs[k]
        uxlo, uxhi = div_iv(xlo - ax, xhi - ax, rlo, rhi)
        uylo, uyhi = div_iv(ylo, yhi, rlo, rhi)
        bad = rlo <= 0.0
        uxlo = np.where(bad, -1.0, np.maximum(uxlo, -1.0))
        uxhi = np.where(bad, 1.0, np.minimum(uxhi, 1.0))
        uylo = np.where(bad, -1.0, np.maximum(uylo, -1.0))
        uyhi = np.where(bad, 1.0, np.minimum(uyhi, 1.0))
        us.append((uxlo, uxhi, uylo, uyhi))
    return us


def g_interval_direct(boxes, rs, us):
    boxes = xy_hull(boxes)
    xlo, xhi, ylo, yhi = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    gxlo, gxhi = 2.0 * xlo, 2.0 * xhi
    gylo, gyhi = 2.0 * ylo, 2.0 * yhi
    for k in range(2):
        uxlo, uxhi, uylo, uyhi = us[k]
        gxlo = gxlo - L0_HI * uxhi
        gxhi = gxhi - L0_LO * uxlo
        gylo = gylo - L0_HI * uyhi
        gyhi = gyhi - L0_LO * uylo
    gxlo, gxhi = widen(gxlo, gxhi)
    gylo, gyhi = widen(gylo, gyhi)
    return gxlo, gxhi, gylo, gyhi


def jacobian_interval(boxes, rs, us):
    n = len(boxes)
    boxes_xy = xy_hull(boxes)
    # form 1: sum a I + c u u^T ; form 2: 2I - sum c (I - u u^T)
    j1 = np.zeros((n, 2, 2, 2))
    j2 = np.zeros((n, 2, 2, 2))
    j2[:, 0, 0, 0] = 2.0
    j2[:, 0, 0, 1] = 2.0
    j2[:, 1, 1, 0] = 2.0
    j2[:, 1, 1, 1] = 2.0
    for k in range(2):
        rlo, rhi = rs[k]
        with np.errstate(divide="ignore", invalid="ignore"):
            alo = 1.0 - L0_HI / rlo
            ahi = 1.0 - L0_LO / rhi
            clo = L0_LO / rhi
            chi = L0_HI / rlo
        uxlo, uxhi, uylo, uyhi = us[k]
        ux2lo, ux2hi = sq_iv(uxlo, uxhi)
        uy2lo, uy2hi = sq_iv(uylo, uyhi)
        uxylo, uxyhi = mul_iv(uxlo, uxhi, uylo, uyhi)
        txxlo, txxhi = mul_iv(clo, chi, ux2lo, ux2hi)
        tyylo, tyyhi = mul_iv(clo, chi, uy2lo, uy2hi)
        txylo, txyhi = mul_iv(clo, chi, uxylo, uxyhi)
        j1[:, 0, 0, 0] += alo + txxlo
        j1[:, 0, 0, 1] += ahi + txxhi
        j1[:, 1, 1, 0] += alo + tyylo
        j1[:, 1, 1, 1] += ahi + tyyhi
        j1[:, 0, 1, 0] += txylo
        j1[:, 0, 1, 1] += txyhi
        j1[:, 1, 0, 0] += txylo
        j1[:, 1, 0, 1] += txyhi
        j2[:, 0, 0, 0] -= tyyhi
        j2[:, 0, 0, 1] -= tyylo
        j2[:, 1, 1, 0] -= txxhi
        j2[:, 1, 1, 1] -= txxlo
        j2[:, 0, 1, 0] += txylo
        j2[:, 0, 1, 1] += txyhi
        j2[:, 1, 0, 0] += txylo
        j2[:, 1, 0, 1] += txyhi
    # centered form: J(X) = J(m) + T(X) (X - m), T = third derivative tensor
    xlo, xhi, ylo, yhi = boxes_xy[:, 0], boxes_xy[:, 1], boxes_xy[:, 2], boxes_xy[:, 3]
    mx = (xlo + xhi) / 2.0
    my = (ylo + yhi) / 2.0
    with np.errstate(divide="ignore", invalid="ignore"):
        jm = jacobian_point_xy(mx, my)
    # T entries: t[entry][k] interval, entry order xx, xy, yy
    t_lo = np.zeros((n, 3, 2))
    t_hi = np.zeros((n, 3, 2))
    for k in range(2):
        rlo, rhi = rs[k]
        with np.errstate(divide="ignore", invalid="ignore"):
            slo = L0_LO / (rhi * rhi)
            shi = L0_HI / (rlo * rlo)
        uxlo, uxhi, uylo, uyhi = us[k]
        ux2lo, ux2hi = sq_iv(uxlo, uxhi)
        uy2lo, uy2hi = sq_iv(uylo, uyhi)
        # Txxx = 3 s ux uy^2 ; Txxy = s uy (1-3ux^2)
        # Txyx = Txxy ; Txyy = s ux (1-3uy^2)
        # Tyyx = Txyy ; Tyyy = 3 s uy ux^2
        def scaled(alo, ahi, blo, bhi, factor=1.0):
            lo_, hi_ = mul_iv(alo, ahi, blo, bhi)
            lo_, hi_ = mul_iv(slo, shi, lo_, hi_)
            return factor * lo_, factor * hi_
        entries = [
            (scaled(uxlo, uxhi, uy2lo, uy2hi, 3.0),
             scaled(uylo, uyhi, 1.0 - 3.0 * ux2hi, 1.0 - 3.0 * ux2lo)),
            (scaled(uylo, uyhi, 1.0 - 3.0 * ux2hi, 1.0 - 3.0 * ux2lo),
             scaled(uxlo, uxhi, 1.0 - 3.0 * uy2hi, 1.0 - 3.0 * uy2lo)),
            (scaled(uxlo, uxhi, 1.0 - 3.0 * uy2hi, 1.0 - 3.0 * uy2lo),
             scaled(uylo, uyhi, ux2lo, ux2hi, 3.0)),
        ]
        for e in range(3):
            for kk in range(2):
                t_lo[:, e, kk] += entries[e][kk][0]
                t_hi[:, e, kk] += entries[e][kk][1]
    dlo = np.stack([xlo - mx, ylo - my], axis=1)
    dhi = np.stack([xhi - mx, yhi - my], axis=1)
    jc = np.zeros((n, 2, 2, 2))
    entry_ij = [(0, 0), (0, 1), (1, 1)]
    for e, (i, jj) in enumerate(entry_ij):
        lo_ = jm[:, i, jj].copy()
        hi_ = jm[:, i, jj].copy()
        for kk in range(2):
            v = np.stack([t_lo[:, e, kk] * dlo[:, kk], t_lo[:, e, kk] * dhi[:, kk],
                          t_hi[:, e, kk] * dlo[:, kk], t_hi[:, e, kk] * dhi[:, kk]])
            with np.errstate(invalid="ignore"):
                lo_ += np.min(v, axis=0)
                hi_ += np.max(v, axis=0)
        jc[:, i, jj, 0] = lo_
        jc[:, i, jj, 1] = hi_
    jc[:, 1, 0, :] = jc[:, 0, 1, :]
    lo = np.maximum(np.maximum(j1[:, :, :, 0], j2[:, :, :, 0]), jc[:, :, :, 0])
    hi = np.minimum(np.minimum(j1[:, :, :, 1], j2[:, :, :, 1]), jc[:, :, :, 1])
    lo, hi = widen(lo, hi)
    # where intersection is empty through rounding, fall back to form 1
    bad = lo > hi
    if np.any(bad):
        lo = np.where(bad, j1[:, :, :, 0], lo)
        hi = np.where(bad, j1[:, :, :, 1], hi)
    out = np.stack([lo, hi], axis=3)
    # scale J_xy interval to (u,v): [[Jxx/2, 2Jxy], [Jxy/2, 2Jyy]]
    jxx = out[:, 0, 0, :]
    jxy = out[:, 0, 1, :]
    jyy = out[:, 1, 1, :]
    rot = np.zeros_like(out)
    rot[:, 0, 0, :] = jxx / 2.0
    rot[:, 0, 1, :] = 2.0 * jxy
    rot[:, 1, 0, :] = jxy / 2.0
    rot[:, 1, 1, :] = 2.0 * jyy
    lo_r, hi_r = widen(rot[:, :, :, 0], rot[:, :, :, 1])
    return np.stack([lo_r, hi_r], axis=3)


def g_point_xy(x, y):
    gx = 2.0 * x
    gy = 2.0 * y
    for ax in SUPPORTS:
        r = np.hypot(x - ax, y)
        gx = gx - L0 * (x - ax) / r
        gy = gy - L0 * y / r
    return gx, gy


def jacobian_point_xy(x, y):
    n = len(x)
    j = np.zeros((n, 2, 2))
    for ax in SUPPORTS:
        dx = x - ax
        r = np.hypot(dx, y)
        a = 1.0 - L0 / r
        c = L0 / r
        ux = dx / r
        uy = y / r
        j[:, 0, 0] += a + c * ux * ux
        j[:, 0, 1] += c * ux * uy
        j[:, 1, 0] += c * ux * uy
        j[:, 1, 1] += a + c * uy * uy
    return j


def g_point_uv(u, v):
    return g_point_xy(u / 2.0, 2.0 * v)


def jacobian_point_uv(u, v):
    j = jacobian_point_xy(u / 2.0, 2.0 * v)
    out = np.zeros_like(j)
    out[:, 0, 0] = j[:, 0, 0] / 2.0
    out[:, 0, 1] = 2.0 * j[:, 0, 1]
    out[:, 1, 0] = j[:, 1, 0] / 2.0
    out[:, 1, 1] = 2.0 * j[:, 1, 1]
    return out



def g_interval_point(boxes):
    """Interval enclosure of g(m) at box midpoints m (width-0 box [m, m]).

    L0 enclosed by [L0_LO, L0_HI]; widen after every operation.
    Returns (gxlo, gxhi, gylo, gyhi).
    """
    mx = (boxes[:, 0] + boxes[:, 1]) / 2.0
    my = (boxes[:, 2] + boxes[:, 3]) / 2.0
    point = np.stack([mx, mx, my, my], axis=1)
    rs = r_intervals(point)
    us = u_intervals(point, rs)
    gxlo, gxhi = widen(mx, mx)
    gylo, gyhi = widen(4.0 * my, 4.0 * my)
    for k in range(2):
        uxlo, uxhi, uylo, uyhi = us[k]
        txlo, txhi = mul_iv(np.full(len(boxes), L0_LO), np.full(len(boxes), L0_HI), uxlo, uxhi)
        tylo, tyhi = mul_iv(np.full(len(boxes), L0_LO), np.full(len(boxes), L0_HI), uylo, uyhi)
        gxlo, gxhi = widen(gxlo - txhi, gxhi - txlo)
        gylo, gyhi = widen(gylo - tyhi, gyhi - tylo)
    return gxlo, gxhi, gylo, gyhi


def krawczyk_batch(boxes, px, py, j_iv):
    """Return K intervals (n,2,2) and ok mask. px, py are (lo,hi) load cell."""
    xlo, xhi, ylo, yhi = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    mx = (xlo + xhi) / 2.0
    my = (ylo + yhi) / 2.0
    with np.errstate(divide="ignore", invalid="ignore"):
        gmlo_x, gmhi_x, gmlo_y, gmhi_y = g_interval_point(boxes)
        jm = jacobian_point_uv(mx, my)
    det = jm[:, 0, 0] * jm[:, 1, 1] - jm[:, 0, 1] * jm[:, 1, 0]
    ok = (np.isfinite(det) & (det != 0.0) & np.isfinite(gmlo_x) &
          np.isfinite(gmhi_x) & np.isfinite(gmlo_y) & np.isfinite(gmhi_y))
    y_inv = np.zeros_like(jm)
    y_inv[ok, 0, 0] = jm[ok, 1, 1] / det[ok]
    y_inv[ok, 0, 1] = -jm[ok, 0, 1] / det[ok]
    y_inv[ok, 1, 0] = -jm[ok, 1, 0] / det[ok]
    y_inv[ok, 1, 1] = jm[ok, 0, 0] / det[ok]
    fmlo = np.stack([gmlo_x - px[1], gmlo_y - py[1]], axis=1)
    fmhi = np.stack([gmhi_x - px[0], gmhi_y - py[0]], axis=1)
    fmlo, fmhi = widen(fmlo, fmhi)
    dlo = np.stack([xlo - mx, ylo - my], axis=1)
    dhi = np.stack([xhi - mx, yhi - my], axis=1)
    klo = np.zeros((len(boxes), 2))
    khi = np.zeros((len(boxes), 2))
    mid = np.stack([mx, my], axis=1)
    for i in range(2):
        lo = np.zeros(len(boxes))
        hi = np.zeros(len(boxes))
        for jj in range(2):
            v = np.stack([y_inv[:, i, jj] * fmlo[:, jj], y_inv[:, i, jj] * fmhi[:, jj]])
            vlo, vhi = widen(np.min(v, axis=0), np.max(v, axis=0))
            lo, hi = widen(lo + vlo, hi + vhi)
        klo[:, i], khi[:, i] = widen(mid[:, i] - hi, mid[:, i] - lo)
        for jj in range(2):
            mlo = np.full(len(boxes), 1.0 if i == jj else 0.0)
            mhi = mlo.copy()
            for kk in range(2):
                v = np.stack([y_inv[:, i, kk] * j_iv[:, kk, jj, 0],
                              y_inv[:, i, kk] * j_iv[:, kk, jj, 1]])
                vlo, vhi = widen(np.min(v, axis=0), np.max(v, axis=0))
                mlo, mhi = widen(mlo - vhi, mhi - vlo)
            v = np.stack([mlo * dlo[:, jj], mlo * dhi[:, jj],
                          mhi * dlo[:, jj], mhi * dhi[:, jj]])
            vlo, vhi = widen(np.min(v, axis=0), np.max(v, axis=0))
            klo[:, i], khi[:, i] = widen(klo[:, i] + vlo, khi[:, i] + vhi)
    klo, khi = widen(klo, khi)
    k = np.stack([klo, khi], axis=2)
    ok = ok & np.all(np.isfinite(k), axis=(1, 2))
    return k, ok, y_inv


# ---- scalar interval helpers for inflation ----
def _w(lo, hi):
    return lo - (abs(lo) * 1e-12 + 1e-15), hi + (abs(hi) * 1e-12 + 1e-15)


def _sq1(lo, hi):
    if lo <= 0.0 <= hi:
        return 0.0, max(lo * lo, hi * hi)
    return min(lo * lo, hi * hi), max(lo * lo, hi * hi)


def _mul1(alo, ahi, blo, bhi):
    v = (alo * blo, alo * bhi, ahi * blo, ahi * bhi)
    return min(v), max(v)


def _div1(alo, ahi, blo, bhi):
    v = (alo / blo, alo / bhi, ahi / blo, ahi / bhi)
    return min(v), max(v)


def _w1(lo, hi):
    return lo - (abs(lo) * 1e-12 + 1e-15), hi + (abs(hi) * 1e-12 + 1e-15)


def _xy_hull_scalar(box):
    xlo = box[0] / 2.0
    xhi = box[1] / 2.0
    ylo = 2.0 * box[2]
    yhi = 2.0 * box[3]
    xlo, xhi = _w1(xlo, xhi)
    ylo, yhi = _w1(ylo, yhi)
    return (xlo, xhi, ylo, yhi)


def scalar_r_intervals(box):
    box = _xy_hull_scalar(box)
    xlo, xhi, ylo, yhi = box
    out = []
    for ax in SUPPORTS:
        a_lo, a_hi = _sq1(xlo - ax, xhi - ax)
        b_lo, b_hi = _sq1(ylo, yhi)
        rlo = math.sqrt(max(a_lo + b_lo, 0.0))
        rhi = math.sqrt(a_hi + b_hi)
        rlo, rhi = _w1(rlo, rhi)
        out.append((max(rlo, 0.0), rhi))
    return out


def _scalar_u_intervals(box, rs):
    box = _xy_hull_scalar(box)
    xlo, xhi, ylo, yhi = box
    out = []
    for k, ax in enumerate(SUPPORTS):
        rlo, rhi = rs[k]
        if rlo <= 0.0:
            out.append((-1.0, 1.0, -1.0, 1.0))
            continue
        uxlo, uxhi = _div1(xlo - ax, xhi - ax, rlo, rhi)
        uylo, uyhi = _div1(ylo, yhi, rlo, rhi)
        out.append((max(uxlo, -1.0), min(uxhi, 1.0), max(uylo, -1.0), min(uyhi, 1.0)))
    return out


def _scalar_jacobian_interval(box, rs, us):
    # three forms, intersected; entries [xx, xy, yy] as (lo, hi)
    j1 = [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0]]
    j2 = [[2.0, 2.0], [0.0, 0.0], [2.0, 2.0]]
    for k in range(2):
        rlo, rhi = rs[k]
        if rlo <= 0.0:
            return None
        alo = 1.0 - L0_HI / rlo
        ahi = 1.0 - L0_LO / rhi
        clo = L0_LO / rhi
        chi = L0_HI / rlo
        uxlo, uxhi, uylo, uyhi = us[k]
        ux2 = _sq1(uxlo, uxhi)
        uy2 = _sq1(uylo, uyhi)
        uxy = _mul1(uxlo, uxhi, uylo, uyhi)
        txx = _mul1(clo, chi, ux2[0], ux2[1])
        tyy = _mul1(clo, chi, uy2[0], uy2[1])
        txy = _mul1(clo, chi, uxy[0], uxy[1])
        j1[0][0] += alo + txx[0]; j1[0][1] += ahi + txx[1]
        j1[1][0] += txy[0];       j1[1][1] += txy[1]
        j1[2][0] += alo + tyy[0]; j1[2][1] += ahi + tyy[1]
        j2[0][0] -= tyy[1];       j2[0][1] -= tyy[0]
        j2[1][0] += txy[0];       j2[1][1] += txy[1]
        j2[2][0] -= txx[1];       j2[2][1] -= txx[0]
    # centered form (on the xy hull)
    hull = _xy_hull_scalar(box)
    xlo, xhi, ylo, yhi = hull
    mx = (xlo + xhi) / 2.0
    my = (ylo + yhi) / 2.0
    jm = _scalar_jacobian_point_xy(mx, my)
    if jm is None:
        return None
    t = [[[0.0, 0.0], [0.0, 0.0]] for _ in range(3)]
    for k in range(2):
        rlo, rhi = rs[k]
        slo = L0_LO / (rhi * rhi)
        shi = L0_HI / (rlo * rlo)
        uxlo, uxhi, uylo, uyhi = us[k]
        ux2 = _sq1(uxlo, uxhi)
        uy2 = _sq1(uylo, uyhi)
        def scaled(alo, ahi, blo, bhi, factor=1.0):
            lo_, hi_ = _mul1(alo, ahi, blo, bhi)
            lo_, hi_ = _mul1(slo, shi, lo_, hi_)
            return factor * lo_, factor * hi_
        entries = [
            (scaled(uxlo, uxhi, uy2[0], uy2[1], 3.0),
             scaled(uylo, uyhi, 1.0 - 3.0 * ux2[1], 1.0 - 3.0 * ux2[0])),
            (scaled(uylo, uyhi, 1.0 - 3.0 * ux2[1], 1.0 - 3.0 * ux2[0]),
             scaled(uxlo, uxhi, 1.0 - 3.0 * uy2[1], 1.0 - 3.0 * uy2[0])),
            (scaled(uxlo, uxhi, 1.0 - 3.0 * uy2[1], 1.0 - 3.0 * uy2[0]),
             scaled(uylo, uyhi, ux2[0], ux2[1], 3.0)),
        ]
        for e in range(3):
            for kk in range(2):
                t[e][kk][0] += entries[e][kk][0]
                t[e][kk][1] += entries[e][kk][1]
    d = [(xlo - mx, xhi - mx), (ylo - my, yhi - my)]
    jc = []
    for e, (i, jj) in enumerate([(0, 0), (0, 1), (1, 1)]):
        lo_ = hi_ = jm[i][jj]
        for kk in range(2):
            v = (t[e][kk][0] * d[kk][0], t[e][kk][0] * d[kk][1],
                 t[e][kk][1] * d[kk][0], t[e][kk][1] * d[kk][1])
            lo_ += min(v)
            hi_ += max(v)
        jc.append([lo_, hi_])
    out = []
    for e in range(3):
        lo_ = max(j1[e][0], j2[e][0], jc[e][0])
        hi_ = min(j1[e][1], j2[e][1], jc[e][1])
        lo_, hi_ = _w1(lo_, hi_)
        if lo_ > hi_:
            lo_, hi_ = _w1(j1[e][0], j1[e][1])
        out.append((lo_, hi_))
    # scale [xx, xy, yy] to (u,v) entries [uu, uv, vu, vv]
    jxx, jxy, jyy = out
    return [
        _w1(jxx[0] / 2.0, jxx[1] / 2.0),
        _w1(2.0 * jxy[0], 2.0 * jxy[1]),
        _w1(jxy[0] / 2.0, jxy[1] / 2.0),
        _w1(2.0 * jyy[0], 2.0 * jyy[1]),
    ]


def _scalar_jacobian_point_xy(x, y):
    jxx = jxy = jyy = 0.0
    for ax in SUPPORTS:
        dx = x - ax
        r = math.hypot(dx, y)
        if r == 0.0:
            return None
        a = 1.0 - L0 / r
        c = L0 / r
        ux = dx / r
        uy = y / r
        jxx += a + c * ux * ux
        jxy += c * ux * uy
        jyy += a + c * uy * uy
    return ((jxx, jxy), (jxy, jyy))


def _scalar_g_point_xy(x, y):
    gx = 2.0 * x
    gy = 2.0 * y
    for ax in SUPPORTS:
        r = math.hypot(x - ax, y)
        if r == 0.0:
            return None
        gx -= L0 * (x - ax) / r
        gy -= L0 * y / r
    return gx, gy


def _scalar_jacobian_point_uv(u, v):
    jm = _scalar_jacobian_point_xy(u / 2.0, 2.0 * v)
    if jm is None:
        return None
    jxx, jxy, jyy = jm[0][0], jm[0][1], jm[1][1]
    return ((jxx / 2.0, 2.0 * jxy), (jxy / 2.0, 2.0 * jyy))


def _scalar_g_point_uv(u, v):
    return _scalar_g_point_xy(u / 2.0, 2.0 * v)



def _scalar_g_interval_point(box):
    """Interval enclosure of g(m) at the midpoint m of box (width-0 box [m, m]).

    L0 enclosed by [L0_LO, L0_HI]; widen after every operation.
    Returns ((gxlo, gxhi), (gylo, gyhi)) or None near a support.
    """
    mx = (box[0] + box[1]) / 2.0
    my = (box[2] + box[3]) / 2.0
    point = (mx, mx, my, my)
    rs = scalar_r_intervals(point)
    if any(r[0] <= 0.0 for r in rs):
        return None
    us = _scalar_u_intervals(point, rs)
    gx = _w1(mx, mx)
    gy = _w1(4.0 * my, 4.0 * my)
    for k in range(2):
        uxlo, uxhi, uylo, uyhi = us[k]
        tx = _mul1(L0_LO, L0_HI, uxlo, uxhi)
        ty = _mul1(L0_LO, L0_HI, uylo, uyhi)
        gx = _w1(gx[0] - tx[1], gx[1] - tx[0])
        gy = _w1(gy[0] - ty[1], gy[1] - ty[0])
    if not all(math.isfinite(v) for pair in (gx, gy) for v in pair):
        return None
    return gx, gy


def scalar_krawczyk(box, px, py):
    """box = (xlo,xhi,ylo,yhi). Return K as ((lo,hi),(lo,hi)) or None."""
    xlo, xhi, ylo, yhi = box
    for su, sv in SUPPORTS_UV:
        if xlo <= su <= xhi and ylo <= sv <= yhi:
            return None
    # Jacobian enclosure as union over 4x4 sub-boxes (tighter than one box)
    j_iv = None
    for i in range(4):
        for jj in range(4):
            sub = (xlo + (xhi - xlo) * i / 4.0, xlo + (xhi - xlo) * (i + 1) / 4.0,
                   ylo + (yhi - ylo) * jj / 4.0, ylo + (yhi - ylo) * (jj + 1) / 4.0)
            rs = scalar_r_intervals(sub)
            us = _scalar_u_intervals(sub, rs)
            j_sub = _scalar_jacobian_interval(sub, rs, us)
            if j_sub is None:
                return None
            if j_iv is None:
                j_iv = [[j_sub[e][0], j_sub[e][1]] for e in range(4)]
            else:
                for e in range(4):
                    j_iv[e][0] = min(j_iv[e][0], j_sub[e][0])
                    j_iv[e][1] = max(j_iv[e][1], j_sub[e][1])
    j_iv = [(j_iv[e][0], j_iv[e][1]) for e in range(4)]
    mx = (xlo + xhi) / 2.0
    my = (ylo + yhi) / 2.0
    g = _scalar_g_interval_point(box)
    jm = _scalar_jacobian_point_uv(mx, my)
    if g is None or jm is None:
        return None
    det = jm[0][0] * jm[1][1] - jm[0][1] * jm[1][0]
    if det == 0.0 or not math.isfinite(det):
        return None
    y_inv = ((jm[1][1] / det, -jm[0][1] / det), (-jm[1][0] / det, jm[0][0] / det))
    fm = [_w1(g[0][0] - px[1], g[0][1] - px[0]), _w1(g[1][0] - py[1], g[1][1] - py[0])]
    jmat = ((j_iv[0], j_iv[1]), (j_iv[2], j_iv[3]))
    d = [(xlo - mx, xhi - mx), (ylo - my, yhi - my)]
    mid = (mx, my)
    k_out = []
    for i in range(2):
        lo_ = hi_ = 0.0
        for jj in range(2):
            v = (y_inv[i][jj] * fm[jj][0], y_inv[i][jj] * fm[jj][1])
            vlo, vhi = _w1(min(v), max(v))
            lo_, hi_ = _w1(lo_ + vlo, hi_ + vhi)
        klo, khi = _w1(mid[i] - hi_, mid[i] - lo_)
        for jj in range(2):
            mlo = mhi = 1.0 if i == jj else 0.0
            for kk in range(2):
                v = (y_inv[i][kk] * jmat[kk][jj][0], y_inv[i][kk] * jmat[kk][jj][1])
                vlo, vhi = _w1(min(v), max(v))
                mlo, mhi = _w1(mlo - vhi, mhi - vlo)
            v = (mlo * d[jj][0], mlo * d[jj][1], mhi * d[jj][0], mhi * d[jj][1])
            vlo, vhi = _w1(min(v), max(v))
            klo, khi = _w1(klo + vlo, khi + vhi)
        k_out.append(_w1(klo, khi))
    if not all(math.isfinite(v) for pair in k_out for v in pair):
        return None
    return (k_out[0], k_out[1])



def _g_interval_scalar(box, px, py, support):
    """g(p) = (r_other - L0) u_other - P, other = -support. Returns gx, gy, r_other, u_other."""
    ax = -support
    box = _xy_hull_scalar(box)
    xlo, xhi, ylo, yhi = box
    dx = (xlo - ax, xhi - ax)
    dy = (ylo, yhi)
    a_lo, a_hi = _sq1(dx[0], dx[1])
    b_lo, b_hi = _sq1(dy[0], dy[1])
    r = (math.sqrt(max(a_lo + b_lo, 0.0)), math.sqrt(a_hi + b_hi))
    if r[0] <= 0.0:
        return None
    ux = _div1(dx[0], dx[1], r[0], r[1])
    uy = _div1(dy[0], dy[1], r[0], r[1])
    d = (r[0] - L0_HI, r[1] - L0_LO)
    gx = _mul1(d[0], d[1], ux[0], ux[1])
    gy = _mul1(d[0], d[1], uy[0], uy[1])
    gx = _w1(gx[0] - px[1], gx[1] - px[0])
    gy = _w1(gy[0] - py[1], gy[1] - py[0])
    return gx, gy, r, (ux, uy)


def scalar_h_krawczyk(box, px, py, support):
    """Near-support form H(p) = p - B - Psi(g(p,P)), Psi(g) = (L0-|g|) g/|g|.

    Valid as equilibrium certification only where |g| < L0 throughout the box
    (checked here); then H(p)=0 iff p is an equilibrium, p != B.
    Returns K ((lo,hi),(lo,hi)) or None.
    """
    xlo, xhi, ylo, yhi = box
    mx = (xlo + xhi) / 2.0
    my = (ylo + yhi) / 2.0
    got = _g_interval_scalar((mx, mx, my, my), px, py, support)
    if got is None:
        return None
    gx, gy, _, _ = got
    def psi(gx, gy):
        a_lo, a_hi = _sq1(gx[0], gx[1])
        b_lo, b_hi = _sq1(gy[0], gy[1])
        gn = (math.sqrt(max(a_lo + b_lo, 0.0)), math.sqrt(a_hi + b_hi))
        if gn[0] <= 0.0:
            return None
        coeff = (L0_LO / gn[1] - 1.0, L0_HI / gn[0] - 1.0)
        return (_w1(*_mul1(coeff[0], coeff[1], gx[0], gx[1])),
                _w1(*_mul1(coeff[0], coeff[1], gy[0], gy[1])), gn)
    got_psi = psi(gx, gy)
    if got_psi is None:
        return None
    psix, psiy, _ = got_psi
    # H at midpoint in xy, then scale: H_u = 2 H_x, H_v = H_y / 2
    m_x = mx / 2.0
    m_y = 2.0 * my
    hm_xy = (_w1(m_x - support - psix[1], m_x - support - psix[0]),
             _w1(m_y - psiy[1], m_y - psiy[0]))
    hm = (_w1(2.0 * hm_xy[0][0], 2.0 * hm_xy[0][1]),
          _w1(hm_xy[1][0] / 2.0, hm_xy[1][1] / 2.0))
    got = _g_interval_scalar(box, px, py, support)
    if got is None:
        return None
    gx, gy, r_other, u_other = got
    a_lo, a_hi = _sq1(gx[0], gx[1])
    b_lo, b_hi = _sq1(gy[0], gy[1])
    gn = (math.sqrt(max(a_lo + b_lo, 0.0)), math.sqrt(a_hi + b_hi))
    if gn[0] <= 0.0:
        return None
    gh = [_div1(gx[0], gx[1], gn[0], gn[1]), _div1(gy[0], gy[1], gn[0], gn[1])]
    alpha = ((L0_LO - gn[1]) / gn[1], (L0_HI - gn[0]) / gn[0])
    beta = (1.0 - alpha[1], 1.0 - alpha[0])
    dpsi = [[None] * 2 for _ in range(2)]
    for i in range(2):
        for j in range(2):
            t = _mul1(beta[0], beta[1], *_mul1(gh[i][0], gh[i][1], gh[j][0], gh[j][1]))
            if i == j:
                t = (t[0] + alpha[0], t[1] + alpha[1])
            dpsi[i][j] = (-t[1], -t[0])
    rlo, rhi = r_other
    a_iv = (1.0 - L0_HI / rlo, 1.0 - L0_LO / rhi)
    c_iv = (L0_LO / rhi, L0_HI / rlo)
    ux, uy = u_other
    def add_iv(p, q):
        return (p[0] + q[0], p[1] + q[1])
    j_other = [[add_iv(a_iv, _mul1(c_iv[0], c_iv[1], *_sq1(ux[0], ux[1]))),
                _mul1(c_iv[0], c_iv[1], *_mul1(ux[0], ux[1], uy[0], uy[1]))],
               [_mul1(c_iv[0], c_iv[1], *_mul1(ux[0], ux[1], uy[0], uy[1])),
                add_iv(a_iv, _mul1(c_iv[0], c_iv[1], *_sq1(uy[0], uy[1])))]]
    jh = [[None] * 2 for _ in range(2)]
    for i in range(2):
        for j in range(2):
            t1 = _mul1(dpsi[i][0][0], dpsi[i][0][1], j_other[0][j][0], j_other[0][j][1])
            t2 = _mul1(dpsi[i][1][0], dpsi[i][1][1], j_other[1][j][0], j_other[1][j][1])
            t = (t1[0] + t2[0], t1[1] + t2[1])
            base = 1.0 if i == j else 0.0
            jh[i][j] = _w1(base - t[1], base - t[0])
    # scale JH interval to (u,v): [[JHxx, 4JHxy], [JHyx/4, JHyy]]
    jh = [[jh[0][0], _w1(4.0 * jh[0][1][0], 4.0 * jh[0][1][1])],
          [_w1(jh[1][0][0] / 4.0, jh[1][0][1] / 4.0), jh[1][1]]]
    jm = [[(jh[i][j][0] + jh[i][j][1]) / 2.0 for j in range(2)] for i in range(2)]
    det = jm[0][0] * jm[1][1] - jm[0][1] * jm[1][0]
    if det == 0.0 or not math.isfinite(det):
        return None
    y_inv = ((jm[1][1] / det, -jm[0][1] / det), (-jm[1][0] / det, jm[0][0] / det))
    d = [(xlo - mx, xhi - mx), (ylo - my, yhi - my)]
    mid = (mx, my)
    k_out = []
    for i in range(2):
        lo_ = hi_ = 0.0
        for j in range(2):
            v = (y_inv[i][j] * hm[j][0], y_inv[i][j] * hm[j][1])
            lo_ += min(v)
            hi_ += max(v)
        klo = mid[i] - hi_
        khi = mid[i] - lo_
        for j in range(2):
            mlo = mhi = 1.0 if i == j else 0.0
            for kk in range(2):
                v = (y_inv[i][kk] * jh[kk][j][0], y_inv[i][kk] * jh[kk][j][1])
                mlo -= max(v)
                mhi -= min(v)
            v = (mlo * d[j][0], mlo * d[j][1], mhi * d[j][0], mhi * d[j][1])
            klo += min(v)
            khi += max(v)
        k_out.append(_w1(klo, khi))
    if not all(math.isfinite(v) for pair in k_out for v in pair):
        return None
    return (k_out[0], k_out[1])


class CellSolver:
    def __init__(self, cfg):
        self.cfg = cfg

    def solve_cell(self, px, py):
        cfg = self.cfg
        domain = cfg["domain"]
        strain = cfg["strain_filter"]
        min_w = cfg["min_width"]
        per_cell_cap = cfg["per_cell_cap"]
        chunk = cfg["chunk_boxes"]
        r_strain_lo = 0.8 * L0
        r_strain_hi = 1.2 * L0

        # (u,v) domain from the (x,y) rectangle: u=2x, v=y/2
        stack = deque([np.array([[2.0 * domain[0][0], 2.0 * domain[0][1],
                                   domain[1][0] / 2.0, domain[1][1] / 2.0]], dtype=float)])
        certified = []  # dicts: box tuple, kbox, counted
        decisions = 0
        excluded = 0
        covered = 0
        undecided_reason = None
        undecided_boxes = 0
        undecided_example = None
        inflate_attempts = 0
        attempted_centers = []

        while stack and undecided_reason is None:
            boxes = stack.pop()
            while len(boxes) < 512 and stack:
                boxes = np.vstack([boxes, stack.pop()])
            if len(boxes) > chunk:
                stack.append(boxes[chunk:])
                boxes = boxes[:chunk]
            if decisions + len(boxes) > per_cell_cap:
                undecided_reason = "cap"
                undecided_boxes += len(boxes) + sum(len(s) for s in stack)
                break
            decisions += len(boxes)
            xlo, xhi, ylo, yhi = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]

            # covered by / intersecting certified boxes
            inside_cert = np.zeros(len(boxes), dtype=bool)
            touches_cert = np.zeros(len(boxes), dtype=bool)
            for cert in certified:
                cxlo, cxhi, cylo, cyhi = cert["box"]
                inside_cert |= (xlo >= cxlo) & (xhi <= cxhi) & (ylo >= cylo) & (yhi <= cyhi)
                touches_cert |= (xlo < cxhi) & (xhi > cxlo) & (ylo < cyhi) & (yhi > cylo)
            covered += int(inside_cert.sum())
            keep = ~inside_cert
            boxes = boxes[keep]
            touches_cert = touches_cert[keep]
            if not len(boxes):
                continue
            xlo, xhi, ylo, yhi = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]

            rs = r_intervals(boxes)
            us = u_intervals(boxes, rs)

            # exclusion: direct form
            gxlo, gxhi, gylo, gyhi = g_interval_direct(boxes, rs, us)
            excluded_mask = (gxhi < px[0]) | (gxlo > px[1]) | (gyhi < py[0]) | (gylo > py[1])

            # exclusion: mean-value form
            j_iv = jacobian_interval(boxes, rs, us)
            mx = (xlo + xhi) / 2.0
            my = (ylo + yhi) / 2.0
            with np.errstate(divide="ignore", invalid="ignore"):
                gmlo_x, gmhi_x, gmlo_y, gmhi_y = g_interval_point(boxes)
            dlo = np.stack([xlo - mx, ylo - my], axis=1)
            dhi = np.stack([xhi - mx, yhi - my], axis=1)
            mv_lo = np.stack([gmlo_x, gmlo_y], axis=1)
            mv_hi = np.stack([gmhi_x, gmhi_y], axis=1)
            for i in range(2):
                for jj in range(2):
                    v = np.stack([j_iv[:, i, jj, 0] * dlo[:, jj], j_iv[:, i, jj, 0] * dhi[:, jj],
                                  j_iv[:, i, jj, 1] * dlo[:, jj], j_iv[:, i, jj, 1] * dhi[:, jj]])
                    vlo, vhi = widen(np.min(v, axis=0), np.max(v, axis=0))
                    mv_lo[:, i], mv_hi[:, i] = widen(mv_lo[:, i] + vlo, mv_hi[:, i] + vhi)
            mv_lo, mv_hi = widen(mv_lo, mv_hi)
            finite_mv = np.all(np.isfinite(mv_lo), axis=1) & np.all(np.isfinite(mv_hi), axis=1)
            excluded_mask |= finite_mv & ((mv_hi[:, 0] < px[0]) | (mv_lo[:, 0] > px[1]) |
                                          (mv_hi[:, 1] < py[0]) | (mv_lo[:, 1] > py[1]))

            # strain: entirely outside -> not counted, exclude
            strain_in = np.ones(len(boxes), dtype=bool)
            strain_out = np.zeros(len(boxes), dtype=bool)
            if strain:
                for k in range(2):
                    rlo, rhi = rs[k]
                    strain_in &= (rlo >= 0.8 * L0_HI) & (rhi <= 1.2 * L0_LO)
                    strain_out |= (rhi < 0.8 * L0_LO) | (rlo > 1.2 * L0_HI)
                excluded_mask |= strain_out

            # support-zone magnitude exclusion
            for k, ax in enumerate(SUPPORTS):
                rlo_k, rhi_k = rs[k]
                zone = rhi_k < cfg["support_zone_rmax"]
                if not np.any(zone):
                    continue
                other = 1 - k
                rlo_o, rhi_o = rs[other]
                uxlo, uxhi, uylo, uyhi = us[other]
                # g = (r_other - L0) u_other - P
                dlo_o = rlo_o - L0_HI
                dhi_o = rhi_o - L0_LO
                gx_lo, gx_hi = mul_iv(dlo_o, dhi_o, uxlo, uxhi)
                gy_lo, gy_hi = mul_iv(dlo_o, dhi_o, uylo, uyhi)
                gx_lo, gx_hi = gx_lo - px[1], gx_hi - px[0]
                gy_lo, gy_hi = gy_lo - py[1], gy_hi - py[0]
                gx_lo, gx_hi = widen(gx_lo, gx_hi)
                gy_lo, gy_hi = widen(gy_lo, gy_hi)
                max_norm = np.sqrt(np.maximum(np.abs(gx_lo), np.abs(gx_hi)) ** 2 +
                                   np.maximum(np.abs(gy_lo), np.abs(gy_hi)) ** 2)
                min_norm = np.sqrt(np.where((gx_lo <= 0) & (gx_hi >= 0), 0.0,
                                            np.minimum(np.abs(gx_lo), np.abs(gx_hi))) ** 2 +
                                   np.where((gy_lo <= 0) & (gy_hi >= 0), 0.0,
                                            np.minimum(np.abs(gy_lo), np.abs(gy_hi))) ** 2)
                need_lo = L0_LO - rhi_k
                need_hi = L0_HI - rlo_k
                excluded_mask |= zone & ((max_norm < need_lo) | (min_norm > need_hi))

            excluded += int(excluded_mask.sum())
            keep = ~excluded_mask
            boxes = boxes[keep]
            touches_cert = touches_cert[keep]
            strain_in = strain_in[keep]
            j_iv = j_iv[keep]
            rs = [(rs[k][0][keep], rs[k][1][keep]) for k in range(2)]
            if not len(boxes):
                continue
            xlo, xhi, ylo, yhi = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]

            contains_support = np.zeros(len(boxes), dtype=bool)
            for su, sv in SUPPORTS_UV:
                contains_support |= (xlo <= su) & (xhi >= su) & (ylo <= sv) & (yhi >= sv)

            # batch Krawczyk certification
            k_iv, k_ok, y_inv = krawczyk_batch(boxes, px, py, j_iv)
            cert_mask = (k_ok & ~contains_support & ~touches_cert &
                         (k_iv[:, 0, 0] > xlo) & (k_iv[:, 0, 1] < xhi) &
                         (k_iv[:, 1, 0] > ylo) & (k_iv[:, 1, 1] < yhi))
            if strain:
                # counted only if strain fully inside; fully outside already excluded
                cert_mask &= strain_in
            for idx in np.nonzero(cert_mask)[0]:
                certified.append({
                    "box": tuple(float(v) for v in boxes[idx]),
                    "kbox": ((float(k_iv[idx, 0, 0]), float(k_iv[idx, 0, 1])),
                             (float(k_iv[idx, 1, 0]), float(k_iv[idx, 1, 1]))),
                    "counted": True,
                })
            keep = ~cert_mask
            y_inv = y_inv[keep]
            boxes = boxes[keep]
            touches_cert = touches_cert[keep]
            contains_support = contains_support[keep]
            strain_in = strain_in[keep]
            k_iv = k_iv[keep]
            k_ok = k_ok[keep]
            if not len(boxes):
                continue
            xlo, xhi, ylo, yhi = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
            width = np.maximum(xhi - xlo, yhi - ylo)

            # inflation candidates: small, K near box
            margin = cfg["inflate_margin"]
            near_support = np.zeros(len(boxes), dtype=bool)
            for su, sv in SUPPORTS_UV:
                near_support |= (np.maximum(np.abs(xlo - su), np.abs(xhi - su)) < 0.3) & \
                                (np.maximum(np.abs(ylo - sv), np.abs(yhi - sv)) < 0.075)
            cand = ((k_ok & ~contains_support & ~touches_cert &
                    (width <= cfg["inflate_trigger_width"]) &
                    (k_iv[:, 0, 0] < xhi + margin) & (k_iv[:, 0, 1] > xlo - margin) &
                    (k_iv[:, 1, 0] < yhi + margin) & (k_iv[:, 1, 1] > ylo - margin) &
                    ((k_iv[:, 0, 1] - k_iv[:, 0, 0]) <= 0.1) &
                    ((k_iv[:, 1, 1] - k_iv[:, 1, 0]) <= 0.1)) |
                    (near_support & ~touches_cert & (width <= cfg["inflate_trigger_width"])))
            handled = np.zeros(len(boxes), dtype=bool)
            for idx in np.nonzero(cand)[0]:
                box = tuple(float(v) for v in boxes[idx])
                center = ((box[0] + box[1]) / 2.0, (box[2] + box[3]) / 2.0)
                if any(abs(center[0] - c[0]) < 0.005 and abs(center[1] - c[1]) < 0.005
                       for c in attempted_centers):
                    continue
                if any(box[0] < c["box"][1] and box[1] > c["box"][0] and
                       box[2] < c["box"][3] and box[3] > c["box"][2] for c in certified):
                    continue
                attempted_centers.append(center)
                inflate_attempts += 1
                result = self.try_inflate(box, px, py, certified)
                if result == "certified":
                    handled[idx] = True
                elif result == "covered":
                    handled[idx] = True
                    covered += 1
                elif result == "overlap":
                    undecided_reason = "overlap"
                    undecided_boxes += 1
                    handled[idx] = True
                    break
            if undecided_reason is not None:
                break
            y_inv = y_inv[~handled]
            boxes = boxes[~handled]
            touches_cert = touches_cert[~handled]
            contains_support = contains_support[~handled]
            strain_in = strain_in[~handled]
            if not len(boxes):
                continue
            xlo, xhi, ylo, yhi = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
            width = np.maximum(xhi - xlo, yhi - ylo)

            small = width < min_w
            if np.any(small):
                idx = int(np.nonzero(small)[0][0])
                if contains_support[idx]:
                    undecided_reason = "support"
                elif touches_cert[idx]:
                    undecided_reason = "certified_boundary"
                elif strain and not strain_in[idx]:
                    undecided_reason = "strain_boundary"
                else:
                    undecided_reason = "min_width"
                undecided_boxes += int(small.sum())
                undecided_example = [float(v) for v in boxes[idx]]
                break
            # subdivide by inverse-Jacobian contribution
            wx = xhi - xlo
            wy = yhi - ylo
            contrib_x = wx * np.sqrt(y_inv[:, 0, 0] ** 2 + y_inv[:, 1, 0] ** 2)
            contrib_y = wy * np.sqrt(y_inv[:, 0, 1] ** 2 + y_inv[:, 1, 1] ** 2)
            split_x = np.where(np.isfinite(contrib_x) & np.isfinite(contrib_y),
                                 contrib_x >= contrib_y, wx >= wy)
            children = []
            b = boxes[split_x]
            if len(b):
                m = (b[:, 0] + b[:, 1]) / 2.0
                c1 = b.copy(); c1[:, 1] = m
                c2 = b.copy(); c2[:, 0] = m
                children += [c1, c2]
            b = boxes[~split_x]
            if len(b):
                m = (b[:, 2] + b[:, 3]) / 2.0
                c1 = b.copy(); c1[:, 3] = m
                c2 = b.copy(); c2[:, 2] = m
                children += [c1, c2]
            children = [c for c in children if len(c)]
            if children:
                stack.append(np.vstack(children))

        counted = sum(1 for c in certified if c["counted"])
        status = "undecided" if undecided_reason else "decided"
        return {
            "status": status,
            "k": counted if status == "decided" else None,
            "decisions": decisions,
            "excluded": excluded,
            "covered": covered,
            "certified": [{"box": list(c["box"]), "counted": c["counted"]} for c in certified],
            "undecided_reason": undecided_reason,
            "undecided_boxes": undecided_boxes,
            "undecided_example": undecided_example,
            "inflate_attempts": inflate_attempts,
        }

    def try_inflate(self, box, px, py, certified):
        cfg = self.cfg
        margin = cfg["inflate_margin"]
        center = ((box[0] + box[1]) / 2.0, (box[2] + box[3]) / 2.0)
        support = None
        for ax, (su, sv) in zip(SUPPORTS, SUPPORTS_UV):
            if abs(center[0] - su) < 0.3 and abs(center[1] - sv) < 0.075:
                support = ax
        if support is not None and not cfg["strain_filter"]:
            def kfun(cand):
                return scalar_h_krawczyk(cand, px, py, support)
            grow = max(0.02, box[1] - box[0], box[3] - box[2])
            cand = (box[0] - grow, box[1] + grow, box[2] - grow, box[3] + grow)
        else:
            support = None
            def kfun(cand):
                return scalar_krawczyk(cand, px, py)
            k = kfun(box)
            if k is None:
                return "failed"
            cxlo = min(box[0], k[0][0]) - max(margin, (box[1] - box[0]) / 2.0)
            cxhi = max(box[1], k[0][1]) + max(margin, (box[1] - box[0]) / 2.0)
            cylo = min(box[2], k[1][0]) - max(margin, (box[3] - box[2]) / 2.0)
            cyhi = max(box[3], k[1][1]) + max(margin, (box[3] - box[2]) / 2.0)
            cand = (cxlo, cxhi, cylo, cyhi)
        for _ in range(cfg["inflate_max_iter"]):
            if cand[1] - cand[0] > cfg["inflate_max_edge"] or cand[3] - cand[2] > cfg["inflate_max_edge"]:
                return "failed"
            if support is None:
                # must not contain a support
                for su, sv in SUPPORTS_UV:
                    if cand[0] <= su <= cand[1] and cand[2] <= sv <= cand[3]:
                        return "failed"
            k = kfun(cand)
            if k is None:
                return "failed"
            if k[0][0] > cand[0] and k[0][1] < cand[1] and k[1][0] > cand[2] and k[1][1] < cand[3]:
                if support is not None:
                    # H zero is an equilibrium only where |g| < L0; check on root enclosure
                    kbox = (k[0][0], k[0][1], k[1][0], k[1][1])
                    got = _g_interval_scalar(kbox, px, py, support)
                    if got is None:
                        return "failed"
                    gx, gy, _, _ = got
                    # At an H zero, (p-B).g = (L0-|g|)|g|; positive dot excludes
                    # the spurious |g| > L0 branch.
                    hull = _xy_hull_scalar(kbox)
                    dx_iv = (hull[0] - support, hull[1] - support)
                    dy_iv = (hull[2], hull[3])
                    dot_lo = (_mul1(dx_iv[0], dx_iv[1], gx[0], gx[1])[0] +
                              _mul1(dy_iv[0], dy_iv[1], gy[0], gy[1])[0])
                    if dot_lo <= 0.0:
                        return "failed"
                    su, sv = SUPPORTS_UV[0] if support < 0 else SUPPORTS_UV[1]
                    if k[0][0] <= su <= k[0][1] and k[1][0] <= sv <= k[1][1]:
                        return "failed"
                # strain status
                if self.cfg["strain_filter"]:
                    rs = scalar_r_intervals(cand)
                    inside = all(r[0] >= 0.8 * L0_HI and r[1] <= 1.2 * L0_LO for r in rs)
                    outside = any(r[1] < 0.8 * L0_LO or r[0] > 1.2 * L0_HI for r in rs)
                    if outside:
                        counted = False
                    elif inside:
                        counted = True
                    else:
                        return "failed"
                else:
                    counted = True
                # overlap with existing certified boxes
                for cert in certified:
                    c = cert["box"]
                    if box[0] >= c[0] and box[1] <= c[1] and box[2] >= c[2] and box[3] <= c[3]:
                        return "covered"
                    intersects = cand[0] < c[1] and cand[1] > c[0] and cand[2] < c[3] and cand[3] > c[2]
                    if intersects:
                        kb = cert["kbox"]
                        root_near = (kb[0][0] < cand[1] and kb[0][1] > cand[0] and
                                     kb[1][0] < cand[3] and kb[1][1] > cand[2])
                        if root_near:
                            return "failed"  # subdivide; do not double count
                certified.append({"box": cand, "kbox": k, "counted": counted})
                return "certified"
            cand = (min(cand[0], k[0][0]) - margin, max(cand[1], k[0][1]) + margin,
                    min(cand[2], k[1][0]) - margin, max(cand[3], k[1][1]) + margin)
        return "failed"


def load_cfg(args):
    with open(args.inputs, encoding="utf-8") as fh:
        plan = json.load(fh)
    case = plan["cases"][str(args.case)]
    cfg = {
        "domain": case["domain"],
        "strain_filter": case["strain_filter"],
        "min_width": plan["min_width"],
        "inflate_trigger_width": plan["inflate_trigger_width"],
        "inflate_margin": plan["inflate_margin"],
        "inflate_max_edge": plan["inflate_max_edge"],
        "inflate_max_iter": plan["inflate_max_iter"],
        "support_zone_rmax": plan["support_zone_rmax"],
        "chunk_boxes": plan["chunk_boxes"],
        "per_cell_cap": plan["caps"]["reader"]["per_cell"],
        "total_cap": plan["caps"]["reader"]["total"],
        "grid": plan["grid"],
        "px_range": case["px_range"],
        "py_range": case["py_range"],
    }
    if args.grid is not None:
        cfg["grid"] = args.grid
    if args.px_range is not None:
        cfg["px_range"] = args.px_range
    if args.py_range is not None:
        cfg["py_range"] = args.py_range
    if args.domain is not None:
        cfg["domain"] = [[args.domain[0], args.domain[1]], [args.domain[2], args.domain[3]]]
    if args.strain_filter is not None:
        cfg["strain_filter"] = args.strain_filter
    if args.per_cell_cap is not None:
        cfg["per_cell_cap"] = args.per_cell_cap
    if args.total_cap is not None:
        cfg["total_cap"] = args.total_cap
    if args.min_width is not None:
        cfg["min_width"] = args.min_width
    return cfg


def cell_bounds(lo, hi, grid, idx):
    step = (hi - lo) / grid
    a = lo + idx * step
    b = lo + (idx + 1) * step
    return (math.nextafter(a, -math.inf), math.nextafter(b, math.inf))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Truss 2-1 check, implementation 2 (reader)")
    ap.add_argument("--case", type=int, choices=[1, 2], required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--inputs", default="PLAN_INPUTS.json")
    ap.add_argument("--grid", type=int, default=None)
    ap.add_argument("--px-range", type=float, nargs=2, default=None)
    ap.add_argument("--py-range", type=float, nargs=2, default=None)
    ap.add_argument("--domain", type=float, nargs=4, default=None,
                    help="xlo xhi ylo yhi (artificial tests)")
    ap.add_argument("--strain-filter", action=argparse.BooleanOptionalAction, default=None)
    ap.add_argument("--per-cell-cap", type=int, default=None)
    ap.add_argument("--total-cap", type=int, default=None)
    ap.add_argument("--min-width", type=float, default=None)
    ap.add_argument("--cells", default=None, help="semicolon list i,j for rerun of single cells")
    args = ap.parse_args(argv)

    cfg = load_cfg(args)
    grid = cfg["grid"]
    if args.cells:
        cells = [tuple(int(v) for v in part.split(",")) for part in args.cells.split(";") if part]
    else:
        cells = [(i, j) for j in range(grid) for i in range(grid)]

    solver = CellSolver(cfg)
    total_decisions = 0
    counts = {}
    undecided = 0
    reasons = {}
    started = time.time()
    with open(args.out, "w", encoding="utf-8") as fh:
        for (i, j) in cells:
            px = cell_bounds(cfg["px_range"][0], cfg["px_range"][1], grid, i)
            py = cell_bounds(cfg["py_range"][0], cfg["py_range"][1], grid, j)
            if total_decisions >= cfg["total_cap"]:
                rec = {"i": i, "j": j, "px": list(px), "py": list(py), "status": "undecided",
                       "k": None, "decisions": 0, "excluded": 0, "covered": 0,
                       "certified": [], "undecided_reason": "total_cap", "undecided_boxes": 0}
            else:
                rec = solver.solve_cell(px, py)
                rec.update({"i": i, "j": j, "px": list(px), "py": list(py)})
            total_decisions += rec["decisions"]
            if rec["status"] == "decided":
                counts[rec["k"]] = counts.get(rec["k"], 0) + 1
            else:
                undecided += 1
                reasons[rec["undecided_reason"]] = reasons.get(rec["undecided_reason"], 0) + 1
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
    summary = {
        "implementation": "reader",
        "case": args.case,
        "grid": grid,
        "cells": len(cells),
        "counts_by_k": {str(k): v for k, v in sorted(counts.items())},
        "undecided": undecided,
        "undecided_reasons": reasons,
        "total_decisions": total_decisions,
        "seconds": round(time.time() - started, 3),
        "note": "前提つきの区間演算の診断。証明ではない。",
    }
    with open(args.out + ".summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
