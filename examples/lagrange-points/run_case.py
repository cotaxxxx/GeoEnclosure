"""Run one frozen Lagrange variant after external audit and execution approval.

Importing this module does not import or evaluate the physical problem.
The injectable engine exists solely for small artificial ledger tests.
"""

import argparse
import json
import platform
import re
import signal
import sys
import time
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

from src.ledger import (
    BudgetClock, LedgerWriter, RunStopped, box_json, canonical_fraction, json_line,
    node_id, parse_box, sha256_file, split_box, verify_manifest, volume, worse_status,
    write_json, write_result_manifest,
)

ROOT = Path(__file__).resolve().parent
ROOT_LABELS = ("L1", "L2", "L3", "L4", "L5")


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def add_approval_arguments(parser):
    parser.add_argument("--bundle-commit", required=True)
    parser.add_argument("--chat-audit", required=True)
    parser.add_argument("--judge-approval", required=True)
    parser.add_argument("--nonconcurrency-declaration", required=True)


def approval_record(args):
    commits = (args.bundle_commit, args.chat_audit, args.judge_approval)
    if (any(re.fullmatch("[0-9a-f]{40}", value) is None for value in commits)
            or len(set(commits)) != 3 or not args.nonconcurrency_declaration.strip()):
        raise ValueError("three distinct full commit SHAs and an operator declaration are required")
    return {"bundle_commit": args.bundle_commit, "chat_audit_commit": args.chat_audit,
            "judge_execution_commit": args.judge_approval,
            "nonconcurrency_declaration": args.nonconcurrency_declaration.strip(),
            "operator_checks_required": True}


def frozen_inputs(directory=ROOT):
    directory = Path(directory)
    files = verify_manifest(directory)
    required = {"PLAN_INPUTS.json", "run_case.py", "run_comparison.py", "src/ledger.py",
                "src/intervals.py", "src/problem.py", "src/certificates.py"}
    if not required <= files:
        raise ValueError("bundle manifest is missing required production sources")
    raw = (directory / "PLAN_INPUTS.json").read_bytes()
    plan = json.loads(raw)
    receipt = json.loads((directory / "build/BUILD.json").read_text(encoding="utf-8"))
    input_hash = sha256_file(directory / "PLAN_INPUTS.json")
    manifest_hash = sha256_file(directory / "SHA256SUMS.txt")
    if (plan["role"] != "INDEPENDENT_CHECK" or plan["variants"] != ["naive", "geo"]
            or receipt["status"] != "PASS" or receipt["role"] != "INDEPENDENT_CHECK"
            or receipt["input_sha256"] != input_hash
            or receipt["manifest_sha256"] != manifest_hash
            or receipt["local_validation"] != "ARTIFICIAL_ONLY"
            or receipt["production_evaluations"] != 0):
        raise ValueError("build/input identity does not match the frozen registration")
    for name, digest in receipt["source_sha256"].items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or sha256_file(directory / path) != digest:
            raise ValueError(f"build receipt source mismatch: {name}")
    return plan, {
        "production_run": True, "input_sha256": input_hash,
        "manifest_sha256": manifest_hash,
        "build_receipt_sha256": sha256_file(directory / "build/BUILD.json"),
        "build_receipt": receipt, "scope_commit": plan["scope_commit"],
        "analytic_lemmas": {"far_radius": plan["far_radius"], "near_radius": plan["near_radius"],
                            **plan["analytic_positive_witnesses"]},
    }


def initial_slabs(plan):
    """Construct the fixed rational initial partition; no physical evaluations."""
    compact = parse_box(plan["compact"])
    spec = plan["initial_partition"]
    cuts = list(map(canonical_fraction, spec["mu_band_breaks"]))
    count = spec["equal_slabs_per_band"]
    if (type(count) is not int or count <= 0 or cuts[0] != compact[2][0]
            or cuts[-1] != compact[2][1] or any(a >= b for a, b in zip(cuts, cuts[1:]))):
        raise ValueError("invalid fixed parameter bands")
    slabs = [compact[:2] + ((a + (b - a) * i / count,
                            a + (b - a) * (i + 1) / count),)
             for a, b in zip(cuts, cuts[1:]) for i in range(count)]
    if len(slabs) != spec["slab_count"]:
        raise ValueError("fixed parameter slab count mismatch")
    return slabs


