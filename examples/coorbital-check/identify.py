#!/usr/bin/env python3
"""Identify certified boxes with candidate classes (PLAN.md section 2/7).

Usage:
  python3 -B identify.py --n 6 --solver runs/n6_solver/result.json \
      --reader runs/n6_reader/result.json --out runs/n6_identification.json
Candidates come from PLAN_INPUTS.json. A cluster is identified only if
exactly one candidate matches (up to cyclic shift / reflection) within
tolerance; otherwise it is reported as unmatched (new-class candidate).
"""
import argparse, json, math, os, sys

TWO_PI = 2 * math.pi


def solver_gap_intervals(box):
    lo, hi = box["lo"], box["hi"]
    glo = lo + [max(0.0, TWO_PI - sum(hi))]
    ghi = hi + [TWO_PI - sum(lo)]
    return glo, ghi


def reader_gap_intervals(box):
    lo, hi = box["lo"], box["hi"]          # alpha_2..alpha_N bounds
    alo = [0.0] + lo
    ahi = [0.0] + hi
    glo, ghi = [], []
    N = len(lo) + 1
    for k in range(N - 1):
        glo.append(alo[k + 1] - ahi[k])
        ghi.append(ahi[k + 1] - alo[k])
    glo.append(TWO_PI - ahi[-1])
    ghi.append(TWO_PI - alo[-1])
    return glo, ghi


def transforms(gaps):
    N = len(gaps)
    out = []
    for seq in (gaps, gaps[::-1]):
        for k in range(N):
            out.append(seq[k:] + seq[:k])
    return out


def match(glo, ghi, candidates, tol):
    """Return list of candidate labels matching the gap-interval box."""
    hits = []
    for cand in candidates:
        cg = [float(x) for x in cand["gaps"]]
        for tr in transforms(cg):
            if all(glo[k] - tol <= tr[k] <= ghi[k] + tol for k in range(len(cg))):
                hits.append(cand["label"])
                break
    return hits


def cluster(boxes):
    """Cluster gap-interval boxes by overlap (union-find)."""
    n = len(boxes)
    parent = list(range(n))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a in range(n):
        for b in range(a + 1, n):
            glo_a, ghi_a = boxes[a]
            glo_b, ghi_b = boxes[b]
            if all(glo_a[k] <= ghi_b[k] and glo_b[k] <= ghi_a[k]
                   for k in range(len(glo_a))):
                parent[find(a)] = find(b)
    groups = {}
    for a in range(n):
        groups.setdefault(find(a), []).append(a)
    return list(groups.values())


def identify(N, solver_result, reader_result, candidates, tol=1e-6):
    report = {"N": N, "evidence_grade": "DIAGNOSTIC_ONLY"}
    for name, result, conv in (("solver", solver_result, solver_gap_intervals),
                               ("reader", reader_result, reader_gap_intervals)):
        if result is None:
            continue
        boxes = [conv(b) for b in result["certified_boxes"]]
        groups = cluster(boxes)
        entries = []
        labels = set()
        unmatched = 0
        for g in groups:
            # representative: intersection hull of the cluster (min lo, max hi)
            glo = [min(boxes[i][0][k] for i in g) for k in range(N)]
            ghi = [max(boxes[i][1][k] for i in g) for k in range(N)]
            hits = match(glo, ghi, candidates, tol)
            if len(hits) == 1:
                labels.add(hits[0])
                entries.append({"boxes": len(g), "identified": hits[0],
                                "gap_lo": glo, "gap_hi": ghi})
            else:
                unmatched += 1
                entries.append({"boxes": len(g), "identified": None,
                                "matching_candidates": hits,
                                "gap_lo": glo, "gap_hi": ghi})
        report[name] = {"status": result["status"],
                        "decisions": result["decisions"],
                        "certified_boxes": len(boxes),
                        "undecided_boxes": len(result["undecided_boxes"]),
                        "clusters": entries,
                        "classes_identified": sorted(labels),
                        "unmatched_clusters": unmatched}
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--solver")
    ap.add_argument("--reader")
    ap.add_argument("--inputs", default=os.path.join(os.path.dirname(__file__),
                                                      "PLAN_INPUTS.json"))
    ap.add_argument("--out")
    args = ap.parse_args()
    inputs = json.load(open(args.inputs))
    candidates = inputs["candidates_rad"][str(args.n)]
    tol = inputs["identification"]["match_tolerance_rad"]
    solver_result = json.load(open(args.solver)) if args.solver else None
    reader_result = json.load(open(args.reader)) if args.reader else None
    report = identify(args.n, solver_result, reader_result, candidates, tol)
    text = json.dumps(report, indent=1, ensure_ascii=False)
    if args.out:
        with open(args.out, "w") as fh:
            fh.write(text + "\n")
    print(text)
