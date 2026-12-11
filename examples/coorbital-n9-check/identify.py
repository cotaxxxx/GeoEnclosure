#!/usr/bin/env python3
"""Candidate-free identification for the coorbital check bundle.

Reads PLAN_INPUTS.json (identification settings), solver and reader
result.json files.  For every certified box, the centre is polished by
Newton's method in gap variables (inside this bundle; no external
candidate table), the residual is checked, and the polished gap
sequences are clustered under cyclic shifts and reflection.  Clusters
are the classes.  The minimum distance between distinct clusters is
reported; if it is not far above the clustering tolerance, the count
is flagged ambiguous instead of being asserted.
"""
import argparse, json, os, sys
import numpy as np

def f_pt(th):
    return np.sin(th) * (1 - 1 / (8 * np.abs(np.sin(th / 2)) ** 3))

def fp_pt(th):
    s = np.sin(th / 2)
    return np.cos(th) * (1 - 1 / (8 * np.abs(s) ** 3)) + \
        np.sin(th) * (3 * np.cos(th / 2) / (16 * np.abs(s) ** 3 * s))

def FJ_gaps(N, g):
    """F_i (i=1..N-1) and Jacobian wrt g_1..g_{N-1}; g has length N."""
    a = np.concatenate([[0.0], np.cumsum(g)[:-1]])
    F = np.zeros(N - 1); J = np.zeros((N - 1, N - 1))
    for i in range(N):
        for j in range(N):
            if i == j: continue
            d = a[j] - a[i]
            if i < N - 1: F[i] += f_pt(d)
            # d(alpha_j-alpha_i)/dg_k = 1{k<j} - 1{k<i} for k=1..N-1 (0-based k<N-1)
            for k in range(N - 1):
                coef = (1.0 if k < j else 0.0) - (1.0 if k < i else 0.0)
                if coef and i < N - 1:
                    J[i, k] += fp_pt(d) * coef
    return F, J

class PolishError(Exception):
    pass

def polish(N, gaps):
    g = np.array(gaps, float)
    if not np.all(np.isfinite(g)) or np.any(g <= 0) or g.sum() <= 0:
        raise PolishError("non-finite or non-positive starting gaps")
    g = g * (2 * np.pi / g.sum())
    for _ in range(60):
        F, J = FJ_gaps(N, g)
        if not (np.all(np.isfinite(F)) and np.all(np.isfinite(J))):
            raise PolishError("non-finite F or Jacobian")
        if np.max(np.abs(F)) < 1e-14: break
        try:
            step = np.linalg.solve(J, F)
        except np.linalg.LinAlgError as e:
            raise PolishError(f"singular Jacobian: {e}")
        if not np.all(np.isfinite(step)) or np.max(np.abs(step)) > 1.0:
            raise PolishError("diverging Newton step")
        g[:N-1] -= step; g[N-1] = 2 * np.pi - g[:N-1].sum()
        if np.any(g <= 0):
            raise PolishError("Newton left the positive-gap region")
    else:
        raise PolishError("Newton did not converge in 60 iterations")
    F, _ = FJ_gaps(N, g)
    return g, float(np.max(np.abs(F)))

def transforms(gaps):
    g = list(gaps); out = []
    for seq in (g, g[::-1]):
        for k in range(len(g)):
            out.append(np.array(seq[k:] + seq[:k]))
    return out

def canon_dist(g1, g2):
    return min(float(np.max(np.abs(np.array(g1) - t))) for t in transforms(g2))

def box_gaps(kind, N, box):
    lo = np.array(box["lo"]); hi = np.array(box["hi"]); c = (lo + hi) / 2
    if kind == "solver":
        return np.concatenate([c, [2 * np.pi - c.sum()]])
    a = np.concatenate([[0.0], c])
    return np.concatenate([np.diff(a), [2 * np.pi - a[-1]]])

BOX_MARGIN = 1e-9  # rad; see AMENDMENT_IDENTIFY.md

def root_in_box(kind, N, box, gaps):
    """Polished root back in the box's own variables, with margin."""
    if kind == "solver":
        x = gaps[:N-1]
    else:
        x = np.cumsum(gaps)[:N-1]
    lo = np.array(box["lo"]) - BOX_MARGIN
    hi = np.array(box["hi"]) + BOX_MARGIN
    return bool(np.all(x >= lo) and np.all(x <= hi))

def identify_one(kind, N, result, tol, resid_tol):
    roots = []; polish_failed = 0; outside_box = 0
    for box in result["certified_boxes"]:
        try:
            g, resid = polish(N, box_gaps(kind, N, box))
        except PolishError:
            polish_failed += 1
            continue
        if not root_in_box(kind, N, box, g):
            outside_box += 1
        roots.append({"gaps": g, "residual": resid})
    clusters = []
    for r in roots:
        for cl in clusters:
            if canon_dist(r["gaps"], cl[0]["gaps"]) <= tol:
                cl.append(r); break
        else:
            clusters.append([r])
    reps = [cl[0]["gaps"] for cl in clusters]
    min_sep = None
    for i in range(len(reps)):
        for j in range(i + 1, len(reps)):
            d = canon_dist(reps[i], reps[j])
            min_sep = d if min_sep is None else min(min_sep, d)
    return {
        "status": result["status"], "decisions": result["decisions"],
        "certified_boxes": len(result["certified_boxes"]),
        "undecided_count": result.get("undecided_count", len(result.get("undecided_boxes", []))),
        "undecided_volume_fraction": result.get("undecided_volume_fraction"),
        "max_polish_residual": max((r["residual"] for r in roots), default=None),
        "residual_ok": all(r["residual"] < resid_tol for r in roots),
        "classes": len(clusters),
        "min_inter_class_distance_rad": min_sep,
        "polish_failed": polish_failed,
        "outside_box": outside_box,
        "ambiguous": bool((min_sep is not None and min_sep <= 100 * tol)
                          or polish_failed > 0 or outside_box > 0),
        "representatives_deg": [
            {"boxes": len(cl), "gaps_deg": [float(np.degrees(x)) for x in cl[0]["gaps"]]}
            for cl in clusters],
    }

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--solver"); ap.add_argument("--reader")
    ap.add_argument("--inputs", default=os.path.join(os.path.dirname(__file__), "PLAN_INPUTS.json"))
    ap.add_argument("--out")
    args = ap.parse_args()
    inputs = json.load(open(args.inputs))
    ident = inputs["identification"]
    tol = ident["cluster_tolerance_rad"]; resid_tol = ident["polish_residual_tolerance"]
    report = {"N": args.n, "evidence_grade": "DIAGNOSTIC_ONLY", "candidate_free": True}
    for name, path in (("solver", args.solver), ("reader", args.reader)):
        if path:
            report[name] = identify_one(name, args.n, json.load(open(path)), tol, resid_tol)
    text = json.dumps(report, indent=1, ensure_ascii=False)
    if args.out:
        with open(args.out, "w") as fh: fh.write(text + "\n")
    print(text)
