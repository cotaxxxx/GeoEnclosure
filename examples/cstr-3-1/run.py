"""GeoEnclosure 3-1. Use smoke locally, verify for read-only checks, full once on the research PC."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import platform
import re
import sys
from time import perf_counter_ns, process_time_ns

ROOT = Path(__file__).resolve().parent
PACKAGE = ROOT.parents[1] / "package"
sys.path.insert(0, str(PACKAGE))

from geoenclosure import __version__, cover, ledger
from classify import classify
from problem import MODELS, cases, windows
from records import csv_bytes, require, review

GE_COMMIT = "b245c56e4f7412e685147155ce5f130f4c136337"
REGISTRATION = "bbe40d312768beb7cabe24eb7d09bc6f6a8b9ba1"
DIGESTS = {
    "DESIGN.md": "4f2d5f1d6fa4daf9d93567a15853cec6b0a8c0d35d18cac6465afec7bb08612e",
    "problem.py": "408010b89f03f91e8e2c2883d6a9bdbd376d4ff5e4aa50eba344e5d43142b4be",
    "registered/package.sha256": "8a4f0fe40ee832cc6b8609fb8b810ffd8f719f6fb0d651e1129500fdaf080411",
    "registered/series.jsonl": "43e8768713dc74eb703fdd38629c314da1d6d3a8e6e57fc89757cd576714d6ec",
    "registered/single.jsonl": "6d7166be0444d93592cdc26e4e3838275ccc6b996968296896e89c2873a87995",
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def preflight():
    require(__version__ == "0.2.0", "package version")
    for name, wanted in DIGESTS.items():
        require(digest(ROOT / name) == wanted, f"changed registration {name}")
    for line in (ROOT / "registered/package.sha256").read_text("ascii").splitlines():
        wanted, name = line.split()
        require(digest(PACKAGE / name) == wanted, f"changed package {name}")
    planned = {}
    for model in MODELS:
        entries = list(cases(model))
        raw = (ROOT / "registered" / (model + ".jsonl")).read_bytes()
        require(b"".join(ledger.header_bytes(h) for _, h in entries) == raw,
                "header mismatch, check python-flint and FLINT versions")
        require([key for key, _ in entries] == [w[0] for w in windows()], "wrong order")
        planned[model] = dict(entries)
    return planned


def execute(folder, model, window, header):
    traces = []
    times = []

    def timed(tile):
        start = perf_counter_ns()
        decision = classify(model, tile, traces)
        elapsed = perf_counter_ns() - start
        if decision.kind != "SPLIT":
            times.append(elapsed)
        return decision

    start, cpu = perf_counter_ns(), process_time_ns()
    summary = cover.run(header, timed, out=folder)
    produced = perf_counter_ns()
    rows = review(folder, model, window, header, traces)
    wall_ns, cpu_ns = perf_counter_ns() - start, process_time_ns() - cpu
    require(len(times) == len(rows), "missing terminal timings")
    stats = dict(model=model, window=window[0], cells=len(rows), calls=summary.calls,
                 terminal_ns=sum(times), production_ns=produced-start, wall_ns=wall_ns,
                 cpu_ns=cpu_ns, visits=sum(t["visits"] for t in traces),
                 max_depth=max(t["max_depth"] for t in traces),
                 ledger_sha256=summary.ledger_sha256)
    return rows, stats


def totals(rows):
    return dict(sorted(Counter(str(r[-2]) if r[-3] == "COUNTED" else r[-1]
                               for r in rows).items()))


def estimates(stats):
    samples = [r for r in stats if r["window"].startswith("sample-")]
    patch, = [r for r in stats if r["window"] == "patch"]
    require(len(samples) == 20 and patch["cells"] == 4, "timing sample incomplete")
    overhead = (patch["wall_ns"] - patch["terminal_ns"]) / 4
    baseline = sum(r["terminal_ns"] for r in samples) / 20
    alternate = sum(r["terminal_ns"] for r in stats) / 24
    return dict(mean_terminal_ns=baseline, patch_overhead_ns=overhead,
                projected_seconds=4096 * (baseline + overhead) / 1e9,
                all24_seconds=4096 * (alternate + overhead) / 1e9)


def artifacts(out):
    return {p.relative_to(out).as_posix(): digest(p) for p in sorted(out.rglob("*"))
            if p.is_file() and p != out / "run.json"}


def run(args):
    planned = preflight()
    if args.mode == "preflight":
        print("OK", GE_COMMIT, REGISTRATION, "44 headers, no classifications")
        return
    out = args.out
    checking = args.mode == "verify"
    if checking:
        report = json.loads((out / "run.json").read_bytes())
        require(report["package_commit"] == GE_COMMIT and report["registration"] == REGISTRATION,
                "wrong provenance")
        require(report["files"] == artifacts(out), "output digests disagree")
        mode = report["mode"]
        require(mode in ("smoke", "full"), "unknown run type")
    else:
        mode = args.mode
        out.mkdir(parents=True, exist_ok=False)
        report = dict(mode=mode, package_commit=GE_COMMIT, registration=REGISTRATION,
                      judge_execution=args.judge_execution, python=platform.python_version(),
                      backend="arb", python_flint_version="0.9.0", flint_version="3.6.0",
                      models={})
    full = mode == "full"
    overall, cpu = perf_counter_ns(), process_time_ns()
    for model in MODELS:
        base = out / model
        stats, rows = [], []
        for window in windows():
            name = window[0]
            if (name == "full") != full:
                continue
            h = planned[model][name]
            folder = base if full else base / name
            if checking:
                data = review(folder, model, window, h)
            else:
                data, timing = execute(folder, model, window, h)
                stats.append(timing)
            rows.extend(data)
        size = 4096 if full else 24
        require(len(rows) == len({r[:2] for r in rows}) == size, "wrong cell set")
        table = base / "cells.csv"
        if not checking and not full:
            table.write_bytes(csv_bytes(rows))
        require(table.read_bytes() == csv_bytes(rows), "combined table mismatch")
        result = totals(rows)
        if checking:
            require(report["models"][model]["totals"] == result, "saved totals mismatch")
        else:
            entry = dict(totals=result, windows=stats)
            if not full:
                entry["estimate"] = estimates(stats)
            report["models"][model] = entry
        print(model, len(rows), result, "all probes matched", flush=True)
    if not checking:
        report.update(wall_ns=perf_counter_ns()-overall, cpu_ns=process_time_ns()-cpu,
                      files=artifacts(out))
        (out / "run.json").write_bytes((json.dumps(report, indent=2) + "\n").encode("ascii"))
    print("OK", mode, "run.json SHA-256", digest(out / "run.json"))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["preflight", "smoke", "full", "verify"])
    p.add_argument("--out", type=Path)
    p.add_argument("--judge-execution", help="40 hex digits of the Judge execution approval for full")
    args = p.parse_args()
    if (args.mode == "preflight") != (args.out is None):
        p.error("--out is required except for preflight")
    if args.mode == "full":
        if not re.fullmatch("[0-9a-f]{40}", args.judge_execution or ""):
            p.error("full requires --judge-execution with the approval commit")
    elif args.judge_execution is not None:
        p.error("--judge-execution is only for full")
    run(args)


if __name__ == "__main__":
    main()
