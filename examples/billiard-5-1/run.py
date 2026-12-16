#!/usr/bin/env python3
"""Preregistered runner for the primary billiard 5-1 bundle.

Use ``python -I /absolute/path/to/run.py ...``.  No production computation
is allowed outside the named research PC.  The smoke mode calls the cell
certifier on precisely the 24 preregistered cells and on no other cells.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import sys
import tempfile
import time


HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent.parent / "package"
sys.path[:0] = [str(HERE), str(PACKAGE)]

from geoenclosure import cover, enclose as en, ledger  # noqa: E402
from declarations import (  # noqa: E402
    MODELS,
    PINNED_COMMIT,
    PRECISION,
    PRODUCTION_BACKEND,
    make_header,
)


PREREG = HERE / "prereg"
RESEARCH_HOST = "daybreak-works"
UNDECIDED_REASONS = frozenset((
    "BOUNDARY", "SINGULARITY", "SIGN", "KRAWCZYK", "OVERLAP",
    "DEPTH", "INNER_LIMIT", "INCOMPLETE",
))


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def json_line(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False) + "\n"


def hex_commit(text):
    if re.fullmatch(r"[0-9a-fA-F]{40}", text) is None:
        raise argparse.ArgumentTypeError("expected exactly 40 hexadecimal digits")
    return text.lower()


def absolute_path(text):
    return Path(text).expanduser().resolve()


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def exact_fraction(value):
    """Preserve exact Box bounds on either backend without float conversion."""
    return Fraction(str(value))


def grid_bounds(domain):
    """Return the half-open integer index ranges represented by a native box.

    The mathematical parameter cells remain closed.  Integer ranges here
    identify which cells lie inside a node of the exact dyadic partition.
    Use Box.bounds, not rounded Interval endpoints, for this bookkeeping.
    """
    if domain.dim != 2:
        raise ValueError("the outer domain must have exactly two axes")
    (alo, ahi), (blo, bhi) = domain.bounds
    values = (
        exact_fraction(alo) * 640,
        exact_fraction(ahi) * 640,
        (exact_fraction(blo) + Fraction(1, 40)) * 1280,
        (exact_fraction(bhi) + Fraction(1, 40)) * 1280,
    )
    if any(value.denominator != 1 for value in values):
        raise ValueError("outer bisection did not preserve registered grid edges")
    il, ih, jl, jh = (value.numerator for value in values)
    if not (0 <= il < ih <= 64 and 0 <= jl < jh <= 64):
        raise ValueError("outer box lies outside the registered grid")
    return il, ih, jl, jh


def smoke_cells():
    """Read the one preregistered, common list of 24 integer cell pairs."""
    path = PREREG / "smoke_cells.json"
    raw = path.read_bytes()
    cells = json.loads(raw)
    if not isinstance(cells, list) or len(cells) != 24:
        raise ValueError("smoke_cells.json must be an array of exactly 24 pairs")
    result = []
    for pair in cells:
        if (not isinstance(pair, list) or len(pair) != 2
                or any(type(x) is not int or not 0 <= x < 64 for x in pair)):
            raise ValueError("invalid smoke cell: expected [i,j] with integers 0..63")
        result.append(tuple(pair))
    if len(set(result)) != 24:
        raise ValueError("smoke_cells.json contains a duplicate cell")
    return tuple(sorted(result)), sha256(raw)


def registered_header(model, backend):
    """Require exact agreement with previously committed header bytes."""
    header = make_header(model, backend)
    generated = ledger.header_bytes(header)
    path = PREREG / (model + "_" + backend + ".header.jsonl")
    registered = path.read_bytes()
    if generated != registered:
        raise ValueError("current header differs from preregistration: " + str(path))
    return header, generated, json.loads(generated)


def write_new_atomic(path, text):
    """Publish a complete UTF-8 file atomically, refusing to replace a file."""
    if path.exists():
        raise FileExistsError(str(path))
    fd, temporary = tempfile.mkstemp(prefix="." + path.name + ".",
                                      suffix=".tmp", dir=path.parent)
    temporary = Path(temporary)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        # Both files are on the same filesystem.  link() publishes the whole
        # completed inode and, unlike replace(), cannot overwrite an output.
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def publish_transcript(temporary, destination):
    if destination.exists():
        raise FileExistsError(str(destination))
    os.link(temporary, destination)
    temporary.unlink()


def check_certificate(certificate, invariant_error):
    """Fail closed on invalid kernel results and the required count identity."""
    if not isinstance(certificate, dict):
        raise TypeError("certify_cell must return a JSON-serializable dict")
    status = certificate.get("status")
    counts = certificate.get("counts")
    reason = certificate.get("reason")
    if not isinstance(reason, str):
        raise TypeError("certificate reason must be a string")
    if status == "COUNTED":
        if (not isinstance(counts, (tuple, list)) or len(counts) != 3
                or any(type(x) is not int or x < 0 for x in counts)):
            raise TypeError("COUNTED requires three nonnegative integer counts")
        n_e, n_h, n_i = counts
        if n_h != n_e + n_i or n_h < 1:
            raise invariant_error("n_h=n_e+n_i and n_h>=1 failed in runner")
    elif status == "UNDECIDED":
        if counts is not None:
            raise ValueError("UNDECIDED must have counts=null")
        if reason not in UNDECIDED_REASONS:
            raise ValueError("undeclared native undecided reason: " + reason)
    else:
        raise ValueError("kernel returned an unsupported status: " + str(status))
    # Check serializability now, before recording a successful decision.
    json_line(certificate)
    return status, counts, reason


def totals_record(value):
    return {
        "leaves": value.leaves,
        "leaf_fraction": str(value.leaf_fraction),
        "volume": str(value.volume),
        "volume_fraction": str(value.volume_fraction),
    }


def summary_record(summary):
    return {
        "calls": summary.calls,
        "budget": summary.budget,
        "ledger_sha256": summary.ledger_sha256,
        "claimed": totals_record(summary.claimed),
        "excluded": totals_record(summary.excluded),
        "undecided": totals_record(summary.undecided),
        "total": totals_record(summary.total),
    }


def failure_record(out, payload):
    """Keep failure evidence outside the possibly incomplete native output."""
    try:
        fd, path = tempfile.mkstemp(prefix=out.name + ".FAILED.",
                                    suffix=".json", dir=out.parent)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(json_line(payload))
        print("failure_record=" + str(path), file=sys.stderr, flush=True)
    except OSError:
        # Never replace the actual calculation or I/O error with this error.
        pass


def command_headers(args):
    out = absolute_path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / (args.model + "_" + args.backend + ".header.jsonl")
    with en.precision(PRECISION, backend=args.backend):
        encoded = ledger.header_bytes(make_header(args.model, args.backend))
    with path.open("xb") as stream:
        stream.write(encoded)
    print(json_line({"header": str(path), "sha256": sha256(encoded)}), end="")


def command_search(args):
    mode = args.command
    out = absolute_path(args.out)
    if out.exists():
        raise FileExistsError("output directory must be new: " + str(out))
    if mode == "full":
        if platform.node() != RESEARCH_HOST:
            raise RuntimeError("full run is allowed only on " + RESEARCH_HOST)
        if args.backend != PRODUCTION_BACKEND:
            raise ValueError("full run must use the registered production backend: "
                             + PRODUCTION_BACKEND)
        if args.judge_execution is None:
            raise ValueError("full run requires --judge-execution with 40 hex digits")
        selected = tuple((i, j) for i in range(64) for j in range(64))
        selection_digest = None
    else:
        selected, selection_digest = smoke_cells()
    selected_set = frozenset(selected)

    # Import only the positive bundle's local kernel after all mode guards.
    from kernel import InvariantError, certify_cell

    with en.precision(PRECISION, backend=args.backend):
        header, header_raw, header_data = registered_header(args.model, args.backend)
        out.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary_name = tempfile.mkstemp(
            prefix="." + out.name + ".certificate.", suffix=".partial.jsonl",
            dir=out.parent,
        )
        temporary = Path(temporary_name)
        start_utc = utc_now()
        start = time.perf_counter()
        start_cpu = time.process_time()
        rows = {}
        cell_seconds = []
        companion_header = {
            "type": "header",
            "format": "billiard-5-1-certificate/1",
            "model": args.model,
            "c": str(MODELS[args.model]),
            "backend": args.backend,
            "precision_bits": PRECISION,
            "package_commit": PINNED_COMMIT,
            "package_version": header_data["package_version"],
            "python_flint_version": header_data["python_flint_version"],
            "flint_version": header_data["flint_version"],
            "prereg_header_sha256": sha256(header_raw),
            "source_commit": args.source_commit,
            "source_commit_attestation": "operator-provided; see source hash manifest",
            "judge_execution": args.judge_execution if mode == "full" else None,
            "runmode": mode,
            "selected_cells": [list(pair) for pair in selected],
            "smoke_cells_sha256": selection_digest,
            "evidence_grade": "DIAGNOSTIC_ONLY",
            "native_probe_scope": (
                "The native writer evaluates fixed horizontal probes on every "
                "visited leaf, including unselected smoke regions. The cell "
                "certifier runs only on selected_cells."
            ),
        }
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as transcript:
                transcript.write(json_line(companion_header))
                transcript.flush()

                def classify(domain):
                    il, ih, jl, jh = grid_bounds(domain)
                    if mode == "smoke" and not any(
                            il <= i < ih and jl <= j < jh for i, j in selected):
                        return cover.UNDECIDED("INCOMPLETE")
                    # Six exact bisections in a precede six in b.  No adaptive
                    # outer parameter splitting is hidden in this driver.
                    if ih - il > 1:
                        return cover.SPLIT(0)
                    if jh - jl > 1:
                        return cover.SPLIT(1)
                    key = (il, jl)
                    if key not in selected_set or key in rows:
                        raise ValueError("unselected or duplicate kernel invocation")
                    cell_start = time.perf_counter()
                    certificate = certify_cell(il, jl, args.model, args.backend)
                    elapsed = time.perf_counter() - cell_start
                    status, counts, reason = check_certificate(certificate, InvariantError)
                    transcript.write(json_line({
                        "type": "cell", "i": il, "j": jl,
                        "elapsed_seconds": elapsed, "certificate": certificate,
                    }))
                    transcript.flush()
                    cell_seconds.append(elapsed)
                    rows[key] = (il, jl, status,
                                 *(counts if counts is not None else ("", "", "")),
                                 reason)
                    print("progress=" + str(len(rows)) + "/" + str(len(selected))
                          + " cell_seconds=" + format(elapsed, ".6f")
                          + " elapsed_seconds=" + format(time.perf_counter() - start, ".6f"),
                          flush=True)
                    if status == "COUNTED":
                        return cover.DECIDED("roots=" + str(sum(counts)))
                    return cover.UNDECIDED(reason)

                # cover.run owns creation of out and its native pair.  In
                # particular, this driver has not created out beforehand.
                native_summary = cover.run(header, classify, out=out)
                transcript.flush()
                os.fsync(transcript.fileno())
            elapsed = time.perf_counter() - start
            elapsed_cpu = time.process_time() - start_cpu
            if set(rows) != selected_set:
                raise RuntimeError("native cover completed without every selected cell")
            with (out / "ledger.jsonl").open("rb") as native_stream:
                written_header = native_stream.readline()
            if written_header != header_raw:
                raise ValueError("written native header differs from preregistration")
            publish_transcript(temporary, out / "certificate-ledger.jsonl")

            csv_buffer = io.StringIO(newline="")
            writer = csv.writer(csv_buffer, lineterminator="\n")
            writer.writerow(("i", "j", "status", "n_e", "n_h", "n_i", "reason"))
            for key in sorted(rows):
                writer.writerow(rows[key])
            write_new_atomic(out / "cells.csv", csv_buffer.getvalue())
            timing = {
                "started_at_utc": start_utc, "finished_at_utc": utc_now(),
                "cover_wall_seconds": elapsed, "cover_cpu_seconds": elapsed_cpu,
                "cell_certifier_seconds": sum(cell_seconds),
                "cells_evaluated": len(rows), "runmode": mode,
                "model": args.model, "backend": args.backend,
                "precision_bits": PRECISION,
                "hostname": platform.node(), "platform": platform.platform(),
                "python": sys.version, "python_executable": sys.executable,
                "python_flint_version": header_data["python_flint_version"],
                "flint_version": header_data["flint_version"],
                "timing_scope": (
                    "Native cover, fixed-probe evaluation and companion writes; "
                    "excludes subsequent CSV/summary writes and verification."
                ),
            }
            write_new_atomic(out / "timing.json", json_line(timing))
            counts = {
                "COUNTED": sum(row[2] == "COUNTED" for row in rows.values()),
                "UNDECIDED": sum(row[2] == "UNDECIDED" for row in rows.values()),
            }
            digests = {name: sha256((out / name).read_bytes()) for name in (
                "cells.csv", "ledger.jsonl", "CLAIMS.md", "certificate-ledger.jsonl",
                "timing.json",
            )}
            if digests["ledger.jsonl"] != native_summary.ledger_sha256:
                raise ValueError("native ledger bytes disagree with the completed summary")
            result = {
                "status": "COMPLETE", "runmode": mode,
                "model": args.model, "backend": args.backend,
                "source_commit": args.source_commit,
                "judge_execution": args.judge_execution if mode == "full" else None,
                "prereg_header_sha256": sha256(header_raw),
                "selected_cells": len(selected), "cell_status_counts": counts,
                "native": summary_record(native_summary),
                "cover_wall_seconds": elapsed,
                "verification": "NOT_RUN; use the verify command",
                "sha256": digests,
            }
            write_new_atomic(out / "summary.json", json_line(result))
            print(json_line(result), end="", flush=True)
        except BaseException as exc:
            failure_record(out, {
                "status": "FAILED", "runmode": mode, "model": args.model,
                "backend": args.backend, "source_commit": args.source_commit,
                "prereg_header_sha256": sha256(header_raw),
                "started_at_utc": start_utc, "failed_at_utc": utc_now(),
                "cells_completed_before_failure": len(rows),
                "elapsed_seconds": time.perf_counter() - start,
                "exception_type": type(exc).__name__, "exception": str(exc),
                "incomplete_native_output": str(out),
                "partial_companion": str(temporary) if temporary.exists() else None,
            })
            raise


def command_verify(args):
    from verify import verify_run

    result = verify_run(absolute_path(args.out))
    print(json_line(result), end="", flush=True)


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)
    headers = commands.add_parser("headers", help="write one new preregistration header")
    headers.add_argument("--model", choices=tuple(MODELS), required=True)
    headers.add_argument("--backend", choices=("stdlib", "arb"), required=True)
    headers.add_argument("--out", default=str(PREREG), help="parent directory for header file")
    headers.set_defaults(func=command_headers)
    for mode in ("smoke", "full"):
        child = commands.add_parser(mode, help="run the " + mode + " scope once")
        child.add_argument("--model", choices=tuple(MODELS), required=True)
        child.add_argument("--backend", choices=("stdlib", "arb"), required=True)
        child.add_argument("--out", required=True, help="new native output directory")
        child.add_argument("--source-commit", type=hex_commit, required=True)
        child.add_argument("--judge-execution", type=hex_commit, required=(mode == "full"))
        child.set_defaults(func=command_search)
    verifier = commands.add_parser("verify", help="re-read native and companion evidence")
    verifier.add_argument("--out", required=True, help="completed output directory")
    verifier.set_defaults(func=command_verify)
    return root


def main():
    args = parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
