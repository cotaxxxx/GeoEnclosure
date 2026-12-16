"""Read-only replay of native leaves, terminal angular witnesses and CSV."""
import argparse
import csv
import io
import json
from pathlib import Path
import sys
from itertools import zip_longest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "package")]
from geoenclosure import box, check, enclose as en
from declarations import (BAND_CALLS, MAX_DEPTH, MIN_DEPTH, NAMES, PARAM_CALLS,
                          PARAM_DEPTH, PRECISION, registered, smoke_cells)
from kernel import Attempt, Geometry, packed
from records import ARTIFACTS, COLUMNS, csv_row, digest, line, metadata
from rules import branches, classify_band, fixed_check, invariant, pair, require


def recount(tags):
    """Walk gaps between signed exclusions, including the wrap-around gap."""
    answer = [0, 0, 0]
    cuts = [i for i, tag in enumerate(tags) if type(tag) is int]
    if not cuts:
        return answer if len(set(tags)) == 1 else None
    for l, r in zip(cuts, cuts[1:]+[cuts[0]+len(tags)]):
        labels = {tags[i % len(tags)] for i in range(l+1, r)}
        if len(labels) > 1:
            return None
        right = tags[r % len(tags)]
        if right != tags[l]:
            require(len(labels) == 1, "opposite signed neighbors")
            direction, family = labels.pop()
            require(right == direction, "invalid root orientation")
            answer[family] += 1
    return answer


def verify_circle(a, name, trace, stats):
    """Check the complete binary frontier or a failure prefix without searching."""
    frontier = trace["bands"]
    stack, tags = [(0, 0)], []
    calls = row = 0
    reason = None
    while stack:
        if calls == BAND_CALLS:
            reason = "INNER_LIMIT"
            break
        d, k = stack.pop()
        calls += 1
        if row == len(frontier) or frontier[row][:2] != [d, k]:
            require(d < MAX_DEPTH, "missing band")
            stack.extend(((d+1, 2*k+1), (d+1, 2*k)))
            continue
        values = a.evaluate(name, d, k)
        require(line(frontier[row]) == line([d, k, *values]), "angular witness mismatch")
        row += 1
        tag = classify_band(name, values)
        if tag is None:
            require(d == MAX_DEPTH, "early sign failure")
            reason = "SIGN"
            break
        require(type(tag) is int or d >= MIN_DEPTH, "candidate too coarse")
        tags.append(tag)
    require(row == len(frontier), "unused bands")
    expected = None
    if reason is None:
        require(not stack, "unfinished coverage")
        expected = recount(tags)
        reason = "OVERLAP" if expected is None else "ANSWER"
    require(line(trace) == line(dict(branch=name, calls=calls, bands=frontier,
                                     reason=reason, counts=expected)), "circle mismatch")
    stats["terminal_bands"] += row
    stats["circles"] += 1
    return expected, reason


def verify_cell(geo, domain, cell, observed, stats):
    it = iter(cell["attempts"])
    require(1 <= len(cell["attempts"]) <= PARAM_CALLS, "attempt count")

    def visit(sub, path):
        part = next(it, None)
        require(part is not None and part["path"] == path, "wrong parameter path")
        a = Attempt(geo, sub)
        require(part["observed"] == [packed(v) for v in a.native], "parameter probes")
        if not path:
            actual = [[str(t) for t in v.bounds()] for v in a.native]
            require(actual == observed, "native probes differ from classifier inputs")
        origin = not geo.c and all(lo == 0 for lo, hi in sub.bounds)
        counts, reason = None, "BOUNDARY"
        records = iter(part["circles"])
        if not origin:
            result = {}
            for name in branches(a.omit):
                trace = next(records, None)
                require(trace is not None, "missing circle")
                c, reason = verify_circle(a, name, trace, stats)
                if c is None:
                    break
                result[name] = c
                if name == "f":
                    fixed_check(c)
            else:
                counts = pair(result)
        require(list(records) == [], "extra circle")
        require(part["reason"] == reason and part["counts"] == counts, "attempt result")
        if counts is not None or origin or len(path) == PARAM_DEPTH:
            return counts, reason
        lo, hi = sub.split(len(path) % 2)
        first, why = visit(lo, path+"0")
        if first is None:
            return None, why
        second, why = visit(hi, path+"1")
        if second is None:
            return None, why
        if first != second:
            return None, "BOUNDARY"
        invariant(first)
        return first, "ANSWER"

    counts, reason = visit(domain, "")
    require(list(it) == [], "unexpected parameter attempt")
    require((counts, reason) == (cell["counts"], cell["reason"]), "cell mismatch")
    stats["attempts"] += len(cell["attempts"])
    if counts is not None:
        invariant(counts)


