"""Experiment 4-1 primary driver. See README.md. Verification is read-only."""

import argparse
from collections import Counter
import csv
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter, process_time

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parents[1] / "package"
sys.path.insert(0, str(PACKAGE))
sys.path.insert(0, str(HERE))

from geoenclosure import check, cover, enclose as en, ledger
from model import Calls, Model, TYPES, check_euler
from registration import BETA, BITS, JOBS, KAPPAS, PILOT, header

FIELDS = ["i", "j", "status", *TYPES, "reason"]
HEADERS = HERE / "headers.jsonl"


def digest(data):
    return sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def register():
    require(len(set(PILOT)) == len(PILOT) == 24 and
            all(0 <= x < 64 for pair in PILOT for x in pair), "invalid pilot")
    lines = [ledger.header_bytes(header(*job, Calls())) for job in JOBS]
    with HEADERS.open("xb") as f:
        f.writelines(lines)
    print(digest(b"".join(lines)), HEADERS.name)
    for job, line in zip(JOBS, lines):
        print(digest(line), *job)


def registered(job, call):
    lines = HEADERS.read_bytes().splitlines(keepends=True)
    require(len(lines) == len(JOBS), "wrong number of registrations")
    h = header(*job, call)
    line = lines[JOBS.index(job)]
    require(call(ledger.header_bytes, h) == line, "header changed since registration")
    return h, line


def grid(bounds):
    coordinates = [(Q(str(x))+base)*scale for pair, base, scale in zip(bounds, (8, 4), (4, 8))
                   for x in pair]
    require(len(coordinates) == 4 and all(q.denominator == 1 for q in coordinates),
            "non-grid boundaries")
    i, end_i, j, end_j = map(int, coordinates)
    require(0 <= i < end_i <= 64 and 0 <= j < end_j <= 64, "invalid grid")
    return i, end_i, j, end_j


def skip(indices):
    i, end_i, j, end_j = indices
    return not any(i <= x < end_i and j <= y < end_j for x, y in PILOT)


def verify(directory, job, line, call):
    scope, backend, name = job
    raw = (directory / "ledger.jsonl").read_bytes().splitlines(keepends=True)
    require(raw[0] == line, "ledger differs from registration")
    report = call(check.verify, directory, backend=backend, leaves=range(len(raw)-1))
    require(all(matches == ("INTERVAL_MATCH",)*11 for matches in report.replay.values())
            and len(report.replay) == len(raw)-1, "non-finite or missing replay")
    with (directory / "cells.csv").open(encoding="ascii", newline="") as f:
        reader = csv.reader(f)
        require(next(reader) == FIELDS, "CSV column names")
        rows = list(reader)
    expected = sorted(PILOT) if scope == "pilot" else [(i,j) for i in range(64) for j in range(64)]
    require(len(rows) == len(expected), "CSV length")
    n = 0
    for data in raw[1:]:
        leaf = json.loads(data)
        indices = grid(leaf["box"])
        if leaf["decision"] == "EXCLUDED":
            require(scope == "pilot" and skip(indices) and leaf["reason_code"] == "X_PILOT",
                    "unregistered exclusion")
            continue
        i, end_i, j, end_j = indices
        require((end_i-i, end_j-j) == (1, 1) and (i,j) == expected[n], "cell identity")
        row = rows[n]
        require(len(row) == len(FIELDS) and row[:2] == [str(i),str(j)], "row identity")
        if row[2] == "COUNTED":
            require(all(re.fullmatch("0|[1-9][0-9]*", s) for s in row[3:6]), "invalid counts")
            counts = tuple(map(int, row[3:6]))
            check_euler(counts, (name, i, j))
            require(not row[6] and leaf["decision"] == "DECIDED" and
                    leaf["label"] == f"roots={sum(counts)}", "count mismatch")
        else:
            require(row[2:6] == ["UNDECIDED", "", "", ""] and
                    leaf["decision"] == "UNDECIDED" and row[6] == leaf["reason_code"],
                    "status or reason mismatch")
        n += 1
    require(n == len(rows), "non-excluded leaf count")
    return report.summary, Counter(row[6] or "COUNTED" for row in rows)