def production_adapter():
    from src.certificates import prepare_roots, root_tube_match
    from src.intervals import IntervalError, UndefinedInterval
    from src.problem import classify_box
    return SimpleNamespace(prepare_roots=prepare_roots, root_tube_match=root_tube_match,
                           classify_box=classify_box, undefined_errors=(UndefinedInterval,),
                           inconsistent_errors=(IntervalError,))


def run_engine(output, variant, slabs, budget, producer, identity, approvals,
               stop_requested=None):
    """Shared DFS engine. Production CLI supplies only manifest-frozen inputs."""
    if variant not in {"naive", "geo"}:
        raise ValueError("unknown variant")
    output = Path(output)
    output.mkdir(parents=False, exist_ok=False)
    clock = BudgetClock(budget, stop_requested)
    started = utc_now()
    write_json(output / "RUN.json", {
        "schema": 1, "role": "INDEPENDENT_CHECK", "evidence_grade": "DIAGNOSTIC_ONLY",
        "variant": variant, "started_utc": started, "host": platform.node(),
        "python_version": sys.version, "identity": identity, "approvals": approvals,
        "budget": budget, "slab_count": len(slabs),
        "common_root_certificates_separately_costed": True,
    })
    ledger = LedgerWriter(output / "SIGN_LEDGER.jsonl")
    root_stream = (output / "ROOT_CERTIFICATES.jsonl").open("x", encoding="utf-8")
    frontier = [(i, "", box) for i, box in reversed(list(enumerate(slabs)))]
    target_volume = sum((volume(box) for box in slabs), Fraction(0))
    undefined = getattr(producer, "undefined_errors", ())
    inconsistent = getattr(producer, "inconsistent_errors", ())
    status, reason = "COVERED", "all initial slabs traversed"
    current_slab, certificates = None, []
    certificate_count = certified_roots = root_failed_slabs = interrupted_roots = 0
    emitted_root_ids = set()
    certified_by_slab = {}
    root_cpu = root_wall = 0.0
    stop_detail = None
    phase = "initialization"
    phase_cpu, phase_wall = clock.elapsed()

    try:
        while frontier:
            slab, path, box = frontier[-1]
            clock.ensure_box_budget()
            if slab != current_slab:
                current_slab = slab
                certificates = []
                phase = "root_preparation"
                phase_cpu, phase_wall = clock.elapsed()
                last_root_cpu, last_root_wall = phase_cpu, phase_wall

                def emit_certificate(cert):
                    nonlocal certificate_count, certified_roots, interrupted_roots
                    nonlocal last_root_cpu, last_root_wall
                    label = cert.get("root")
                    expected_id = f"slab{slab:04d}/{label}"
                    if (label not in ROOT_LABELS or cert.get("slab") != slab
                            or cert.get("id") != expected_id or expected_id in emitted_root_ids
                            or cert.get("status") not in {"CERTIFIED", "UNRESOLVED"}):
                        raise RunStopped("INCONSISTENT", "duplicate or invalid emitted root record")
                    cpu, wall = clock.elapsed()
                    row = dict(cert, cpu_seconds=cpu - last_root_cpu,
                               wall_seconds=wall - last_root_wall)
                    root_stream.write(json_line(row))
                    root_stream.flush()
                    emitted_root_ids.add(expected_id)
                    certificate_count += 1
                    certified_roots += cert.get("status") == "CERTIFIED"
                    interrupted_roots += cert.get("interrupted") is True
                    if cert.get("status") == "CERTIFIED":
                        certified_by_slab.setdefault(slab, set()).add(label)
                    last_root_cpu, last_root_wall = cpu, wall

                root_failure = None
                try:
                    certificates = producer.prepare_roots(slab, box[2], clock.check,
                                                          emit=emit_certificate)
                except undefined as exc:
                    root_failure = str(exc)
                finally:
                    cpu, wall = clock.elapsed()
                    root_cpu += cpu - phase_cpu
                    root_wall += wall - phase_wall
                clock.check()
                if root_failure is None:
                    if (not isinstance(certificates, list) or len(certificates) != 5
                            or any(not isinstance(cert, dict) for cert in certificates)
                            or [cert.get("root") for cert in certificates] != list(ROOT_LABELS)
                            or any(cert.get("slab") != slab for cert in certificates)
                            or any(cert.get("status") not in {"CERTIFIED", "UNRESOLVED"}
                                   for cert in certificates)):
                        raise RunStopped("INCONSISTENT", "invalid root certificate response")
                    if any(cert["status"] != "CERTIFIED" for cert in certificates):
                        root_failure = "one or more fixed root certificates failed"
                if root_failure is not None:
                    clock.check()
                    cpu, wall = clock.elapsed()
                    ledger.emit(slab, path, box, "UNRESOLVED",
                                {"reason": "ROOT_CERTIFICATE_FAILURE", "detail": root_failure},
                                cpu - phase_cpu, wall - phase_wall)
                    frontier.pop()
                    root_failed_slabs += 1
                    status = worse_status(status, "UNRESOLVED")
                    reason = "fixed root certificate failure or depth limit"
                    continue

            phase = "classification"
            phase_cpu, phase_wall = clock.elapsed()
            clock.admit_box()
            measurement_issue = None
            try:
                result = producer.classify_box(box, "common")
                clock.check()
                if result is None:
                    matched = producer.root_tube_match(box, certificates)
                    clock.check()
                    if matched is not None:
                        if matched not in {cert["id"] for cert in certificates}:
                            raise RunStopped("INCONSISTENT", "root tube names an unknown certificate")
                        result = {"kind": "ROOT_TUBE", "evidence": {"certificate_id": matched}}
                    else:
                        result = producer.classify_box(box, variant)
                        clock.check()
            except undefined as exc:
                result = None
                measurement_issue = {"status": "UNDEFINED_INTERVAL", "detail": str(exc)}
                clock.check()

            if result is None:
                evidence = {"reason": "NO_STRICT_CERTIFICATE", "measurement_issue": measurement_issue}
                if len(path) >= budget["max_depth"]:
                    kind = "UNRESOLVED"
                    status = worse_status(status, "UNRESOLVED")
                    reason = "fixed root certificate failure or depth limit"
                else:
                    kind = "SPLIT"
            else:
                if (not isinstance(result, dict) or "kind" not in result
                        or not isinstance(result.get("evidence"), dict)):
                    raise RunStopped("INCONSISTENT", "malformed classification response")
                kind, evidence = result["kind"], result["evidence"]
                if kind not in {"FAR", "NEAR_1", "NEAR_2", "ROOT_TUBE", "SIGN"}:
                    raise RunStopped("INCONSISTENT", "invalid classification response")
            children = split_box(box, len(path))[1] if kind == "SPLIT" else None
            clock.check()
            cpu, wall = clock.elapsed()
            ledger.emit(slab, path, box, kind, evidence, cpu - phase_cpu, wall - phase_wall)
            frontier.pop()
            if children is not None:
                frontier.extend(((slab, path + "1", children[1]),
                                 (slab, path + "0", children[0])))
        # The final append/flush is charged to this variant too. A complete
        # mathematical tree may still be a BUDGET outcome if that write crossed
        # the fixed limit; do not silently grant a last-row time extension.
        clock.check()
    except RunStopped as exc:
        status, reason = worse_status(status, exc.status), exc.reason
    except inconsistent as exc:
        status, reason = "INCONSISTENT", str(exc)
    except (OSError, ValueError, TypeError, KeyError, ArithmeticError) as exc:
        status, reason = worse_status(status, "PARTIAL"), f"{type(exc).__name__}: {exc}"
    cpu_seconds, wall_seconds = clock.elapsed()
    mathematical_work_ended = utc_now()
    # Decide from the exact snapshot stored below as well as the polling check.
    # Bookkeeping between the last poll and this reading can cross a deadline.
    if status in {"COVERED", "UNRESOLVED"}:
        if cpu_seconds >= budget["cpu_seconds"]:
            status, reason = "BUDGET", "CPU budget reached"
        elif wall_seconds >= budget["wall_seconds"]:
            status, reason = "BUDGET", "wall-clock budget reached"
    if frontier:
        slab, path, box = frontier[-1]
        stop_detail = {"id": node_id(slab, path), "phase": phase, "reason": reason}
    drain_start = time.monotonic()
    drain_deadline = drain_start + budget["drain_seconds"]

    def check_drain():
        if time.monotonic() >= drain_deadline:
            raise RunStopped("PARTIAL", "archival drain deadline reached")

    pending = list(reversed(frontier))
    drained = 0
    try:
        for slab, path, box in pending:
            check_drain()
            evidence = {"reason": status, "detail": reason, "not_used_for_certification": True}
            if stop_detail and node_id(slab, path) == stop_detail["id"]:
                evidence["interrupted_phase"] = stop_detail["phase"]
            ledger.emit(slab, path, box, "UNPROCESSED", evidence)
            drained += 1
    except (RunStopped, OSError) as exc:
        status, reason = worse_status(status, "PARTIAL"), str(exc)
    finally:
        ledger.close()
        root_stream.flush()
        root_stream.close()
    terminal_volume = sum(ledger.volumes.values(), Fraction(0))
    coverage_complete = drained == len(pending) and terminal_volume == target_volume
    if not coverage_complete:
        status, reason = worse_status(status, "PARTIAL"), "incomplete exact rectangular accounting"
    certified_slabs = sum(labels == set(ROOT_LABELS) for labels in certified_by_slab.values())
    all_certified = certified_slabs == len(slabs)
    if status == "COVERED" and (not all_certified or ledger.counts["unresolved"]
                                or ledger.counts["unprocessed"]):
        status, reason = "INCONSISTENT", "COVERED preconditions are missing"
    result = {
        "schema": 1, "role": "INDEPENDENT_CHECK", "evidence_grade": "DIAGNOSTIC_ONLY",
        "variant": variant, "status": status, "reason": reason,
        "production_run": identity.get("production_run", False),
        "counts": dict(ledger.counts, evaluated_boxes=clock.evaluated_boxes,
                       root_certificates=certificate_count, certified_roots=certified_roots,
                       certified_slabs=certified_slabs, root_failed_slabs=root_failed_slabs,
                       interrupted_roots=interrupted_roots),
        "volumes_by_kind": {name: str(value) for name, value in ledger.volumes.items()},
        "compact_volume": str(target_volume), "terminal_volume": str(terminal_volume),
        "coverage_accounting_complete": coverage_complete, "all_slabs_certified": all_certified,
        "cpu_seconds": cpu_seconds, "wall_seconds": wall_seconds,
        "root_preparation_cpu_seconds": root_cpu, "root_preparation_wall_seconds": root_wall,
        "drain_seconds": time.monotonic() - drain_start, "drain_limit_seconds": budget["drain_seconds"],
        "drain_time_recorded_before_final_small_metadata_and_manifest": True,
        "budgets": budget, "identity": identity, "approvals": approvals,
        "started_utc": started, "mathematical_work_ended_utc": mathematical_work_ended,
        "stop_detail": stop_detail, "independent_verification": "NOT_RUN",
        "producer_covered_requires_independent_check_and_chat_judge": True,
    }
    try:
        check_drain()
        write_json(output / "CHECKPOINT.json", {
            "status": status, "restart_authorized": False,
            "frontier": [{"id": node_id(slab, path), "slab": slab, "path": path,
                          "box": box_json(box)} for slab, path, box in pending],
            "frontier_rows_saved": drained, "stop_detail": stop_detail,
        })
        write_json(output / "RESULT.json", result)
        write_result_manifest(output, check_drain)
        check_drain()
    except (RunStopped, OSError) as exc:
        result.update(status=worse_status(status, "PARTIAL"), reason=str(exc),
                      result_manifest_complete=False)
        write_json(output / "RESULT.json", result, replace=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", required=True, choices=("naive", "geo"))
    parser.add_argument("--output", required=True, type=Path)
    add_approval_arguments(parser)
    args = parser.parse_args()
    approvals = approval_record(args)
    plan, identity = frozen_inputs()
    interrupted = [False]

    def stop(*_):
        interrupted[0] = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    result = run_engine(args.output.resolve(), args.variant, initial_slabs(plan), plan["budget"],
                        production_adapter(), identity, approvals, lambda: interrupted[0])
    print(json_line({"variant": args.variant, "status": result["status"],
                     "counts": result["counts"]}), end="")
    return 2 if result["status"] in {"INCONSISTENT", "PARTIAL"} else 0


if __name__ == "__main__":
    raise SystemExit(main())
