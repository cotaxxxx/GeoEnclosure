#!/usr/bin/env python3
"""Artificial-input tests (PLAN.md section 4). Run before production.

1. Known-answer problems: solver on N=3 (3 classes), and solver and
   reader on N=4 (3 classes including the square), must certify exactly
   the known classes.
2. Wrong count detection: identification with one candidate removed must
   report an unmatched cluster.
3. Dropped-leaf detection: removing one leaf from the ledger must be
   caught by the tree-completeness check.
4. Label-swap detection: swapping two candidate labels' gap data must
   make identification fail to match the swapped classes as labelled
   (the check verifies that identification uses the gap data, not labels:
   after swapping gap data between labels, the identified label set for
   the affected clusters must change accordingly / not silently pass
   with the original assignment).

Exit 0 iff all pass.
"""
import copy, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import identify as ident


def ledger_tree_ok(path):
    """Every bisected node has exactly 2 children in the ledger; every
    non-root node's parent is present and bisected."""
    nodes = {}
    children = {}
    with open(path) as fh:
        for line in fh:
            rec = json.loads(line)
            nodes[rec["id"]] = rec
            children.setdefault(rec["parent"], []).append(rec["id"])
    for nid, rec in nodes.items():
        if rec["status"] == "bisected":
            if len(children.get(nid, [])) != 2:
                return False
        if rec["parent"] != -1:
            if rec["parent"] not in nodes:
                return False
            if nodes[rec["parent"]]["status"] != "bisected":
                return False
    return True


def main():
    inputs = json.load(open(os.path.join(HERE, "PLAN_INPUTS.json")))
    candidates3 = inputs["candidates_rad"]["3_artificial"]
    ok = True
    with tempfile.TemporaryDirectory() as td:
        outdir = os.path.join(td, "n3_solver")
        r = subprocess.run([sys.executable, "-B", os.path.join(HERE, "solver.py"),
                            "--n", "3", "--outdir", outdir],
                           capture_output=True, text=True)
        print(r.stdout.strip())
        if r.returncode != 0:
            print("TEST1 FAIL: solver N=3 exit", r.returncode, r.stderr[-500:])
            return 1
        result = json.load(open(os.path.join(outdir, "result.json")))
        report = ident.identify(3, result, None, candidates3)
        labels = report["solver"]["classes_identified"]
        unmatched = report["solver"]["unmatched_clusters"]
        t1 = labels == sorted(c["label"] for c in candidates3) and unmatched == 0 \
            and report["solver"]["undecided_boxes"] == 0
        print("TEST1 known-answer N=3:", "PASS" if t1 else f"FAIL labels={labels} unmatched={unmatched}")
        ok = ok and t1

        # Test 2: remove one candidate -> unmatched cluster must appear
        reduced = [c for c in candidates3 if c["label"] != "triangle"]
        report2 = ident.identify(3, result, None, reduced)
        t2 = report2["solver"]["unmatched_clusters"] >= 1
        print("TEST2 wrong-count detection:", "PASS" if t2 else "FAIL")
        ok = ok and t2

        # Test 3: drop one leaf from ledger -> tree check must fail
        ledger_path = os.path.join(outdir, "ledger.jsonl")
        t3a = ledger_tree_ok(ledger_path)
        lines = open(ledger_path).read().splitlines()
        leaf_idx = next(i for i, ln in enumerate(lines)
                        if json.loads(ln)["status"] in ("excluded", "certified"))
        broken = os.path.join(td, "broken_ledger.jsonl")
        with open(broken, "w") as fh:
            fh.write("\n".join(ln for i, ln in enumerate(lines) if i != leaf_idx) + "\n")
        t3 = t3a and not ledger_tree_ok(broken)
        print("TEST3 dropped-leaf detection:", "PASS" if t3 else "FAIL")
        ok = ok and t3

        # Test 4: swap gap data between two labels -> identified labels for
        # those clusters must follow the data (i.e. change), proving the
        # identification is not label-driven.
        swapped = copy.deepcopy(candidates3)
        swapped[0]["gaps"], swapped[1]["gaps"] = swapped[1]["gaps"], swapped[0]["gaps"]
        report4 = ident.identify(3, result, None, swapped)
        # With swapped data, the equilateral cluster now matches the label
        # that received equilateral gaps ("type-A3"), and vice versa; the
        # label set is the same, so instead check per-cluster assignment
        # changed: find cluster whose gaps are ~2.094 and see its label.
        def equilateral_label(rep):
            for e in rep["solver"]["clusters"]:
                if all(abs((e["gap_lo"][k] + e["gap_hi"][k]) / 2 - 2.0943951) < 0.01
                       for k in range(3)):
                    return e["identified"]
            return None
        t4 = equilateral_label(report) == "triangle" and \
            equilateral_label(report4) == "type-A3"
        print("TEST4 label-swap detection:", "PASS" if t4 else "FAIL")
        ok = ok and t4

        # Test 5: known-answer N=4 with solver and reader (square included)
        candidates4 = inputs["candidates_rad"]["4"]
        results4 = {}
        t5 = True
        for prog, key in (("solver.py", "solver"), ("reader.py", "reader")):
            out4 = os.path.join(td, f"n4_{key}")
            r = subprocess.run([sys.executable, "-B", os.path.join(HERE, prog),
                                "--n", "4", "--outdir", out4],
                               capture_output=True, text=True)
            print(r.stdout.strip())
            if r.returncode != 0:
                t5 = False
                break
            results4[key] = json.load(open(os.path.join(out4, "result.json")))
        if t5:
            rep5 = ident.identify(4, results4["solver"], results4["reader"],
                                  candidates4)
            want = sorted(c["label"] for c in candidates4)
            t5 = rep5["solver"]["classes_identified"] == want \
                and rep5["reader"]["classes_identified"] == want \
                and rep5["solver"]["unmatched_clusters"] == 0 \
                and rep5["reader"]["unmatched_clusters"] == 0 \
                and rep5["solver"]["undecided_boxes"] == 0 \
                and rep5["reader"]["undecided_boxes"] == 0
        print("TEST5 known-answer N=4 solver+reader:", "PASS" if t5 else "FAIL")
        ok = ok and t5

        # Test 6: regression for the v3 centre bug (hexagon box)
        r = subprocess.run([sys.executable, "-B",
                            os.path.join(HERE, "regression_center_bug.py")],
                           capture_output=True, text=True)
        print(r.stdout.strip())
        t6 = r.returncode == 0
        print("TEST6 centre-bug regression:", "PASS" if t6 else "FAIL")
        ok = ok and t6

    print("ARTIFICIAL", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
