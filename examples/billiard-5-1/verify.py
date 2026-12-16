#!/usr/bin/env python3
"""Replay the primary bundle's records through its own public-API kernel.

This is a same-implementation self-check.  It is not Muse's independent
checker and does not establish implementation independence.  No cell is
searched afresh: recorded convexity leaves, angular leaves and support
inputs are replayed, while all finite-cover structures are reconstructed.
Errors are deliberately allowed to propagate; no mismatch becomes a pass.
"""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction as Q
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys


HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent.parent / "package")]

from geoenclosure import check, enclose as en, ledger  # noqa: E402
from declarations import (  # noqa: E402
    MODELS, PINNED_COMMIT, PRECISION, PRODUCTION_BACKEND, PROBE_NAMES,
    horizontal, make_header,
)
from kernel import (  # noqa: E402
    ANGLE_CALLS, ANGLE_MAX_DEPTH, ANGLE_MIN_DEPTH, CONVEX_CALLS,
    CONVEX_DEPTH, PARAM_CALLS, PARAM_DEPTH, SUPPORT_PROPOSAL_RADII, Width, cell_bounds,
    interval, interval_sign, pack, polynomial_curvature, split_box,
    stability, summarize_bands, text_box,
)


class VerificationError(ValueError):
    """A stored record fails its declared schema or mathematical replay."""


def require(condition, message):
    if not condition:
        raise VerificationError(message)


def exact_keys(value, names, where):
    require(isinstance(value, dict), where + ": object required")
    require(set(value) == set(names), where + ": unexpected or missing fields")


def pairs_no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key: " + str(key))
        result[key] = value
    return result


def reject_constant(value):
    raise VerificationError("nonfinite JSON constant: " + value)


def json_value(raw):
    return json.loads(raw, object_pairs_hook=pairs_no_duplicates,
                      parse_constant=reject_constant)


def read_jsonl(path):
    raw = path.read_bytes()
    require(raw and raw.endswith(b"\n"), str(path) + ": final LF required")
    require(not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw,
            str(path) + ": require UTF-8 without BOM and LF line endings")
    lines = raw.decode("utf-8").splitlines()
    require(all(lines), str(path) + ": blank JSONL line")
    return raw, [json_value(line) for line in lines]


def read_json(path):
    raw, rows = read_jsonl(path)
    require(len(rows) == 1, str(path) + ": one JSON object required")
    require(isinstance(rows[0], dict), str(path) + ": object required")
    return raw, rows[0]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def rational(value, where):
    require(isinstance(value, str), where + ": rational text required")
    result = Q(value)
    require(str(result) == value, where + ": noncanonical rational text")
    return result


def rational_pair(value, where):
    require(isinstance(value, list) and len(value) == 2,
            where + ": interval pair required")
    lo, hi = (rational(v, where) for v in value)
    require(lo <= hi, where + ": reversed interval")
    return lo, hi


def nonnegative_number(value, where):
    require(type(value) in (int, float) and math.isfinite(value) and value >= 0,
            where + ": finite nonnegative timing required")


def check_counts(value, where):
    if value is None:
        return
    require(isinstance(value, list) and len(value) == 3,
            where + ": three counts required")
    require(all(type(v) is int and v >= 0 for v in value),
            where + ": nonnegative integer counts required")
    require(value[1] == value[0] + value[2] and value[1] >= 1,
            where + ": n_h=n_e+n_i and n_h>=1 failed")


def binary_cover(rows, coordinate, lo, hi, max_depth, max_calls, where):
    """Reconstruct a complete dyadic tree, checking exact closed boxes/order."""
    require(isinstance(rows, list) and rows, where + ": nonempty leaves required")
    for row in rows:
        require(isinstance(row, dict), where + ": leaf object required")
        path = row.get("path")
        require(isinstance(path, str) and re.fullmatch(r"[01]*", path) is not None,
                where + ": invalid binary path")
    position = 0
    calls = 0

    def visit(path, left, right, depth):
        nonlocal position, calls
        calls += 1
        require(calls <= max_calls, where + ": call budget exceeded")
        require(position < len(rows), where + ": missing sibling")
        row = rows[position]
        if row["path"] == path:
            require(depth <= max_depth, where + ": depth budget exceeded")
            require(rational_pair(row.get(coordinate), where) == (left, right),
                    where + ": path and closed interval disagree")
            position += 1
            return
        require(depth < max_depth, where + ": internal node beyond depth limit")
        require(row["path"].startswith(path + "0"),
                where + ": missing lower child or wrong DFS order")
        middle = (left + right) / 2
        visit(path + "0", left, middle, depth + 1)
        visit(path + "1", middle, right, depth + 1)

    visit("", lo, hi, 0)
    require(position == len(rows), where + ": duplicate or extra leaves")
    require(calls == 2 * len(rows) - 1, where + ": tree accounting mismatch")
    return calls


