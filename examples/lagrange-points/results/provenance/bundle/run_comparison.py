"""Serial naive/geo execution with identical frozen inputs and budgets.

A budget result never removes the second variant. An implementation failure or
operator interruption stops new work and preserves an explicit NOT_STARTED row.
"""

import argparse
import json
import signal
import subprocess
import sys
import time
from pathlib import Path

from run_case import ROOT, add_approval_arguments, approval_record, frozen_inputs, utc_now
from src.ledger import STATUSES, RunStopped, json_line, worse_status, write_json, write_result_manifest


def compare(output, approvals, plan, identity, command_factory=None):
    """The optional command factory is for artificial orchestration tests only."""
    output = Path(output)
    output.mkdir(parents=False, exist_ok=False)
    interrupted = [False]
    previous_handlers = {}

    def stop(*_):
        interrupted[0] = True

    for sig in (signal.SIGINT, signal.SIGTERM):
        previous_handlers[sig] = signal.signal(sig, stop)
    rows = []
    started = utc_now()
    stop_after_failure = None
    try:
        for variant in ("naive", "geo"):
            if interrupted[0] or stop_after_failure is not None:
                rows.append({"variant": variant, "status": "PARTIAL", "execution": "NOT_STARTED",
                             "reason": "operator interruption" if interrupted[0] else stop_after_failure})
                continue
            target = output / variant
            if command_factory is None:
                command = [
                    sys.executable, "-B", str(ROOT / "run_case.py"), "--variant", variant,
                    "--output", str(target), "--bundle-commit", approvals["bundle_commit"],
                    "--chat-audit", approvals["chat_audit_commit"],
                    "--judge-approval", approvals["judge_execution_commit"],
                    "--nonconcurrency-declaration", approvals["nonconcurrency_declaration"],
                ]
            else:
                command = command_factory(variant, target)
            before = time.monotonic()
            process = None
            forwarded_at = None
            try:
                with (output / (variant + ".log")).open("x", encoding="utf-8") as stream:
                    process = subprocess.Popen(command, cwd=ROOT, stdout=stream,
                                               stderr=subprocess.STDOUT, start_new_session=True)
                    while process.poll() is None:
                        if interrupted[0] and forwarded_at is None:
                            process.terminate()
                            forwarded_at = time.monotonic()
                        if (forwarded_at is not None
                                and time.monotonic() - forwarded_at >= plan["budget"]["drain_seconds"]):
                            process.kill()
                        try:
                            process.wait(timeout=0.25)
                        except subprocess.TimeoutExpired:
                            pass
                elapsed = time.monotonic() - before
                result_path = target / "RESULT.json"
                if result_path.is_file():
                    result = json.loads(result_path.read_text(encoding="utf-8"))
                    if result["variant"] != variant or result["status"] not in STATUSES:
                        raise ValueError("variant identity or status mismatch in saved result")
                    operational_status = (result["status"] if process.returncode == 0 else
                                          worse_status(result["status"], "PARTIAL"))
                    rows.append({"variant": variant, "status": operational_status,
                                 "producer_status": result["status"], "execution": "FINISHED",
                                 "result": f"{variant}/RESULT.json", "exit_status": process.returncode,
                                 "outer_wall_seconds": elapsed, "counts": result["counts"],
                                 "cpu_seconds": result["cpu_seconds"], "wall_seconds": result["wall_seconds"],
                                 "coverage_accounting_complete": result["coverage_accounting_complete"]})
                    if result["status"] in {"INCONSISTENT", "PARTIAL"} or process.returncode != 0:
                        stop_after_failure = f"{variant} ended with {result['status']} (exit {process.returncode})"
                else:
                    rows.append({"variant": variant, "status": "PARTIAL", "execution": "INCOMPLETE",
                                 "exit_status": process.returncode, "outer_wall_seconds": elapsed,
                                 "reason": "missing RESULT.json; preserve raw output"})
                    stop_after_failure = f"{variant} has no final result"
            except (OSError, ValueError, KeyError, TypeError) as exc:
                if process is not None and process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=plan["budget"]["drain_seconds"])
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                rows.append({"variant": variant, "status": "PARTIAL", "execution": "INCOMPLETE",
                             "reason": f"{type(exc).__name__}: {exc}"})
                stop_after_failure = str(exc)
    finally:
        for sig, handler in previous_handlers.items():
            signal.signal(sig, handler)
    result = {
        "schema": 1, "role": "INDEPENDENT_CHECK", "evidence_grade": "DIAGNOSTIC_ONLY",
        "status": worse_status(*(row["status"] for row in rows)), "variants": rows,
        "variant_order": ["naive", "geo"], "serial": True, "budgets_each": plan["budget"],
        "identity": identity, "approvals": approvals, "started_utc": started, "ended_utc": utc_now(),
        "common_root_certificates_separately_evaluated_and_costed": True,
        "comparison_execution_complete": all(row["execution"] == "FINISHED" for row in rows),
        "independent_verification": "NOT_RUN",
        "interpretation": "Shared root proofs and partitions; only the exclusion measurement differs.",
    }
    drain_deadline = time.monotonic() + plan["budget"]["drain_seconds"]

    def check_drain():
        if time.monotonic() >= drain_deadline:
            raise RunStopped("PARTIAL", "comparison archival deadline reached")

    write_json(output / "COMPARISON.json", result)
    try:
        write_result_manifest(output, check_drain)
    except (RunStopped, OSError) as exc:
        result.update(status=worse_status(result["status"], "PARTIAL"),
                      archival_error=str(exc), result_manifest_complete=False)
        write_json(output / "COMPARISON.json", result, replace=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    add_approval_arguments(parser)
    args = parser.parse_args()
    approvals = approval_record(args)
    plan, identity = frozen_inputs()
    result = compare(args.output.resolve(), approvals, plan, identity)
    print(json_line({"status": result["status"], "variants": result["variants"]}), end="")
    return 2 if result["status"] in {"INCONSISTENT", "PARTIAL"} else 0


if __name__ == "__main__":
    raise SystemExit(main())
