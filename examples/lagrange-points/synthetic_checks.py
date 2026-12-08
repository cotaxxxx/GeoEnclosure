#!/usr/bin/env python3
"""Tiny artificial checks only. Never call the Lagrange model functions.

Artificial parameter lambda, affine/polynomial equations, and mock ledgers
exercise arithmetic and recording. All temporary fake runs are deleted.
"""
from __future__ import annotations

import ast
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src.intervals import I, IntervalError, UndefinedInterval, round_binary, sqrt_endpoint
from src.certificates import krawczyk_record, contract_scalar
import run_case
import verify_certificate as reader


def expect(exception, action):
    try:
        action()
    except exception:
        return
    raise AssertionError("expected " + exception.__name__)


def arithmetic_checks():
    examples = [F(0), F(1, 3), F(-1, 7), F(17, 19), F(-101, 13),
                F(1, 1 << 160), F((1 << 150)+1, 7)]
    for value in examples:
        lo, hi = round_binary(value), round_binary(value, True)
        assert lo <= value <= hi
        assert round_binary(lo) == lo and round_binary(hi, True) == hi
        assert reader.directed128(value, False) == lo and reader.directed128(value, True) == hi
    pairs = [(F(-3, 7), F(5, 9)), (F(1, 11), F(4, 3)), (F(-8, 3), F(-5, 4))]
    for a, b in pairs:
        left = I(a, b)
        exact = reader.R(a, b)
        for c, d in pairs:
            right = I(c, d)
            other = reader.R(c, d)
            for computed, correct in [(left+right, exact+other), (left-right, exact-other),
                                      (left*right, exact*other)]:
                assert computed.lo <= correct.a <= correct.b <= computed.hi
            if not right.contains_zero():
                computed, correct = left/right, exact/other
                assert computed.lo <= correct.a <= correct.b <= computed.hi
        squared = left.square()
        correct = exact.squared()
        assert squared.lo <= correct.a <= correct.b <= squared.hi
    for value in (F(0), F(2), F(7, 3), F(1, 1 << 300), F(1 << 256)):
        lo, hi = sqrt_endpoint(value), sqrt_endpoint(value, True)
        assert lo >= 0 and lo*lo <= value <= hi*hi
        independent = reader.R(value).sqrt()
        assert independent.a**2 <= value <= independent.b**2
    expect(TypeError, lambda: I(0.25))
    expect(UndefinedInterval, lambda: I(1)/I(-1, 1))
    expect(UndefinedInterval, lambda: I(-1, 2).sqrt())
    expect(IntervalError, lambda: I(0, 1).intersect(I(2, 3)))
    expect(reader.InvalidCertificate, lambda: reader.R(0.25))
    return {"rounding_inputs": len(examples), "interval_pairs": len(pairs)**2,
            "sqrt_inputs": 5, "rejection_cases": 5}