def verify_convexity(record, bb, c, stats):
    exact_keys(record, ("calls", "eta", "leaves"), "convexity")
    rows = record["leaves"]
    calls = binary_cover(rows, "x", Q(-1), Q(1), CONVEX_DEPTH,
                         CONVEX_CALLS, "convexity")
    require(type(record["calls"]) is int and record["calls"] == calls,
            "convexity: recorded call count differs from reconstructed tree")
    a, b = (interval(*axis) for axis in bb)
    for row in rows:
        exact_keys(row, ("path", "x", "r", "N"), "convexity leaf")
        lo, hi = rational_pair(row["x"], "convexity x")
        actual = polynomial_curvature(a, b, c, interval(lo, hi))
        for name in ("r", "N"):
            rational_pair(row[name], "convexity " + name)
            require(row[name] == pack(actual[name]),
                    "convexity: exact interval mismatch for " + name)
            require(interval_sign(row[name]) == 1,
                    "convexity: positivity was not certified")
    eta = min(Q(row["N"][0]) for row in rows)
    require(rational(record["eta"], "convexity eta") == eta and eta > 0,
            "convexity: eta is not the exact minimum certified lower bound")
    stats["convexity_leaves_replayed"] += len(rows)
    return eta


def verify_attempt(record, bb, c, eta, stats):
    exact_keys(record, ("kind", "box", "horizontal", "leaves", "supports",
                        "roots", "discarded", "counts", "reason", "angle_calls"),
               "parameter attempt")
    require(record["kind"] == "attempt" and record["box"] == text_box(bb),
            "parameter attempt: wrong kind or box")
    check_counts(record["counts"], "parameter attempt")
    a, b = (interval(*axis) for axis in bb)
    actual_h = {name: pack(value) for name, value in horizontal(a, b, c).items()}
    exact_keys(record["horizontal"], PROBE_NAMES, "horizontal observations")
    for name in PROBE_NAMES:
        rational_pair(record["horizontal"][name], "horizontal " + name)
    require(record["horizontal"] == actual_h,
            "horizontal observations: exact interval mismatch")
    require(all(interval_sign(actual_h[name]) == 1 for name in ("N0", "Npi", "L")),
            "horizontal observations: positivity failure")
    h_kind = stability(actual_h["H0"], actual_h["P0"])
    stats["parameter_attempts_replayed"] += 1
    if h_kind is None:
        require(record["leaves"] == [] and record["supports"] == []
                and record["roots"] == [] and record["discarded"] == []
                and record["counts"] is None and record["reason"] == "BOUNDARY"
                and type(record["angle_calls"]) is int and record["angle_calls"] == 0,
                "horizontal early stop: unexpected angular evidence or result")
        return

    rows = record["leaves"]
    calls = binary_cover(rows, "t", Q(0), Q(1, 2), ANGLE_MAX_DEPTH,
                         ANGLE_CALLS, "angular cover")
    require(type(record["angle_calls"]) is int and record["angle_calls"] == calls,
            "angular cover: recorded call count differs from reconstructed tree")
    require(isinstance(record["supports"], list), "supports: array required")
    support_records = {}
    support_seeds = {}
    order = []
    for row in record["supports"]:
        exact_keys(row, ("t", "c", "phi", "seed"), "support record")
        t = rational(row["t"], "support t")
        signed_c = rational(row["c"], "support c")
        require(Q(0) <= t <= Q(1, 2) and signed_c in (c, -c),
                "support record: input outside the registered domain")
        require((t * (1 << (ANGLE_MAX_DEPTH + 2))).denominator == 1,
                "support record: t is not a registered dyadic endpoint/midpoint")
        key = (t, signed_c)
        require(key not in support_records, "support record: duplicated (t,c)")
        rational_pair(row["phi"], "support phi")
        support_records[key] = row["phi"]
        seed = row["seed"]
        if seed is not None:
            seed_lo, seed_hi = rational_pair(seed, "support seed")
            require(t != 0 and (seed_hi - seed_lo) / 2 in
                    {Q(1 << exponent, 256) for exponent in range(SUPPORT_PROPOSAL_RADII)},
                    "support seed: radius is not one of the registered proposals")
        support_seeds[key] = seed
        order.append(key)
    require(order == sorted(order), "support records: noncanonical ordering")
    # Supplying the registered seeds disables all binary64/libm proposals.
    # Width.inverse rechecks their strict interval endpoint signs before use.
    width = Width(bb, c, eta, replay_seeds=support_seeds)
    for row in rows:
        exact_keys(row, ("path", "t", "plus", "minus", "observed", "midpoint_F"),
                   "angular leaf")
        lo, hi = rational_pair(row["t"], "angular t")
        replay = width.band(lo, hi)
        stored = {key: value for key, value in row.items() if key != "path"}
        require(stored == replay, "angular leaf: exact geometry/observation mismatch")
        depth = len(row["path"])
        ff = interval_sign(row["observed"]["F"])
        ready = stability(row["observed"]["H"], row["observed"]["B"]) is not None
        require(ff or depth == ANGLE_MAX_DEPTH or (depth >= ANGLE_MIN_DEPTH and ready),
                "angular leaf: the registered stopping condition is not met")
    require(set(width.supports).issubset(support_records),
            "support records: a support used by angular replay is missing")
    # The original scan also visited nonleaf bands.  Replay every recorded
    # input explicitly instead of requiring equality with a leaf-only cache.
    for (t, signed_c), phi in support_records.items():
        require(pack(width.inverse(t, signed_c)) == phi,
                "support record: exact inverse enclosure mismatch")
    require(set(width.supports) == set(support_records),
            "support records: incomplete support-input inventory")

    counts, roots, discarded, reason = summarize_bands(rows)
    require(record["counts"] == counts and record["roots"] == roots
            and record["discarded"] == discarded and record["reason"] == reason,
            "angular root groups: count, stability, discard or reason mismatch")
    if counts is not None:
        check_counts(counts, "angular summary")
        horizontal_root = next(root for root in roots if root["endpoint"] == "zero")
        require(horizontal_root["kind"] == h_kind,
                "horizontal and angular stability certificates disagree")
    stats["angular_leaves_replayed"] += len(rows)
    stats["support_inputs_replayed"] += len(support_records)


