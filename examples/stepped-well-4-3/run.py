"""Astra 4-3. Run the registered pilot or the approved research-PC job."""

import argparse
import csv
import json
from collections import Counter
from dataclasses import asdict
from fractions import Fraction
from pathlib import Path
from time import perf_counter

from geoenclosure import check, cover, ledger

from phase import InconsistentCount, Rows, classifier
from registration import (BACKENDS, GRID, HERE, MODELS, N_PROBES, PRODUCTION,
                          cell_bounds, check_registration, make_header, pilot_cells)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_leaf(leaf, key, cell):
    expected_box = [list(pair) for pair in cell_bounds(key)]
    require(leaf["box"] == expected_box, f"misplaced cell {key}")
    if cell.count is None:
        expected = "UNDECIDED", None
    elif cell.count == 0:
        expected = "NO_SOLUTION", None
    else:
        expected = "DECIDED", f"roots={cell.count}"
    require((leaf["decision"], leaf["label"]) == expected
            and leaf["reason_code"] == cell.reason and leaf["calls"] == 1,
            f"wrong ledger decision at {key}")
    require(leaf["observed"] == [list(pair) for pair in cell.observed],
            f"observation endpoints differ from classifier at {key}")


def run_one(header, registered, directory, requested, rows):
    require(ledger.header_bytes(header) == registered, f"wrong header for {directory}")
    results = {}
    decide = classifier(header, results, rows)
    start = perf_counter()
    summary = cover.run(header, decide, out=directory)
    written = perf_counter()
    n = len(requested)
    require(results.keys() == requested, f"wrong cell selection in {directory}")
    require(summary.calls == header.budget == 2 * n - 1, "wrong outer call count")
    require(summary.total.leaves == n and summary.excluded.leaves == 0,
            "unexpected leaf count or exclusion")
    require(summary.total.volume * 256 == n, "wrong area")
    start_replay = perf_counter()
    report = check.verify(directory, leaves=range(n), backend=header.backend)
    replayed = perf_counter()
    require(report.summary == summary and report.tiling.leaves == n, "summary mismatch")
    expected = ("INTERVAL_MATCH",) * N_PROBES
    require(all(report.replay[k] == expected for k in range(n)), "incomplete replay")
    with (directory / "ledger.jsonl").open("rb") as stream:
        require(stream.readline() == registered, "stored header differs from registration")
        for (key, result), line in zip(results.items(), stream, strict=True):
            check_leaf(json.loads(line), key, result)
    return results, written - start, replayed - start_replay


def save_and_check(directory, results):
    path = directory / "cells.csv"
    with path.open("x", encoding="ascii", newline="") as cells, \
            (directory / "corners.jsonl").open("x", encoding="ascii", newline="") as notes:
        writer = csv.writer(cells, lineterminator="\n")
        writer.writerow(("i", "j", "status", "N", "reason"))
        for i, j in sorted(results, key=lambda pair: (pair[1], pair[0])):
            cell = results[i, j]
            if cell.count is None:
                writer.writerow((i, j, "UNDECIDED", "", cell.reason))
            else:
                writer.writerow((i, j, "COUNTED", cell.count, cell.reason))
            obj = dict(i=i, j=j, lower=asdict(cell.lo), upper=asdict(cell.hi))
            notes.write(json.dumps(obj, separators=(",", ":")) + "\n")

    # Independent row-order check on the actual file. Never reset at an open cell.
    last = {}
    seen = set()
    with path.open(encoding="ascii", newline="") as cells:
        for row in csv.DictReader(cells):
            i, j = int(row["i"]), int(row["j"])
            key = i, j
            require(key in results and key not in seen, "invalid key in cells.csv")
            seen.add(key)
            cell = results[key]
            require(row["reason"] == cell.reason, "wrong reason in cells.csv")
            if row["status"] == "UNDECIDED":
                require(row["N"] == "" and cell.count is None, "invalid undecided row")
                continue
            n = int(row["N"])
            require(row["status"] == "COUNTED" and n == cell.count, "invalid counted row")
            if j in last:
                prev_i, prev_n = last[j]
                require(prev_i < i, "wrong row order")
                if n < prev_n:
                    raise InconsistentCount(
                        f"{directory.name}, j={j}: i={prev_i}, N={prev_n} -> i={i}, N={n}")
            last[j] = i, n
    require(seen == results.keys(), "missing cells in cells.csv")