def run(directory, job, judge):
    scope, backend, name = job
    call = Calls()
    h, line = registered(job, call)
    rows = []
    start, cpu = perf_counter(), process_time()
    with call(en.precision, BITS, backend=backend):
        model = Model(KAPPAS[name], backend, call)

        def classify(tile):
            indices = grid(tile.bounds)
            if scope == "pilot" and skip(indices):
                return call(cover.EXCLUDED, "X_PILOT")
            i, end_i, j, end_j = indices
            if end_i-i > 1:
                return call(cover.SPLIT, 0)
            if end_j-j > 1:
                return call(cover.SPLIT, 1)
            reason, counts = model.solve(tile, (name, i, j))
            if reason:
                rows.append([i, j, "UNDECIDED", "", "", "", reason])
                return call(cover.UNDECIDED, reason)
            rows.append([i, j, "COUNTED", *counts, ""])
            return call(cover.DECIDED, f"roots={sum(counts)}")

        result = call(cover.run, h, classify, out=directory)
    elapsed, seconds = perf_counter()-start, process_time()-cpu
    with (directory/"cells.csv").open("x", encoding="ascii", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(FIELDS)
        writer.writerows(rows)
    before = perf_counter()
    summary, reasons = verify(directory, job, line, call)
    require(summary.ledger_sha256 == result.ledger_sha256, "different ledger")
    record = dict(job=job, beta=BETA, judge_execution=judge, evidence_grade="DIAGNOSTIC_ONLY",
        header_sha256=digest(line), elapsed_s=round(elapsed, 6), cpu_s=round(seconds, 6),
        replay_elapsed_s=round(perf_counter()-before, 6), cells=len(rows), statuses=reasons,
        outer_calls=summary.calls, inner=model.stats, public_calls=call.totals,
        leaves_and_volume={key: [totals.leaves, str(totals.volume)] for key, totals in
                           [("claimed", summary.claimed), ("excluded", summary.excluded),
                            ("undecided", summary.undecided)]},
        files={f:digest((directory/f).read_bytes()) for f in ("ledger.jsonl","CLAIMS.md","cells.csv")})
    with (directory/"run.json").open("x", encoding="utf-8") as f:
        print(json.dumps(record, indent=2, sort_keys=True), file=f)
    print(json.dumps(record, sort_keys=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("register", "pilot", "full", "verify"))
    parser.add_argument("--scope", choices=("pilot", "full"))
    parser.add_argument("--backend", choices=("stdlib", "arb"))
    parser.add_argument("--model", choices=KAPPAS)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--judge-execution")
    a = parser.parse_args()
    if a.action == "register":
        register()
        return
    if a.action != "verify":
        require(a.scope is None, "--scope is for verify only")
    job = (a.scope if a.action == "verify" else a.action, a.backend, a.model)
    require(job in JOBS and a.out is not None, "need a registered job and --out")
    if a.action == "verify":
        call = Calls()
        _, line = registered(job, call)
        summary, reasons = verify(a.out, job, line, call)
        record = json.loads((a.out/"run.json").read_text(encoding="utf-8"))
        require(record["header_sha256"] == digest(line) and record["job"] == list(job)
                and record["statuses"] == reasons and record["files"] ==
                {f:digest((a.out/f).read_bytes()) for f in ("ledger.jsonl","CLAIMS.md","cells.csv")},
                "record mismatch")
        print("VERIFIED", *job, summary.ledger_sha256, summary.total.leaves, "leaves")
        return
    if a.action == "full":
        require(re.fullmatch("[0-9a-f]{40}", a.judge_execution or ""),
                "Research PC only. Supply Judge's full approval commit.")
    else:
        require(a.judge_execution is None, "no production approval argument for pilot")
    run(a.out, job, a.judge_execution)


if __name__ == "__main__":
    main()
