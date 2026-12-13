"""Serialize the decision table from the ledger and check it against the exact grid."""

import csv
from fractions import Fraction
from io import StringIO
import json
from pathlib import Path
import re

from geoenclosure import check, ledger

from problem import MAX_DEPTH, MAX_VISITS, ORIGINS, WIDTHS, bounds, extent

COLUMNS = ("i", "j", "t_lo", "t_hi", "beta_lo", "beta_hi", "status", "count", "reason")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def csv_bytes(rows):
    stream = StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(sorted(rows))
    return stream.getvalue().encode("ascii")


def row(leaf):
    indices = []
    for (a, _), base, width in zip(leaf["box"], ORIGINS, WIDTHS, strict=True):
        index = (Fraction(a) - base) / width
        require(index.denominator == 1 and 0 <= index < 64, "off-grid endpoint")
        indices.append(int(index))
    t, beta = bounds(*indices, 1)
    require(leaf["box"] == [list(t), list(beta)] and leaf["calls"] == 1, "invalid cell")
    if leaf["decision"] == "DECIDED":
        match = re.fullmatch(r"roots=([1-9][0-9]*)", leaf["label"])
        require(match, "invalid count label")
        result = ("COUNTED", int(match[1]), "")
    else:
        reason = leaf["reason_code"]
        require(leaf["decision"] == "UNDECIDED" and reason in ("SIGN", "DEPTH", "INNER_LIMIT"),
                "unexpected decision")
        result = ("UNDECIDED", "", reason)
    return (*indices, *t, *beta, *result)


def check_trace(model, record, trace):
    """Reconstruct every dyadic strip and the crossing count without solving again."""
    require((trace["i"], trace["j"]) == record[:2], "trace index mismatch")
    visits, depth = trace["visits"], trace["max_depth"]
    require(1 <= visits <= MAX_VISITS and 0 <= depth <= MAX_DEPTH, "limits exceeded")
    require(0 <= trace["corner_evals"] <= 4 * visits, "corner count")
    stack = [(Fraction(0), Fraction(extent(model)), 0)]
    tags, starts = [], []
    depth_stop = False
    seen = deepest = 0
    parts = iter(trace["strips"])
    part = next(parts, None)
    while stack and seen < visits:
        a, b, d = stack.pop()
        seen += 1
        deepest = max(deepest, d)
        if part is not None and d == part[0]:
            tag = part[1]
            require(tag in ("E", "U", "D"), "unknown strip")
            if not tags or tag != tags[-1]:
                tags.append(tag)
                starts.append(str(a))
            part = next(parts, None)
        elif d < MAX_DEPTH:
            mid = (a + b) / 2
            stack.extend(((mid, b, d+1), (a, mid, d+1)))
        else:
            require(record[-1] == "DEPTH" and seen == visits, "unexpected depth stop")
            require(trace["blocked"] == [str(a), str(b)], "wrong blocked strip")
            depth_stop = True
            break
    require(part is None and seen == visits and deepest == depth, "inconsistent strip traversal")
    signs = trace["signs"]
    reason = record[-1]
    if reason == "DEPTH":
        require(depth_stop and depth == MAX_DEPTH and not signs, "depth reason")
        return
    if reason == "INNER_LIMIT":
        require(stack and visits == MAX_VISITS and not signs, "visit reason")
        require(trace["blocked"] == list(map(str, stack[-1][:2])), "wrong pending strip")
        return
    require(not stack and visits == 2 * len(trace["strips"]) - 1, "incomplete temperature cover")
    require(signs and all(s in (-1, 1) for s in signs) and signs[0] == 1, "invalid signs")
    if reason == "SIGN":
        require(len(signs) < len(tags) and trace["blocked"] == [starts[len(signs)]] * 2,
                "wrong blocked join")
        return
    require(trace["blocked"] is None and signs[-1] == -1, "end signs")
    crossings = 0
    for tag, left, right in zip(tags, signs[:-1], signs[1:], strict=True):
        if left != right:
            require(tag == ("U" if right > left else "D"), "wrong orientation")
            crossings += 1
    require(crossings == record[-2], "count mismatch")


def review(folder, model, window, header, traces=None):
    """Replay all probes. If traces are supplied, export and reread the two side files."""
    folder = Path(folder)
    name, i0, j0, n = window
    report = check.verify(folder, leaves=range(n*n), backend="arb")
    require(report.tiling.leaves == n*n and report.summary.calls == 2*n*n-1, "bad outer budget")
    require(all(value == ("INTERVAL_MATCH",)*6 for value in report.replay.values()),
            "incomplete replay")
    with (folder / "ledger.jsonl").open("rb") as f:
        require(f.readline() == ledger.header_bytes(header), "wrong registered header")
        rows = [row(json.loads(line)) for line in f]
    expected = [(i, j) for i in range(i0, i0+n) for j in range(j0, j0+n)]
    require([r[:2] for r in rows] == expected, f"wrong partition or order for {name}")
    side = folder / "strips.jsonl"
    table = folder / "cells.csv"
    if traces is not None:
        with side.open("x", encoding="ascii", newline="\n") as stream:
            for r, tr in zip(rows, traces, strict=True):
                stream.write(json.dumps(dict(i=r[0], j=r[1], **tr), separators=(",", ":")) + "\n")
        table.write_bytes(csv_bytes(rows))
    with side.open(encoding="ascii") as stream:
        for r, raw in zip(rows, stream, strict=True):
            check_trace(model, r, json.loads(raw))
    require(table.read_bytes() == csv_bytes(rows), "CSV and ledger disagree")
    return rows