def verify_parameter_tree(node, bb, depth, c, eta, stats):
    require(isinstance(node, dict), "parameter tree: object required")
    require(depth <= PARAM_DEPTH, "parameter tree: depth limit exceeded")
    if node.get("kind") == "attempt":
        verify_attempt(node, bb, c, eta, stats)
        require(node["counts"] is not None or depth == PARAM_DEPTH,
                "parameter tree: unresolved attempt stopped before split depth")
        return node["counts"], node["reason"], 1
    exact_keys(node, ("kind", "box", "axis", "attempt", "children", "counts", "reason"),
               "parameter split")
    require(node["kind"] == "split" and node["box"] == text_box(bb),
            "parameter split: invalid kind or box")
    require(depth < PARAM_DEPTH, "parameter split: split beyond depth limit")
    axis, left, right = split_box(bb, depth)
    require(type(node["axis"]) is int and node["axis"] == axis,
            "parameter split: wrong registered axis")
    require(isinstance(node["children"], list) and len(node["children"]) == 2,
            "parameter split: exactly two children required")
    verify_attempt(node["attempt"], bb, c, eta, stats)
    require(node["attempt"]["counts"] is None,
            "parameter split: a counted parent must not be split")
    first, second = node["children"]
    first_counts, first_reason, first_calls = verify_parameter_tree(
        first, left, depth + 1, c, eta, stats)
    if first_counts is None:
        require(second == {"kind": "unvisited", "box": text_box(right),
                           "counts": None, "reason": "INCOMPLETE"},
                "parameter split: wrong unvisited right child")
        second_counts, second_calls = None, 0
    else:
        second_counts, _, second_calls = verify_parameter_tree(
            second, right, depth + 1, c, eta, stats)
    same = first_counts is not None and first_counts == second_counts
    counts = first_counts if same else None
    reason = "ANSWER" if same else (first_reason if first_counts is None else "BOUNDARY")
    check_counts(node["counts"], "parameter split")
    require(node["counts"] == counts and node["reason"] == reason,
            "parameter split: parent result does not follow from closed child cover")
    calls = 1 + first_calls + second_calls
    require(calls <= PARAM_CALLS, "parameter tree: call limit exceeded")
    return counts, reason, calls


