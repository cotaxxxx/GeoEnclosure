#!/usr/bin/env python3
"""Record the preregistered classical comparisons against saved certificates.

Operator-side postprocessing for GeoEnclosure commit
3f173e8b8328a6a462a95049be9eff15dd2e1a7b, PC_RUNBOOK section 7.
This file is outside the bundle. It imports no producer or verifier, performs
no root search, and does not change any producer/verification output.

Usage (only after the authorized producer and independent checks):
  python3 -I -B lagrange_independent_classical_record.py \
    --bundle-directory /absolute/fixed/bundle \
    --run-directory /absolute/lagrange-independent-run \
    --output /absolute/new/classical-record

Exit 0 means the comparison record was written, NOT mathematical success.
Missing or unresolved certificates are retained as unavailable. Exit 2 means
input/record integrity issues were retained in the report. Existing output is
never overwritten. Local preparation permits syntax inspection only.
"""

import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from math import isqrt
from pathlib import Path
import sys
import time


BUNDLE_COMMIT = "3f173e8b8328a6a462a95049be9eff15dd2e1a7b"
CHAT_AUDIT = "32a8c5ec5c71488709517918525b5351ae656f98"
JUDGE_APPROVAL = "73875f005b8692936571c454658dee456b4ae332"
PINNED_FILES = {
    "PLAN_INPUTS.json": "5de8795ac2ffa1b26e2763819d7f0b61157320f7ee242391a67c868a1e3da392",
    "CLASSICAL_CHECKS.md": "4d7cf0f38e0895b12abaf9f374b08d675a320a8c3ab7978a25f3393592c7ded4",
}
ROOT_LABELS = ("L1", "L2", "L3", "L4", "L5")
VARIANTS = ("naive", "geo")
SQRT_GRID_BITS = 192
JPL_MU_TEXT = "1.215058560962404e-02"
JPL_COORDINATE_TEXT = {
    "L1": ("0.8369151257723572", "0.0"),
    "L2": ("1.155682165444884", "0.0"),
    "L3": ("-1.005062645810278", "0.0"),
    "L4": ("0.4878494143903759", "0.8660254037844386"),
    "L5": ("0.4878494143903759", "-0.8660254037844386"),
}
JPL_SOURCE = {
    "url": "https://ssd-api.jpl.nasa.gov/doc/periodic_orbits.html",
    "title": "NASA/JPL Three-Body Periodic Orbits API",
    "version": "1.0 (2020 June)",
    "section": "Data Output: Earth-Moon example",
    "preregistered_access_date": "2026-12-08",
    "coordinate_convention": "barycentric rotating coordinates; primary separation 1",
    "source_of_strings": "CLASSICAL_CHECKS.md at the fixed bundle commit",
    "live_api_or_document_requested": False,
    "external_document_original_sha256": None,
    "external_document_original_status": "not retrieved by this operator-side tool",
    "printed_values_are_uncertified_approximations": True,
    "printed_last_digit_error_bound_assumed": False,
}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_file(base, relative):
    path = base / relative
    if path.is_symlink() or not path.resolve().is_relative_to(base):
        raise ValueError("input path is a symlink or leaves its declared directory: " + relative)
    return path


def read_json(path):
    def reject_constant(value):
        raise ValueError("non-finite JSON constant: " + value)
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_constant)


def rational(value):
    if not isinstance(value, str):
        raise ValueError("saved rational endpoint must be a string")
    number = Fraction(value)
    if str(number) != value:
        raise ValueError("saved rational endpoint is not canonical")
    return number


def pair(raw):
    if not isinstance(raw, list) or len(raw) != 2:
        raise ValueError("endpoint pair must have length two")
    lo, hi = map(rational, raw)
    if lo > hi:
        raise ValueError("reversed endpoint pair")
    return lo, hi


def box(raw):
    if not isinstance(raw, list) or len(raw) != 3:
        raise ValueError("saved box must have x, y, mu endpoint pairs")
    return tuple(map(pair, raw))


def pair_text(interval):
    return [str(interval[0]), str(interval[1])]