def artificial_krawczyk_checks():
    # Synthetic map (2(x-lambda),3(y+lambda)); not the physical problem.
    xy = ((F(-1), F(1)), (F(-1), F(1)))
    center = (F(0), F(0))
    C = ((F(1, 2), F(0)), (F(0), F(1, 3)))
    values = (I(F(-1, 8), F(1, 8)), I(F(-3, 16), F(3, 16)))
    J = ((I(2), I(0)), (I(0), I(3)))
    record = krawczyk_record(xy, center, C, values, J)
    assert all(record["checks"].values())
    images, q = reader.assemble_krawczyk([reader.R(*v) for v in xy], center, C,
                    [reader.R(v.lo, v.hi) for v in values],
                    [[reader.R(v.lo, v.hi) for v in row] for row in J])
    assert q == 0 and all(z.a == F(-1, 16) and z.b == F(1, 16) for z in images)
    # Synthetic cubic x+x^3-lambda, y with lambda in [-1/32,1/32].
    cubic = krawczyk_record(((F(-1, 4), F(1, 4)), (F(-1), F(1))), center,
                           ((F(1), F(0)), (F(0), F(1))),
                           (I(F(-1, 32), F(1, 32)), I(0)),
                           ((I(1, F(19, 16)), I(0)), (I(0), I(1))))
    assert all(cubic["checks"].values())
    outside = krawczyk_record(xy, center, C, (I(10), I(0)), J)
    assert not outside["checks"]["strict_interior"]
    singular = krawczyk_record(xy, center, ((F(0), F(0)), (F(0), F(1))), values, J)
    assert not singular["checks"]["invertible"]
    history = []
    narrowed = contract_scalar((F(-1), F(1)), (F(-1, 16), F(1, 16)),
                               lambda x, p: x-p, lambda x, p: I(1), history=history)
    assert narrowed == (F(-1, 16), F(1, 16)) and len(history) == 24
    failed = []
    expect(IntervalError, lambda: contract_scalar((F(-1, 8), F(1, 8)), (F(0), F(1)),
               lambda x, p: I(2), lambda x, p: I(1), history=failed))
    assert len(failed) == 1 and failed[0]["status"] == "FAILED"
    # Independent replay of all 24 artificial Newton steps, including a
    # nondyadic parameter and the preregistered inflation formula.
    parameter = (F(-1, 7), F(1, 11))
    trace = []
    endpoint = contract_scalar((F(-1), F(1)), parameter,
                 lambda x, p: 2*x-p, lambda x, p: I(2), history=trace)
    padding = max((endpoint[1]-endpoint[0])/8, F(1, 1 << 32))
    expanded = (max(F(-1), endpoint[0]-padding), min(F(1), endpoint[1]+padding))
    fixture = {"newton": trace, "box": [list(map(str, expanded))],
               "inflation": {"amount": str(padding), "contracted_x": list(map(str, endpoint)),
                             "expanded_x": list(map(str, expanded))}}
    evaluator = lambda x, p: (2*x-p, reader.D(2))
    reader.verify_newton_protocol(fixture, [reader.R(-1, 1)], reader.R(*parameter), evaluator)
    altered = json.loads(json.dumps(fixture))
    altered["newton"][4]["center"] = "0"
    expect(reader.InvalidCertificate, lambda: reader.verify_newton_protocol(
        altered, [reader.R(-1, 1)], reader.R(*parameter), evaluator))
    expect(reader.InvalidCertificate, lambda: reader.compare_stored_interval(
        reader.R(0, 1), ["0", "0"], "artificial understated interval"))
    return {"synthetic_maps": 2, "negative_krawczyk_cases": 2,
            "newton_rounds": len(history), "empty_newton_preserved": True,
            "independent_nondyadic_trace_replay": True, "trace_and_enclosure_tampering_rejected": True}


class FakeProblemError(Exception):
    pass


def fake_producer(mode="split"):
    def roots(slab, parameter, check, emit=None):
        result = []
        for label in ("L1", "L2", "L3", "L4", "L5"):
            check()
            row = {"id": "slab%04d/%s" % (slab, label), "slab": slab, "root": label,
                   "status": "UNRESOLVED" if mode == "root_failure" and label == "L1" else "CERTIFIED",
                   "artificial_fixture": True}
            if row["status"] == "UNRESOLVED":
                row["reason"] = "synthetic root failure"
            if emit:
                emit(row)
            result.append(row)
        return result
    def classify(box, variant):
        if variant == "common":
            return None
        if mode == "contradiction":
            raise FakeProblemError("synthetic contradiction")
        if mode == "undecided" or box[0][1]-box[0][0] > 2:
            return None
        # Artificial scalar x-10 has a strictly negative range on this box.
        return {"kind": "SIGN", "evidence": {"method": "ARTIFICIAL_x_minus_10",
                "interval": [str(box[0][0]-10), str(box[0][1]-10)],
                "orientation": -1, "positive_lower": str(10-box[0][1])}}
    return SimpleNamespace(prepare_roots=roots, classify_box=classify,
                           root_tube_match=lambda box, certs: None,
                           undefined_errors=(), inconsistent_errors=(FakeProblemError,))


def artificial_leaf(kind, box, evidence, variant, roots):
    if kind == "SIGN":
        assert evidence["method"] == "ARTIFICIAL_x_minus_10"
        reader.verify_positive(box[0]-10, evidence)
    elif kind in ("UNPROCESSED", "UNRESOLVED"):
        assert evidence.get("reason")
    else:
        raise AssertionError("unexpected artificial leaf")