def run_group(stage, model, backend, directory):
    raw = (HERE / "headers" / f"{stage}-{model}-{backend}.jsonl").read_bytes()
    rows = Rows()
    results = {}
    elapsed = replay = 0.0
    if stage == "pilot":
        directory.mkdir()
        for key, line in zip(pilot_cells(), raw.splitlines(keepends=True), strict=True):
            path = directory / ("cell-%02d-%02d" % key)
            part, t, v = run_one(make_header(model, backend, key), line, path, {key}, rows)
            results.update(part)
            elapsed += t
            replay += v
    elif stage == "full":
        keys = {(i, j) for j in range(GRID) for i in range(GRID)}
        results, elapsed, replay = run_one(
            make_header(model, backend), raw, directory, keys, rows)
    else:
        raise ValueError("unregistered run stage")
    save_and_check(directory, results)
    counts = Counter(cell.count for cell in results.values())
    reasons = Counter(cell.reason for cell in results.values())
    row = dict(model=model, backend=backend, cells=len(results),
               counted=len(results) - counts[None], excluded=0, undecided=counts[None],
               BOUNDARY=reasons["BOUNDARY"], SIGN=reasons["SIGN"],
               cover_seconds=f"{elapsed:.6f}", replay_seconds=f"{replay:.6f}")
    for n in range(7):
        row[f"N{n}"] = counts[n]
    require(sum(counts[n] for n in range(7)) == row["counted"],
            "count exceeds the two half-phase bounds")
    return results, row


def overlaps(pair1, pair2):
    a, b = map(Fraction, pair1)
    c, d = map(Fraction, pair2)
    return max(a, c) <= min(b, d)


def compare(model, left, right):
    require(left.keys() == right.keys(), "different pilot cells")
    differences = []
    for key in sorted(left):
        a, b = left[key], right[key]
        if (a.count, a.reason, a.lo, a.hi) != (b.count, b.reason, b.lo, b.hi):
            differences.append(f"- {model} {key}　stdlib {a.lo}/{a.hi}　arb {b.lo}/{b.hi}")
        for index, (x, y) in enumerate(zip(a.observed, b.observed, strict=True)):
            if not overlaps(x, y):
                differences.append(f"- {model} {key}　観測 {index} が交わらない。{x} と {y}")
    return differences


def run(stage, directory):
    check_registration()
    directory.mkdir(parents=True, exist_ok=False)
    rows, differences = [], []
    for model in MODELS:
        (directory / model).mkdir()
        groups = {}
        for backend in BACKENDS if stage == "pilot" else (PRODUCTION,):
            groups[backend], row = run_group(stage, model, backend, directory / model / backend)
            rows.append(row)
            print(json.dumps(row), flush=True)
        if stage == "pilot":
            differences.extend(compare(model, groups["stdlib"], groups["arb"]))
    with (directory / "metrics.csv").open("x", encoding="ascii", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    summary = [f"# 4-3　{stage}　実行記録", "",
               f"各組 {rows[0]['cells']} 区画。全葉で {N_PROBES} 観測の再生が一致した。",
               "計上区画の R 方向の減少はない。DIAGNOSTIC_ONLY。", ""]
    if stage == "pilot":
        summary.extend(differences or ["両背面の判定と角の記録が一致し、対応する観測区間はすべて交わった。"])
    (directory / "SOFTWARE_FINDINGS.md").write_bytes(("\n".join(summary) + "\n").encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("pilot", "full"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--judge-approved", action="store_true",
                        help="Dig only, after approval on the research PC")
    args = parser.parse_args()
    if args.stage == "full" and not args.judge_approved:
        parser.error("full is reserved for Dig on the research PC after Judge approval")
    if args.stage == "pilot" and args.judge_approved:
        parser.error("omit --judge-approved for the pilot")
    directory = args.out.resolve()
    try:
        run(args.stage, directory)
    except InconsistentCount as exc:
        (directory / "SOFTWARE_FINDINGS.md").write_bytes(
            f"# 4-3　単調性違反のため停止\n\n{exc}\n".encode())
        raise


if __name__ == "__main__":
    main()