def box_text(intervals):
    return [pair_text(interval) for interval in intervals]


def frozen_slabs(plan):
    spec = plan["initial_partition"]
    cuts = list(map(rational, spec["mu_band_breaks"]))
    if (plan["role"] != "INDEPENDENT_CHECK" or plan["variants"] != list(VARIANTS)
            or spec["equal_slabs_per_band"] != 64 or spec["slab_count"] != 832
            or cuts[0] != Fraction(1, 10000) or cuts[-1] != Fraction(1, 2)
            or any(a >= b for a, b in zip(cuts, cuts[1:]))):
        raise ValueError("fixed parameter slab metadata differs")
    slabs = [(a + (b - a) * i / 64, a + (b - a) * (i + 1) / 64)
             for a, b in zip(cuts, cuts[1:]) for i in range(64)]
    if len(slabs) != 832:
        raise ValueError("fixed slab count differs")
    return slabs


def read_variant(comparison_dir, variant, slabs):
    directory = comparison_dir / variant
    issues, unavailable_reasons, input_files = [], [], {}
    if directory.is_symlink() or not directory.resolve().is_relative_to(comparison_dir):
        return {}, {"variant": variant, "issues": ["variant path leaves run directory"],
                    "global_unavailable_reasons": ["unsafe variant path"], "input_files": {}}
    try:
        run_path = safe_file(directory, "RUN.json")
        roots_path = safe_file(directory, "ROOT_CERTIFICATES.jsonl")
    except ValueError as exc:
        return {}, {"variant": variant, "issues": [{"reason": str(exc)}],
                    "global_unavailable_reasons": ["unsafe input file path"], "input_files": {}}
    for name, path in (("RUN.json", run_path), ("ROOT_CERTIFICATES.jsonl", roots_path)):
        input_files[name] = {"exists": path.is_file()}
        if path.is_file():
            input_files[name].update(sha256=digest(path), bytes=path.stat().st_size)
    run = None
    if not run_path.is_file():
        unavailable_reasons.append("RUN.json not generated")
    else:
        try:
            run = read_json(run_path)
            expected_approvals = {"bundle_commit": BUNDLE_COMMIT,
                                  "chat_audit_commit": CHAT_AUDIT,
                                  "judge_execution_commit": JUDGE_APPROVAL}
            for key, expected in expected_approvals.items():
                if run["approvals"][key] != expected:
                    raise ValueError("RUN.json approval mismatch: " + key)
            if (run["variant"] != variant or run["role"] != "INDEPENDENT_CHECK"
                    or run["slab_count"] != len(slabs)
                    or run["identity"]["input_sha256"] != PINNED_FILES["PLAN_INPUTS.json"]):
                raise ValueError("RUN.json fixed identity mismatch")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            issues.append({"file": "RUN.json", "reason": str(exc)})
            unavailable_reasons.append("RUN.json identity unavailable or inconsistent")
    records = {}
    if not roots_path.is_file():
        unavailable_reasons.append("ROOT_CERTIFICATES.jsonl not generated")
    else:
        with roots_path.open("rb") as stream:
            for line_number, line in enumerate(stream, 1):
                record_hash = hashlib.sha256(line).hexdigest()
                try:
                    rec = json.loads(line)
                    slab, label = rec["slab"], rec["root"]
                    if type(slab) is not int or not 0 <= slab < len(slabs) or label not in ROOT_LABELS:
                        raise ValueError("unknown slab or root label")
                    expected_id = f"slab{slab:04d}/{label}"
                    if rec["id"] != expected_id:
                        raise ValueError("root record ID mismatch")
                    selected = {key: rec.get(key) for key in
                                ("id", "slab", "root", "status", "system", "box", "checks", "reason",
                                 "interrupted", "exception_type", "bundle_role", "evidence_grade")}
                    selected.update(source_line=line_number, source_line_sha256=record_hash)
                    records.setdefault((slab, label), []).append(selected)
                except (ValueError, KeyError, TypeError) as exc:
                    issues.append({"file": "ROOT_CERTIFICATES.jsonl", "line": line_number,
                                   "source_line_sha256": record_hash, "reason": str(exc)})
    return records, {"variant": variant, "input_files": input_files,
                     "run_identity": None if not isinstance(run, dict) else {
                         "variant": run.get("variant"), "role": run.get("role"),
                         "slab_count": run.get("slab_count"), "approvals": run.get("approvals")},
                     "global_unavailable_reasons": unavailable_reasons, "issues": issues}