def verify_cell(certificate, i, j, model, backend, stats):
    exact_keys(certificate, ("i", "j", "model", "backend", "box", "convexity",
                             "parameter_calls", "tree", "status", "counts", "reason"),
               "cell certificate")
    require(type(certificate["i"]) is int and type(certificate["j"]) is int
            and certificate["i"] == i and certificate["j"] == j,
            "cell certificate: index mismatch")
    require(certificate["model"] == model and certificate["backend"] == backend,
            "cell certificate: model/backend mismatch")
    bb = cell_bounds(i, j)
    require(certificate["box"] == text_box(bb), "cell certificate: box mismatch")
    eta = verify_convexity(certificate["convexity"], bb, MODELS[model], stats)
    counts, reason, calls = verify_parameter_tree(
        certificate["tree"], bb, 0, MODELS[model], eta, stats)
    require(type(certificate["parameter_calls"]) is int
            and certificate["parameter_calls"] == calls and calls <= PARAM_CALLS,
            "cell certificate: parameter call accounting mismatch")
    check_counts(certificate["counts"], "cell certificate")
    status = "COUNTED" if counts is not None else "UNDECIDED"
    require(certificate["counts"] == counts and certificate["reason"] == reason
            and certificate["status"] == status,
            "cell certificate: status/tuple differs from the parameter tree")


def expected_native_leaves(selected, mode):
    selected_set = set(selected)
    result = []

    def visit(il, ih, jl, jh, path):
        chosen = any(il <= i < ih and jl <= j < jh for i, j in selected_set)
        if mode == "smoke" and not chosen:
            result.append((path, il, ih, jl, jh, None))
            return
        if ih - il > 1:
            mid = (il + ih) // 2
            visit(il, mid, jl, jh, path + [[0, 0]])
            visit(mid, ih, jl, jh, path + [[0, 1]])
        elif jh - jl > 1:
            mid = (jl + jh) // 2
            visit(il, ih, jl, mid, path + [[1, 0]])
            visit(il, ih, mid, jh, path + [[1, 1]])
        else:
            require((il, jl) in selected_set, "native selection: unexpected cell")
            result.append((path, il, ih, jl, jh, (il, jl)))

    visit(0, 64, 0, 64, [])
    return result


def verify_native_binding(leaves, selected, mode, certificates):
    expected = expected_native_leaves(selected, mode)
    require(len(leaves) == len(expected), "native cover: wrong number of leaves")
    for row, (path, il, ih, jl, jh, key) in zip(leaves, expected):
        bb = ((Q(il, 640), Q(ih, 640)),
              (Q(-1, 40) + Q(jl, 1280), Q(-1, 40) + Q(jh, 1280)))
        require(row["path"] == path and row["box"] == text_box(bb)
                and type(row["calls"]) is int and row["calls"] == 1,
                "native cover: registered outer split/box/call mismatch")
        if key is None:
            require(row["decision"] == "UNDECIDED" and row["label"] is None
                    and row["reason_code"] == "INCOMPLETE",
                    "native cover: unselected smoke region was classified")
        else:
            certificate = certificates[key]
            if certificate["status"] == "COUNTED":
                require(row["decision"] == "DECIDED"
                        and row["label"] == "roots=" + str(sum(certificate["counts"]))
                        and row["reason_code"] == "ANSWER",
                        "native cover: selected COUNTED decision disagrees")
            else:
                require(row["decision"] == "UNDECIDED" and row["label"] is None
                        and row["reason_code"] == certificate["reason"],
                        "native cover: selected UNDECIDED decision disagrees")


def verify_csv(path, selected, certificates):
    raw = path.read_bytes()
    require(raw.endswith(b"\n") and b"\r" not in raw,
            "cells.csv: final LF and LF-only rows required")
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8"), newline="")))
    require(rows and rows[0] == ["i", "j", "status", "n_e", "n_h", "n_i", "reason"],
            "cells.csv: wrong columns")
    expected = []
    for i, j in selected:
        certificate = certificates[(i, j)]
        counts = certificate["counts"]
        expected.append([str(i), str(j), certificate["status"],
                         *(str(v) for v in counts)] + [certificate["reason"]]
                        if counts is not None else
                        [str(i), str(j), certificate["status"], "", "", "",
                         certificate["reason"]])
    require(rows[1:] == expected, "cells.csv: exact cell/status/count/reason mismatch")


