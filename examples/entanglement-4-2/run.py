"""Astra 4-2. Run both models on both backends into a new directory."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from time import perf_counter

from geoenclosure import check, cover, ledger

from classify import Contradiction, classifier
from registration import (BACKENDS, GRID, HERE, MODELS, PROBES, cell_bounds,
                          check_registration, make_header, pilot_cells)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_leaf(leaf, key, result):
    expected_box = [list(pair) for pair in cell_bounds(key)]
    require(leaf["box"] == expected_box, f"wrong grid cell at {key}")
    expected = ("DECIDED" if result.label else "UNDECIDED", result.label, result.reason)
    actual = leaf["decision"], leaf["label"], leaf["reason_code"]
    require(actual == expected and leaf["calls"] == 1, f"decision mismatch at {key}")
    require(leaf["observed"] == [list(x) for x in result.observed],
            f"probe endpoints differ from classifier at {key}")


def run_ledger(header, registered, directory, requested):
    """Time cover.run and full observation replay separately."""
    require(ledger.header_bytes(header) == registered, f"wrong header for {directory}")
    results = {}
    decide = classifier(header, results)
    start = perf_counter()
    summary = cover.run(header, decide, out=directory)
    written = perf_counter()
    require(results.keys() == requested, f"wrong cell selection in {directory}")
    n = len(requested)
    require(summary.calls == header.budget == 2 * n - 1, "wrong classifier call count")
    require(summary.total.leaves == n and summary.excluded.leaves == 0,
            "unexpected leaf count or exclusion")
    require(summary.total.volume * GRID**2 == n, "wrong area")
    start_replay = perf_counter()
    report = check.verify(directory, leaves=range(n), backend=header.backend)
    replayed = perf_counter()
    require(report.summary == summary and report.tiling.leaves == n, "summary divergence")
    expected = ("INTERVAL_MATCH",) * len(PROBES)
    require(all(report.replay[k] == expected for k in range(n)), "incomplete replay")
    with (directory / "ledger.jsonl").open("rb") as stream:
        require(stream.readline() == registered, "stored header differs from registration")
        for (key, result), line in zip(results.items(), stream, strict=True):
            check_leaf(json.loads(line), key, result)
    return results, written - start, replayed - start_replay


def save_cells(directory, results):
    with (directory / "cells.csv").open("x", encoding="ascii", newline="") as cells, \
            (directory / "traces.jsonl").open("x", encoding="ascii", newline="") as traces:
        writer = csv.writer(cells, lineterminator="\n")
        writer.writerow(("i", "j", "status", "class", "reason"))
        for i, j in sorted(results, key=lambda pair: (pair[1], pair[0])):
            result = results[i, j]
            writer.writerow((i, j, result.status, result.label or "", result.reason))
            row = dict(i=i, j=j, calls=len(result.visits), depth=result.depth,
                       visits=result.visits)
            traces.write(json.dumps(row, separators=(",", ":")) + "\n")


def run_group(stage, model, backend, directory):
    raw = (HERE / "headers" / f"{stage}-{model}-{backend}.jsonl").read_bytes()
    lines = raw.splitlines(keepends=True)
    results = {}
    elapsed = replay = 0.0
    if stage == "pilot":
        directory.mkdir()
        for key, line in zip(pilot_cells(), lines, strict=True):
            leaf_dir = directory / ("cell-%02d-%02d" % key)
            part, t, v = run_ledger(make_header(model, backend, key), line, leaf_dir, {key})
            results.update(part)
            elapsed += t
            replay += v
    elif stage == "full":
        keys = {(i, j) for j in range(GRID) for i in range(GRID)}
        results, elapsed, replay = run_ledger(
            make_header(model, backend), raw, directory, keys)
    else:
        raise ValueError("unknown run stage")

    for key in ((21, 0), (45, 0), (0, 63)):
        require(results[key].label is None, f"boundary cell {key} was counted")
    save_cells(directory, results)
    count = Counter(result.label or result.reason for result in results.values())
    row = dict(model=model, backend=backend, cells=len(results),
               SEP=count["SEP"], ENT=count["ENT"], BELL=count["BELL"],
               excluded=0, undecided=sum(r.label is None for r in results.values()),
               DEPTH=count["DEPTH"], INNER_LIMIT=count["INNER_LIMIT"],
               BOUNDARY=count["BOUNDARY"],
               inner_calls=sum(len(r.visits) for r in results.values()),
               max_depth=max(r.depth for r in results.values()),
               cover_seconds=f"{elapsed:.6f}", replay_seconds=f"{replay:.6f}")
    return results, row


def compare(model, standard, arb):
    """Distinguish different labels from differences in traces or exact endpoints."""
    require(standard.keys() == arb.keys(), f"{model} backend grids differ")
    differences = []
    for key in sorted(standard):
        left, right = standard[key], arb[key]
        changed = [name for name in ("status", "label", "reason", "observed", "visits")
                   if getattr(left, name) != getattr(right, name)]
        if changed:
            def description(result):
                return f"{result.status}/{result.label or '-'}/{result.reason}"
            differences.append(f"- {model} {key}　{', '.join(changed)}　"
                               f"stdlib {description(left)}　arb {description(right)}")
    return differences


def run(stage, directory):
    check_registration()
    directory.mkdir(parents=True, exist_ok=False)
    rows, differences = [], []
    for model in MODELS:
        (directory / model).mkdir()
        both = {}
        for backend in BACKENDS:
            group = directory / model / backend
            both[backend], row = run_group(stage, model, backend, group)
            rows.append(row)
            print(json.dumps(row), flush=True)
        differences.extend(compare(model, both["stdlib"], both["arb"]))

    with (directory / "metrics.csv").open("x", encoding="ascii", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    summary = [
        f"# 4-2　{stage}　背面の比較", "",
        f"模型ごとに {rows[0]['cells']} 区画を照合した。全葉で登録した8式の再生が一致した。",
        "比較項目は判定、分類、理由、区画全体の観測端点、区画内の探索経路と符号。",
        "判定の数学的な妥当性は別途検査する。DIAGNOSTIC_ONLY。", "",
        *(differences or ["両背面に相違は見つからなかった。"]),
    ]
    (directory / "SOFTWARE_FINDINGS.md").write_bytes(("\n".join(summary) + "\n").encode())
    print("Backend differences:", len(differences))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("pilot", "full"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--judge-approved", action="store_true",
                        help="full run only, by Dig after Judge approval on the research PC")
    args = parser.parse_args()
    if args.stage == "full" and not args.judge_approved:
        parser.error("full is reserved for Dig on the research PC after Judge approval")
    if args.stage == "pilot" and args.judge_approved:
        parser.error("omit --judge-approved for the pilot")
    directory = args.out.resolve()
    try:
        run(args.stage, directory)
    except Contradiction as exc:
        (directory / "SOFTWARE_FINDINGS.md").write_bytes(
            f"# 4-2　矛盾のため停止\n\n{exc}\n".encode())
        raise


if __name__ == "__main__":
    main()
