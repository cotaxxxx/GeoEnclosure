"""Exact rectangular ledger and bounded archival I/O; no problem evaluations."""

import hashlib
import json
import os
import time
from fractions import Fraction
from pathlib import Path

STATUSES = ("INCONSISTENT", "PARTIAL", "BUDGET", "UNRESOLVED", "COVERED")
TERMINAL_KINDS = frozenset({
    "FAR", "NEAR_1", "NEAR_2", "ROOT_TUBE", "SIGN", "UNRESOLVED", "UNPROCESSED",
})
POSITIVE_KINDS = frozenset({"FAR", "NEAR_1", "NEAR_2", "SIGN"})


def canonical_fraction(value):
    if not isinstance(value, str):
        raise ValueError("expected a canonical rational string")
    number = Fraction(value)
    if str(number) != value:
        raise ValueError("noncanonical rational string")
    return number


def parse_box(raw):
    if len(raw) != 3 or any(len(pair) != 2 for pair in raw):
        raise ValueError("a box has exactly three endpoint pairs")
    box = tuple(tuple(canonical_fraction(value) for value in pair) for pair in raw)
    if any(lo > hi for lo, hi in box):
        raise ValueError("reversed box")
    return box


def box_json(box):
    return [[str(lo), str(hi)] for lo, hi in box]


def volume(box):
    result = Fraction(1)
    for lo, hi in box:
        if lo > hi:
            raise ValueError("reversed box in volume")
        result *= hi - lo
    return result


def node_id(slab, path):
    if type(slab) is not int or slab < 0 or any(char not in "01" for char in path):
        raise ValueError("invalid slab or binary path")
    return f"slab{slab:04d}" + ("/" + path if path else "")


def split_box(box, depth):
    axis = depth % 3
    lo, hi = box[axis]
    if lo >= hi:
        raise ValueError("fixed split direction has zero width")
    mid = (lo + hi) / 2
    return axis, (box[:axis] + ((lo, mid),) + box[axis + 1:],
                  box[:axis] + ((mid, hi),) + box[axis + 1:])


def json_line(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False) + "\n"


def write_json(path, value, replace=False):
    path = Path(path)
    if path.exists() and not replace:
        raise FileExistsError(path)
    temp = path.with_name(path.name + ".tmp")
    with temp.open("x", encoding="utf-8") as stream:
        stream.write(json_line(value))
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)


def sha256_file(path, check=None):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while True:
            if check is not None:
                check()
            chunk = stream.read(1024 * 1024)
            if not chunk:
                return digest.hexdigest()
            digest.update(chunk)


def verify_manifest(directory, name="SHA256SUMS.txt"):
    directory = Path(directory).resolve()
    seen = set()
    for line in (directory / name).read_text(encoding="utf-8").splitlines():
        digest, relative = line.split("  ", 1)
        path = Path(relative)
        if (len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest)
                or path.is_absolute() or ".." in path.parts or relative in seen
                or not (directory / path).resolve().is_relative_to(directory)):
            raise ValueError("invalid or duplicate manifest entry")
        if sha256_file(directory / path) != digest:
            raise ValueError(f"manifest checksum mismatch: {relative}")
        seen.add(relative)
    return seen


def write_result_manifest(directory, check=None):
    directory = Path(directory)
    name = "RESULT_SHA256SUMS.txt"
    temp = directory / (name + ".tmp")
    with temp.open("x", encoding="utf-8") as stream:
        for path in sorted(directory.rglob("*")):
            if path.is_file() and path.name not in {name, name + ".tmp"}:
                if check is not None:
                    check()
                stream.write(f"{sha256_file(path, check)}  {path.relative_to(directory).as_posix()}\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, directory / name)


def worse_status(*states):
    return min(states, key=STATUSES.index)


class RunStopped(Exception):
    def __init__(self, status, reason):
        if status not in STATUSES:
            raise ValueError("unknown stop status")
        super().__init__(reason)
        self.status, self.reason = status, reason


class BudgetClock:
    """A single worker's budget starts before slab/root preparation."""

    def __init__(self, budget, stop_requested=None):
        self.start_wall = time.monotonic()
        self.start_cpu = time.process_time()
        self.budget = budget
        self.stop_requested = stop_requested or (lambda: False)
        self.evaluated_boxes = 0

    def elapsed(self):
        return time.process_time() - self.start_cpu, time.monotonic() - self.start_wall

    def check(self):
        if self.stop_requested():
            raise RunStopped("PARTIAL", "operator interruption")
        cpu, wall = self.elapsed()
        if cpu >= self.budget["cpu_seconds"]:
            raise RunStopped("BUDGET", "CPU budget reached")
        if wall >= self.budget["wall_seconds"]:
            raise RunStopped("BUDGET", "wall-clock budget reached")

    def ensure_box_budget(self):
        self.check()
        if self.evaluated_boxes >= self.budget["max_evaluated_boxes"]:
            raise RunStopped("BUDGET", "evaluated-box budget reached")

    def admit_box(self):
        self.ensure_box_budget()
        self.evaluated_boxes += 1


class LedgerWriter:
    """Append in preorder DFS; retain only exact aggregate counters in memory."""

    def __init__(self, path):
        self.stream = Path(path).open("x", encoding="utf-8")
        self.counts = dict(visited=0, total_rows=0, split=0, decided_positive=0,
                           root_leaves=0, unresolved=0, unprocessed=0, max_depth=0)
        self.volumes = {kind: Fraction(0) for kind in sorted(TERMINAL_KINDS)}

    def emit(self, slab, path, box, kind, evidence, cpu_seconds=0.0, wall_seconds=0.0):
        if kind not in TERMINAL_KINDS and kind != "SPLIT":
            raise ValueError(f"unrecognized ledger kind {kind}")
        row = dict(id=node_id(slab, path), slab=slab, path=path, depth=len(path),
                   box=box_json(box), kind=kind, evidence=evidence,
                   cpu_seconds=cpu_seconds, wall_seconds=wall_seconds)
        if kind == "SPLIT":
            row.update(axis=len(path) % 3,
                       children=[node_id(slab, path + bit) for bit in "01"])
        self.stream.write(json_line(row))
        self.stream.flush()
        self.counts["total_rows"] += 1
        self.counts["visited"] += kind != "UNPROCESSED"
        self.counts["split"] += kind == "SPLIT"
        self.counts["decided_positive"] += kind in POSITIVE_KINDS
        self.counts["root_leaves"] += kind == "ROOT_TUBE"
        self.counts["unresolved"] += kind == "UNRESOLVED"
        self.counts["unprocessed"] += kind == "UNPROCESSED"
        self.counts["max_depth"] = max(self.counts["max_depth"], len(path))
        if kind != "SPLIT":
            self.volumes[kind] += volume(box)
        return row

    def close(self):
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.stream.close()
