"""Entrance check (once only): zero-load mountain certificate.

Box X = [-0.005, 0.005] x [0.19, 0.21] in (x, y), load P = (0, 0).
Both implementations must give Krawczyk K(X) strictly inside X.
Reader box in (u, v) = (2x, y/2): u in [-0.01, 0.01], v in [0.095, 0.105].
Run once; if it fails, do not rerun without Judge approval (PLAN.md).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reader
import solver


def inside(k, box):
    return (k is not None and k[0][0] > box[0] and k[0][1] < box[1]
            and k[1][0] > box[2] and k[1][1] < box[3])


def main():
    box_xy = (-0.005, 0.005, 0.19, 0.21)
    box_uv = (-0.01, 0.01, 0.095, 0.105)
    k_solver = solver.scalar_krawczyk(box_xy, (0.0, 0.0), (0.0, 0.0))
    k_reader = reader.scalar_krawczyk(box_uv, (0.0, 0.0), (0.0, 0.0))
    result = {
        "entrance": "zero-load mountain, P=(0,0)",
        "box_xy": box_xy,
        "box_uv": box_uv,
        "k_solver": k_solver,
        "k_reader": k_reader,
        "solver_inside": inside(k_solver, box_xy),
        "reader_inside": inside(k_reader, box_uv),
    }
    result["pass"] = result["solver_inside"] and result["reader_inside"]
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "entrance_result.json")
    with open(out, "w") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
