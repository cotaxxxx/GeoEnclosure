"""Compare solver and reader ledgers cell by cell; emit summary + SVG map.

Usage: python3 compare.py solver_case1.jsonl reader_case1.jsonl map_case1.svg
Disagreement between the two implementations is recorded, not resolved.
"""
import json
import sys
from collections import Counter

COLORS = {0: "#d9d9d9", 1: "#9ecae1", 2: "#6baed6", 3: "#3182bd",
          4: "#08519c", 5: "#08306b"}


def load(path):
    return {(r["i"], r["j"]): r for r in map(json.loads, open(path))}


def main():
    solver_path, reader_path, svg_path = sys.argv[1], sys.argv[2], sys.argv[3]
    a, b = load(solver_path), load(reader_path)
    keys = sorted(set(a) | set(b))
    disagreements = []
    for key in keys:
        ra, rb = a.get(key), b.get(key)
        if ra is None or rb is None:
            disagreements.append({"cell": key, "missing": "solver" if ra is None else "reader"})
        elif (ra["status"], ra["k"]) != (rb["status"], rb["k"]):
            disagreements.append({"cell": key,
                                  "solver": [ra["status"], ra["k"]],
                                  "reader": [rb["status"], rb["k"]]})
    summary = {
        "cells": len(keys),
        "solver_counts_by_k": dict(Counter(str(r["k"]) for r in a.values()
                                           if r["status"] == "decided")),
        "solver_undecided": sum(1 for r in a.values() if r["status"] != "decided"),
        "reader_counts_by_k": dict(Counter(str(r["k"]) for r in b.values()
                                           if r["status"] == "decided")),
        "reader_undecided": sum(1 for r in b.values() if r["status"] != "decided"),
        "solver_decisions": sum(r["decisions"] for r in a.values()),
        "reader_decisions": sum(r["decisions"] for r in b.values()),
        "disagreements": disagreements,
        "note": "前提つきの区間演算の診断。証明ではない。",
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))

    grid = int(max(max(i for i, _ in keys), max(j for _, j in keys)) + 1) if keys else 0
    cell = 8
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{grid*cell}" '
             f'height="{grid*cell}">']
    for (i, j), r in sorted(a.items()):
        if r["status"] == "decided":
            fill = COLORS.get(r["k"], "#08306b")
        else:
            fill = "#fdae6b"
        x, y = i * cell, (grid - 1 - j) * cell
        parts.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" '
                     f'fill="{fill}" stroke="white" stroke-width="0.5"/>')
    parts.append("</svg>")
    with open(svg_path, "w") as f:
        f.write("\n".join(parts))


if __name__ == "__main__":
    main()