def summary_record(summary):
    def totals(value):
        return {"leaves": value.leaves, "leaf_fraction": str(value.leaf_fraction),
                "volume": str(value.volume), "volume_fraction": str(value.volume_fraction)}
    return {"calls": summary.calls, "budget": summary.budget,
            "ledger_sha256": summary.ledger_sha256,
            **{name: totals(getattr(summary, name))
               for name in ("claimed", "excluded", "undecided", "total")}}


def verify_run(out):
    out = Path(out).resolve()
    native_raw, native_rows = read_jsonl(out / "ledger.jsonl")
    companion_raw, companion_rows = read_jsonl(out / "certificate-ledger.jsonl")
    require(native_rows and companion_rows, "both ledgers require headers")
    header = companion_rows[0]
    exact_keys(header, ("type", "format", "model", "c", "backend", "precision_bits",
                        "package_commit", "package_version", "python_flint_version",
                        "flint_version", "prereg_header_sha256", "source_commit",
                        "source_commit_attestation", "judge_execution", "runmode",
                        "selected_cells", "smoke_cells_sha256", "evidence_grade",
                        "native_probe_scope"), "companion header")
    require(header["type"] == "header" and header["format"] == "billiard-5-1-certificate/1",
            "companion header: unsupported format")
    model, backend, mode = header["model"], header["backend"], header["runmode"]
    require(model in MODELS and backend in ("stdlib", "arb") and mode in ("smoke", "full"),
            "companion header: unknown model/backend/runmode")
    require(header["c"] == str(MODELS[model]) and header["package_commit"] == PINNED_COMMIT
            and header["precision_bits"] == PRECISION
            and type(header["precision_bits"]) is int
            and header["evidence_grade"] == "DIAGNOSTIC_ONLY",
            "companion header: model, package or evidence declaration mismatch")
    require(isinstance(header["source_commit"], str)
            and re.fullmatch(r"[0-9a-f]{40}", header["source_commit"]) is not None,
            "companion header: source commit must be 40 lowercase hex digits")
    require(header["source_commit_attestation"] ==
            "operator-provided; see source hash manifest",
            "companion header: wrong source attestation")
    if mode == "full":
        require(backend == PRODUCTION_BACKEND, "full run: wrong production backend")
        require(isinstance(header["judge_execution"], str)
                and re.fullmatch(r"[0-9a-f]{40}", header["judge_execution"]) is not None,
                "full run: missing execution authorization identifier")
        selected = tuple((i, j) for i in range(64) for j in range(64))
        require(header["smoke_cells_sha256"] is None, "full run: unexpected smoke digest")
    else:
        require(header["judge_execution"] is None, "smoke run: unexpected full-run token")
        selection_raw = (HERE / "prereg" / "smoke_cells.json").read_bytes()
        selection = json_value(selection_raw)
        require(isinstance(selection, list) and len(selection) == 24,
                "smoke preregistration: exactly 24 pairs required")
        require(all(isinstance(pair, list) and len(pair) == 2
                    and all(type(v) is int and 0 <= v < 64 for v in pair)
                    for pair in selection), "smoke preregistration: invalid cell")
        selected = tuple(sorted(tuple(pair) for pair in selection))
        require(len(set(selected)) == 24, "smoke preregistration: duplicate cell")
        require(header["smoke_cells_sha256"] == digest(selection_raw),
                "smoke run: selected-cell digest mismatch")
    require(header["selected_cells"] == [list(pair) for pair in selected],
            "companion header: wrong selected cells/order")

    header_raw = native_raw.split(b"\n", 1)[0] + b"\n"
    prereg_raw = (HERE / "prereg" / (model + "_" + backend + ".header.jsonl")).read_bytes()
    require(header_raw == prereg_raw and header["prereg_header_sha256"] == digest(prereg_raw),
            "native header: preregistered bytes/digest mismatch")
    for name in ("package_version", "python_flint_version", "flint_version", "backend", "precision_bits"):
        require(header[name] == native_rows[0][name], "companion/native header mismatch: " + name)
    with en.precision(PRECISION, backend=backend):
        require(ledger.header_bytes(make_header(model, backend)) == prereg_raw,
                "runtime declaration/version differs from preregistered header")

    # Native check verifies complete tiling/accounting/CLAIMS and replays every
    # native leaf, including the unselected smoke regions' fixed observations.
    native_leaves = native_rows[1:]
    native_report = check.verify(out, leaves=list(range(len(native_leaves))), backend=backend)
    require(set(native_report.replay) == set(range(len(native_leaves))),
            "native replay: not all leaves were selected")
    require(all(value == tuple("INTERVAL_MATCH" for _ in PROBE_NAMES)
                for value in native_report.replay.values()),
            "native replay: not all five observations are finite interval matches")

    stats = {"convexity_leaves_replayed": 0, "parameter_attempts_replayed": 0,
             "angular_leaves_replayed": 0, "support_inputs_replayed": 0}
    require(len(companion_rows) == len(selected) + 1,
            "companion ledger: missing or extra selected cells")
    certificates = {}
    with en.precision(PRECISION, backend=backend):
        for row, (i, j) in zip(companion_rows[1:], selected):
            exact_keys(row, ("type", "i", "j", "elapsed_seconds", "certificate"),
                       "companion cell row")
            require(row["type"] == "cell" and type(row["i"]) is int
                    and type(row["j"]) is int and row["i"] == i and row["j"] == j,
                    "companion cell row: duplicate/unselected/out-of-order cell")
            nonnegative_number(row["elapsed_seconds"], "cell timing")
            verify_cell(row["certificate"], i, j, model, backend, stats)
            certificates[(i, j)] = row["certificate"]

    verify_native_binding(native_leaves, selected, mode, certificates)
    verify_csv(out / "cells.csv", selected, certificates)
    _, timing = read_json(out / "timing.json")
    _, summary = read_json(out / "summary.json")
    for name, expected in (("runmode", mode), ("model", model), ("backend", backend)):
        require(timing.get(name) == expected and summary.get(name) == expected,
                "timing/summary metadata mismatch: " + name)
    require(timing.get("precision_bits") == PRECISION
            and type(timing.get("cells_evaluated")) is int
            and timing["cells_evaluated"] == len(selected), "timing: scope mismatch")
    for name in ("python_flint_version", "flint_version"):
        require(timing.get(name) == header[name], "timing: backend version mismatch")
    for name in ("cover_wall_seconds", "cover_cpu_seconds", "cell_certifier_seconds"):
        nonnegative_number(timing.get(name), "timing " + name)
    if mode == "full":
        require(timing.get("hostname") == "daybreak-works", "full run: wrong recorded host")
    status_counts = {name: sum(c["status"] == name for c in certificates.values())
                     for name in ("COUNTED", "UNDECIDED")}
    require(summary.get("status") == "COMPLETE"
            and summary.get("source_commit") == header["source_commit"]
            and summary.get("judge_execution") == header["judge_execution"]
            and summary.get("prereg_header_sha256") == digest(prereg_raw)
            and type(summary.get("selected_cells")) is int
            and summary["selected_cells"] == len(selected)
            and summary.get("cell_status_counts") == status_counts
            and summary.get("native") == summary_record(native_report.summary)
            and summary.get("cover_wall_seconds") == timing["cover_wall_seconds"]
            and summary.get("verification") == "NOT_RUN; use the verify command",
            "summary: result/accounting/metadata mismatch")
    file_names = ("cells.csv", "ledger.jsonl", "CLAIMS.md", "certificate-ledger.jsonl", "timing.json")
    hashes = {name: digest((out / name).read_bytes()) for name in file_names}
    require(summary.get("sha256") == hashes, "summary: artifact SHA-256 mismatch")
    return {"status": "PASS", "verification_kind": "same-implementation replay; not independent Muse",
            "runmode": mode, "model": model, "backend": backend,
            "selected_cells": len(selected), "cell_status_counts": status_counts,
            "native_leaves_replayed": len(native_leaves),
            "native_interval_matches": len(native_leaves) * len(PROBE_NAMES),
            **stats, "sha256": hashes,
            "timings_are_metadata": True,
            "source_and_execution_ids_are_operator_attestations": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify_run(args.out), ensure_ascii=False, sort_keys=True,
                     separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