def layout(mode):
    chosen = smoke_cells() if mode == "smoke" else None

    def visit(i, j, w, h, path):
        if chosen is not None and not any(i <= x < i+w and j <= y < j+h
                                         for x, y in chosen):
            yield path, None
        elif w > 1:
            for child in (0, 1):
                yield from visit(i+child*(w//2), j, w//2, h, path+[[0, child]])
        elif h > 1:
            for child in (0, 1):
                yield from visit(i, j+child*(h//2), w, h//2, path+[[1, child]])
        else:
            yield path, (i, j)
    return list(visit(0, 0, 64, 64, []))


def verify(out):
    with (out/"angles.jsonl").open("rb") as inp:
        meta = json.loads(inp.readline())
    mode, model, backend = (meta[k] for k in ("mode", "model", "backend"))
    _, raw = registered(model, backend)
    expected = metadata(mode, model, backend, raw, meta["approval"])
    plan = layout(mode)
    replay = check.verify(out, leaves=range(len(plan)), backend=backend)
    require(replay.tiling.leaves == len(plan) and replay.summary.calls == 2*len(plan)-1,
            "wrong native tiling or budget")
    require(all(tuple(replay.replay[i]) == ("INTERVAL_MATCH",)*len(NAMES)
                for i in range(len(plan))), "incomplete native replay")
    stats = dict(circles=0, attempts=0, terminal_bands=0, selected=0, counted=0,
                 excluded=0, skipped_leaves=0, undecided=0, native_leaves=len(plan),
                 interval_matches=len(plan)*len(NAMES))
    csv_text = io.StringIO(newline="")
    writer = csv.writer(csv_text, lineterminator="\n")
    writer.writerow(COLUMNS)
    with en.precision(PRECISION, backend=backend), (out/"ledger.jsonl").open("rb") as native, (out/"angles.jsonl").open("rb") as inp:
        geo = Geometry(model)
        require(native.readline() == raw, "changed native header")
        require(inp.readline() == line(expected), "unregistered source or mode")
        for entry, data in zip_longest(plan, native):
            require(entry is not None and data is not None, "native length")
            path, key = entry
            leaf = json.loads(data)
            require(leaf["path"] == path and leaf["calls"] == 1, "wrong grid order")
            if key is None:
                require(leaf["decision"] == "UNDECIDED" and
                        leaf["reason_code"] == "INCOMPLETE", "off-selection claim")
                stats["skipped_leaves"] += 1
                continue
            i, j = key
            row = inp.readline()
            cell = json.loads(row)
            require(row == line(cell) and (cell["i"], cell["j"]) == key, "cell order")
            domain = box.Box(leaf["box"], backend=backend)
            verify_cell(geo, domain, cell, leaf["observed"], stats)
            counts = cell["counts"]
            if counts is None:
                result = ("UNDECIDED", None, cell["reason"])
                stats["undecided"] += 1
            else:
                result = ("DECIDED", "roots="+str(sum(counts)), "ANSWER")
                stats["counted"] += 1
            require((leaf["decision"], leaf["label"], leaf["reason_code"]) == result,
                    "native decision mismatch")
            stats["selected"] += 1
            writer.writerow(csv_row(i, j, cell))
        require(not inp.read(1), "excess certificate rows")
    require((out/"cells.csv").read_bytes() == csv_text.getvalue().encode(), "CSV mismatch")
    require(replay.summary.claimed.leaves == stats["counted"] and
            replay.summary.excluded.leaves == 0 and
            replay.summary.undecided.leaves == stats["undecided"]+stats["skipped_leaves"],
            "category mismatch")
    return stats


def manifest(out):
    return "".join(digest(out/f)+"  "+f+"\n" for f in ARTIFACTS).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    folder = parser.parse_args().output
    require((folder/"SHA256SUMS.txt").read_bytes() == manifest(folder), "file digests")
    report = verify(folder)
    stored = json.loads((folder/"verification.json").read_bytes())
    require(stored["stats"] == report and stored["status"] == "PASS", "different replay")
    print("PASS", json.dumps(report, sort_keys=True))