def saved_certificate(records, metadata, slab, label, mu):
    candidates = records.get((slab, label), [])
    reasons = list(metadata["global_unavailable_reasons"])
    integrity_issues = []
    record = candidates[0] if len(candidates) == 1 else None
    if not candidates:
        reasons.append("root certificate not generated")
    elif len(candidates) != 1:
        reasons.append("duplicate root certificate records")
        integrity_issues.append("duplicate root certificate records")
    parsed_box = None
    if record is not None:
        if record["status"] != "CERTIFIED":
            reasons.append("saved root status is " + str(record["status"]))
        if record["status"] not in ("CERTIFIED", "UNRESOLVED"):
            integrity_issues.append("unknown saved root status")
        if record.get("interrupted") is True:
            reasons.append("root preparation was interrupted")
        if (record["bundle_role"] != "INDEPENDENT_CHECK"
                or record["evidence_grade"] != "DIAGNOSTIC_ONLY"):
            reasons.append("root role/grade mismatch")
            integrity_issues.append("root role/grade mismatch")
        if record["system"] != ("G" if label in ROOT_LABELS[:3] else "H"):
            reasons.append("saved root system/label mismatch")
            integrity_issues.append("saved root system/label mismatch")
        if not isinstance(record["checks"], dict) or any(
                record["checks"].get(key) is not True
                for key in ("strict_interior", "contraction", "invertible")):
            reasons.append("saved Krawczyk success declarations are absent or false")
            if record["status"] == "CERTIFIED":
                integrity_issues.append("CERTIFIED status contradicts stored success declarations")
        try:
            parsed_box = box(record["box"])
            if parsed_box[2] != mu:
                raise ValueError("root box mu endpoints differ from its fixed slab")
        except (ValueError, TypeError, ZeroDivisionError) as exc:
            reasons.append(str(exc))
            integrity_issues.append(str(exc))
            parsed_box = None
    available = not reasons
    inventory = {"variant": metadata["variant"], "slab": slab,
                 "mu_interval": pair_text(mu), "root": label,
                 "certificate_id": f"slab{slab:04d}/{label}",
                 "availability": "SAVED_CERTIFIED_RECORD" if available else "UNAVAILABLE_CERTIFICATE",
                 "unavailable_reasons": reasons,
                 "integrity_issues": integrity_issues,
                 "saved_status": None if record is None else record["status"],
                 "saved_reason": None if record is None else record["reason"],
                 "saved_box": None if parsed_box is None else box_text(parsed_box),
                 "source_records": [{"line": rec["source_line"], "sha256": rec["source_line_sha256"]}
                                    for rec in candidates],
                 "krawczyk_replayed_by_this_tool": False}
    return inventory, parsed_box if available else None