def ledger_checks():
    # Parameter [0,1] is deliberately not the physical mu range.
    slab = ((F(-2), F(2)), (F(-2), F(2)), (F(0), F(1)))
    budget = {"cpu_seconds": 5, "wall_seconds": 5, "max_evaluated_boxes": 20,
              "max_depth": 3, "drain_seconds": 5}
    identity = {"production_run": False, "input_sha256": "ARTIFICIAL_ONLY"}
    outcomes = {}
    with tempfile.TemporaryDirectory(prefix="lagrange-artificial-") as temporary:
        base = Path(temporary)
        cases = [
            ("covered", "split", {}, None, "COVERED"),
            ("budget", "split", {"max_evaluated_boxes": 1}, None, "BUDGET"),
            ("depth", "undecided", {"max_depth": 0}, None, "UNRESOLVED"),
            ("root_failure", "root_failure", {}, None, "UNRESOLVED"),
            ("contradiction", "contradiction", {}, None, "INCONSISTENT"),
            ("interrupted", "split", {}, lambda: True, "PARTIAL"),
        ]
        for name, mode, override, stopped, expected in cases:
            result = run_case.run_engine(base/name, "naive", [slab], {**budget, **override},
                                        fake_producer(mode), identity, {"synthetic": True}, stopped)
            assert result["status"] == expected, (name, result)
            assert result["compact_volume"] == result["terminal_volume"] == "16"
            assert result["coverage_accounting_complete"] is True
            counts, volumes, total, failed = reader.check_ledger(base/name/"SIGN_LEDGER.jsonl",
                       [reader.R(0, 1)], "naive", {}, lambda: None, artificial_leaf,
                       max_depth=result["budgets"]["max_depth"])
            assert total == "16" and volumes == result["volumes_by_kind"]
            assert all(result["counts"][key] == value for key, value in counts.items())
            assert len(failed) == result["counts"]["root_failed_slabs"]
            reader.verify_result_hashes(base/name)
            reader.verify_budget_record(result, counts, failed)
            outcomes[name] = expected
        original = (base/"covered"/"SIGN_LEDGER.jsonl").read_text().splitlines()
        # Same volume is not enough: a corrupted child path must be rejected.
        corrupt = json.loads(original[1])
        corrupt["path"] = "1"
        bad = base/"bad.jsonl"
        bad.write_text(original[0]+"\n"+json.dumps(corrupt)+"\n"+original[2]+"\n")
        expect(reader.InvalidCertificate, lambda: reader.check_ledger(bad, [reader.R(0, 1)],
                   "naive", {}, lambda: None, artificial_leaf))
        bad.write_text(original[0]+"\n"+original[1]+"\n")
        expect(reader.IncompleteCertificate, lambda: reader.check_ledger(bad, [reader.R(0, 1)],
                   "naive", {}, lambda: None, artificial_leaf))
        bad.write_text(original[0]+"\n"+original[1]+"\n"+original[2][:-4])
        expect(reader.IncompleteCertificate, lambda: reader.check_ledger(bad, [reader.R(0, 1)],
                   "naive", {}, lambda: None, artificial_leaf))
        shallow = json.loads(original[1])
        shallow.update(kind="UNRESOLVED", evidence={"reason": "NO_STRICT_CERTIFICATE"})
        bad.write_text(original[0]+"\n"+json.dumps(shallow)+"\n"+original[2]+"\n")
        expect(reader.InvalidCertificate, lambda: reader.check_ledger(bad, [reader.R(0, 1)],
                   "naive", {}, lambda: None, artificial_leaf))
        draining = json.loads(original[1])
        draining.update(kind="UNPROCESSED", evidence={"reason": "BUDGET"})
        bad.write_text(original[0]+"\n"+json.dumps(draining)+"\n"+original[2]+"\n")
        expect(reader.InvalidCertificate, lambda: reader.check_ledger(bad, [reader.R(0, 1)],
                   "naive", {}, lambda: None, artificial_leaf))
        # A forged positive margin and a changed result file fail closed.
        expect(reader.InvalidCertificate, lambda: reader.verify_positive(reader.R(-12, -8),
               {"orientation": -1, "interval": ["-12", "-8"], "positive_lower": "9"}))
        with (base/"covered"/"RUN.json").open("a") as handle:
            handle.write(" ")
        expect(reader.InvalidCertificate, lambda: reader.verify_result_hashes(base/"covered"))
    return {"mock_outcomes": outcomes, "tampering_or_torn_record_checks": 7,
            "artificial_parameter": ["0", "1"], "temporary_results_deleted": True}


def independent_source_checks():
    path = ROOT/"verify_certificate.py"
    tree = ast.parse(path.read_text())
    permitted = {"__future__", "argparse", "collections", "fractions", "hashlib", "json",
                 "math", "pathlib", "re", "signal", "sys", "time"}
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert imported <= permitted
    for source in ROOT.rglob("*.py"):
        if "build" not in source.relative_to(ROOT).parts:
            ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
    return {"checker_imports": sorted(imported), "producer_imports_in_checker": False}


def main():
    wall, cpu = time.monotonic(), time.process_time()
    report = {"schema": 1, "status": "PASS", "scope": "ARTIFICIAL_ONLY",
              "role": "INDEPENDENT_CHECK", "evidence_grade": "DIAGNOSTIC_ONLY",
              "production_evaluations": 0, "research_pc_used": False,
              "arithmetic": arithmetic_checks(), "root_algebra": artificial_krawczyk_checks(),
              "ledger": ledger_checks(), "source": independent_source_checks()}
    report.update(cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