def sqrt_three_quarters_enclosure():
    denominator = 1 << SQRT_GRID_BITS
    numerator = isqrt((3 * denominator * denominator) // 4)
    lo = Fraction(numerator, denominator)
    hi = lo if lo * lo == Fraction(3, 4) else Fraction(numerator + 1, denominator)
    if not lo * lo <= Fraction(3, 4) <= hi * hi:
        raise ArithmeticError("fixed integer-square-root enclosure failed")
    return lo, hi


def compare_to_positive_sqrt_three_quarters(value):
    if value < 0:
        return -1
    delta = value * value - Fraction(3, 4)
    return (delta > 0) - (delta < 0)


def contains_triangular_height(interval, sign):
    lo, hi = interval if sign == 1 else (-interval[1], -interval[0])
    return (compare_to_positive_sqrt_three_quarters(lo) <= 0
            and compare_to_positive_sqrt_three_quarters(hi) >= 0)


def triangular_comparison(inventory, carrier, sqrt_interval):
    label = inventory["root"]
    sign = 1 if label == "L4" else -1
    mu = tuple(map(Fraction, inventory["mu_interval"]))
    x_formula = (Fraction(1, 2) - mu[1], Fraction(1, 2) - mu[0])
    y_enclosure = sqrt_interval if sign == 1 else (-sqrt_interval[1], -sqrt_interval[0])
    row = {key: inventory[key] for key in ("variant", "slab", "root", "certificate_id", "availability")}
    row.update(comparison_kind="exact_triangular_formula_over_saved_mu_slab",
               mu_interval=inventory["mu_interval"],
               formula="(1/2-mu, +sqrt(3)/2)" if sign == 1 else "(1/2-mu, -sqrt(3)/2)",
               formula_x_interval=pair_text(x_formula),
               formula_y_enclosure=pair_text(y_enclosure), sqrt_grid_bits=SQRT_GRID_BITS,
               y_decision="exact rational endpoint squaring; grid enclosure is recorded separately",
               saved_xy_box=None if carrier is None else box_text(carrier[:2]),
               x_contained=None, y_contained=None, formula_contained=None,
               unavailable_reasons=inventory["unavailable_reasons"],
               is_a_krawczyk_or_global_coverage_judgment=False)
    if carrier is not None:
        row["x_contained"] = carrier[0][0] <= x_formula[0] <= x_formula[1] <= carrier[0][1]
        row["y_contained"] = contains_triangular_height(carrier[1], sign)
        row["formula_contained"] = row["x_contained"] and row["y_contained"]
        row["xy_widths"] = [str(hi - lo) for lo, hi in carrier[:2]]
    return row


def interval_distance(value, interval):
    lo, hi = interval
    return max(lo - value, value - hi, Fraction(0))


def jpl_comparison(inventory, carrier, mu_value):
    label = inventory["root"]
    text = JPL_COORDINATE_TEXT[label]
    point = tuple(map(Fraction, text))
    row = {key: inventory[key] for key in ("variant", "slab", "root", "certificate_id")}
    row.update(comparison_kind="fixed_JPL_printed_value", mu_text=JPL_MU_TEXT,
               mu_exact=str(mu_value), mu_slab=inventory["mu_interval"],
               printed_xy=list(text), printed_xy_exact=list(map(str, point)),
               status="UNAVAILABLE_CERTIFICATE", unavailable_reasons=inventory["unavailable_reasons"],
               saved_xy_box=None, xy_widths=None, axis_distances_to_box=None,
               linfinity_distance_to_box=None,
               printed_last_digit_error_bound_assumed=False,
               root_label_reassigned_by_distance=False)
    if carrier is not None:
        distances = [interval_distance(value, interval) for value, interval in zip(point, carrier[:2])]
        row.update(status="CONTAINED" if all(distance == 0 for distance in distances)
                   else "OUTSIDE_PRINTED_VALUE", saved_xy_box=box_text(carrier[:2]),
                   xy_widths=[str(hi - lo) for lo, hi in carrier[:2]],
                   axis_distances_to_box=list(map(str, distances)),
                   linfinity_distance_to_box=str(max(distances)))
    return row


def reflection_comparison(variant, slab, mu, l4, l5):
    inv4, box4 = l4
    inv5, box5 = l5
    row = {"variant": variant, "slab": slab, "mu_interval": pair_text(mu),
           "certificate_ids": [inv4["certificate_id"], inv5["certificate_id"]],
           "availability": "UNAVAILABLE_CERTIFICATE", "reflected_L4_xy_box": None,
           "L5_xy_box": None, "boxes_are_exact_reflections": None,
           "reflected_L4_contained_in_L5": None, "L5_contained_in_reflected_L4": None,
           "L4_positive_y_and_L5_negative_y": None,
           "unavailable_reasons": inv4["unavailable_reasons"] + inv5["unavailable_reasons"],
           "box_equality_is_not_a_root_uniqueness_or_acceptance_condition": True}
    if box4 is not None and box5 is not None:
        reflected = (box4[0], (-box4[1][1], -box4[1][0]))
        other = box5[:2]
        row.update(availability="SAVED_CERTIFIED_RECORDS",
                   reflected_L4_xy_box=box_text(reflected), L5_xy_box=box_text(other),
                   boxes_are_exact_reflections=reflected == other,
                   reflected_L4_contained_in_L5=all(a <= c <= d <= b for (a, b), (c, d) in zip(other, reflected)),
                   L5_contained_in_reflected_L4=all(a <= c <= d <= b for (a, b), (c, d) in zip(reflected, other)),
                   L4_positive_y_and_L5_negative_y=box4[1][0] > 0 and box5[1][1] < 0)
    return row


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def write_jsonl(path, rows):
    with path.open("x", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-directory", required=True, type=Path)
    parser.add_argument("--run-directory", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    bundle, comparison, destination = (value.resolve() for value in
                                       (args.bundle_directory, args.run_directory, args.output))
    if not args.output.is_absolute():
        parser.error("output must be an absolute new directory")
    if destination.is_relative_to(bundle) or destination.is_relative_to(comparison):
        parser.error("output must be outside the unchanged bundle and producer run directories")
    if destination.exists():
        parser.error("output already exists; preserve the first record")
    for name, expected in PINNED_FILES.items():
        path = safe_file(bundle, name)
        if not path.is_file() or digest(path) != expected:
            parser.error("pinned source identity failed: " + name)
    started, wall, cpu = utc_now(), time.monotonic(), time.process_time()
    plan = read_json(safe_file(bundle, "PLAN_INPUTS.json"))
    slabs = frozen_slabs(plan)
    reference_mu = Fraction(JPL_MU_TEXT)
    matching_slabs = [i for i, interval in enumerate(slabs) if interval[0] <= reference_mu <= interval[1]]
    if not matching_slabs:
        parser.error("fixed JPL mass ratio has no registered parameter slab")
    sqrt_interval = sqrt_three_quarters_enclosure()
    inventory, triangular, jpl_rows, reflections, variant_metadata = [], [], [], [], []
    for variant in VARIANTS:
        records, metadata = read_variant(comparison, variant, slabs)
        variant_metadata.append(metadata)
        for index, mu in enumerate(slabs):
            local = {}
            for label in ROOT_LABELS:
                item, carrier = saved_certificate(records, metadata, index, label, mu)
                local[label] = item, carrier
                inventory.append(item)
                if label in ("L4", "L5"):
                    triangular.append(triangular_comparison(item, carrier, sqrt_interval))
                if index in matching_slabs:
                    jpl_rows.append(jpl_comparison(item, carrier, reference_mu))
            reflections.append(reflection_comparison(variant, index, mu, local["L4"], local["L5"]))
    indices = {"L1": 1, "L2": 1, "L3": 1, "L4": 0, "L5": 0}
    contributions = {label: (-1) ** index for label, index in indices.items()}
    input_issues = (any(metadata["issues"] for metadata in variant_metadata)
                    or any(row["integrity_issues"] for row in inventory))
    report = {
        "schema": 1, "role": "INDEPENDENT_CHECK", "evidence_grade": "DIAGNOSTIC_ONLY",
        "operation": "saved-certificate classical comparisons only",
        "record_status": "RECORDED_WITH_INPUT_ISSUES" if input_issues else "RECORDED",
        "bundle_commit": BUNDLE_COMMIT, "chat_audit_commit": CHAT_AUDIT,
        "judge_execution_commit": JUDGE_APPROVAL, "operator_source_sha256": digest(Path(__file__)),
        "pinned_sources": PINNED_FILES, "bundle_directory": str(bundle),
        "producer_run_directory": str(comparison), "variants": variant_metadata,
        "all_expected_root_slots_retained": len(inventory) == 2 * len(slabs) * len(ROOT_LABELS),
        "certificate_inventory_rows": len(inventory),
        "certificate_rows_with_integrity_issues": sum(bool(row["integrity_issues"]) for row in inventory),
        "certificate_availability_counts": dict(Counter(row["availability"] for row in inventory)),
        "triangular_formula_rows": len(triangular),
        "triangular_formula_counts": dict(Counter("UNAVAILABLE_CERTIFICATE" if row["formula_contained"] is None
                                                  else str(row["formula_contained"]) for row in triangular)),
        "jpl_source": JPL_SOURCE, "jpl_fixed_mu_text": JPL_MU_TEXT,
        "jpl_fixed_coordinate_text": JPL_COORDINATE_TEXT,
        "jpl_matching_slabs_including_both_sides_of_a_boundary": matching_slabs,
        "jpl_comparison_rows": len(jpl_rows),
        "jpl_status_counts": dict(Counter(row["status"] for row in jpl_rows)),
        "reflection_rows": len(reflections),
        "morse_euler_classical_record": {
            "scope": "preregistered classical algebra, separate from saved root/certificate evidence",
            "source": "CLASSICAL_CHECKS.md section 4; DERIVATION.md section 11 at the fixed commit",
            "potential_sign": "positive Omega as defined by this bundle",
            "morse_index_definition": "number of negative Hessian eigenvalues",
            "expected_indices": indices, "expected_contributions": contributions,
            "contribution_sum": sum(contributions.values()), "plane_with_two_punctures_euler_characteristic": -1,
            "classical_index_sum_identity": sum(contributions.values()) == -1,
            "hessian_evaluated_from_run_results": False,
            "global_root_count_inferred_from_index_sum": False,
            "dynamical_stability_assessed": False,
        },
        "interpretation": {
            "SAVED_CERTIFIED_RECORD": "producer declared CERTIFIED with its saved success flags; this tool does not replay the proof",
            "CONTAINED": "fixed JPL printed rational point lies in the saved XY box",
            "OUTSIDE_PRINTED_VALUE": "fixed JPL printed rational point is outside the saved XY box; no error conclusion follows alone",
            "UNAVAILABLE_CERTIFICATE": "missing, unresolved, interrupted, malformed, duplicate, or identity-inconsistent saved root record",
            "triangular_formula_contained": "exact formula over the full saved mu slab; not a printed approximation or a new Krawczyk check",
            "wide_uniform_box_containment_is_not_digit_accuracy": True,
        },
        "root_search_performed": False, "producer_or_verifier_imported": False,
        "kernel_or_external_command_started": False, "live_reference_request_performed": False,
        "input_or_budget_changed": False, "producer_files_modified": False,
        "scientific_adoption": "NOT_DECIDED; independent verification, chat audit and Judge decision remain separate",
        "started_utc": started, "record_preparation_finished_utc": utc_now(),
        "record_preparation_cpu_seconds": time.process_time() - cpu,
        "record_preparation_wall_seconds": time.monotonic() - wall,
        "timing_scope": "reading and comparison record preparation; excludes subsequent output/manifest writes; outer operator records full process time",
    }
    destination.mkdir(parents=False, exist_ok=False)
    write_jsonl(destination / "CERTIFICATE_INVENTORY.jsonl", inventory)
    write_jsonl(destination / "TRIANGULAR_FORMULA.jsonl", triangular)
    write_jsonl(destination / "JPL_COMPARISON.jsonl", jpl_rows)
    write_jsonl(destination / "REFLECTION_CHECKS.jsonl", reflections)
    write_json(destination / "CLASSICAL_RECORD.json", report)
    files = sorted(path for path in destination.iterdir() if path.is_file())
    with (destination / "CLASSICAL_RECORD_SHA256SUMS.txt").open("x", encoding="utf-8") as stream:
        for path in files:
            stream.write(digest(path) + "  " + path.name + "\n")
    print(json.dumps({"record_status": report["record_status"], "output": str(destination),
                      "certificate_inventory_rows": len(inventory), "triangular_formula_rows": len(triangular),
                      "jpl_status_counts": report["jpl_status_counts"],
                      "input_issue_variants": [item["variant"] for item in variant_metadata if item["issues"]],
                      "scientific_adoption": "NOT_DECIDED"}, sort_keys=True))
    return 2 if input_issues else 0


if __name__ == "__main__":
    sys.exit(main())
