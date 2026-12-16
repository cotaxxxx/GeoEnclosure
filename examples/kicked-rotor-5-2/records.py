"""Shared record formats for kicked rotor 5-2 (no experiment at import)."""
import hashlib
import json
from fractions import Fraction
from pathlib import Path

from declarations import BASE, HERE, PRECISION, PRODUCTION, smoke_cells
from rules import require

REGISTERED = "ba8194b5862772c61a3f2ca95af4e1b33c4669d5"
COLUMNS = ("i", "j", "status", "f_e", "f_h", "f_i", "n_e", "n_h", "n_i", "reason")
ARTIFACTS = ("ledger.jsonl", "CLAIMS.md", "cells.csv", "angles.jsonl",
             "timing.json", "verification.json")
SOURCES = ("declarations.py", "kernel.py", "rules.py", "records.py", "run.py",
           "verify.py", "METHOD.md", "PREREG_SHA256.txt")


def digest(path):
    with Path(path).open("rb") as f:
        result = hashlib.sha256()
        for block in iter(lambda: f.read(1 << 20), b""):
            result.update(block)
        return result.hexdigest()


def line(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False,
                       separators=(",", ":"), allow_nan=False)+"\n").encode()


def metadata(mode, model, backend, raw, approval):
    if mode == "full":
        require(backend == PRODUCTION and type(approval) is str and
                len(approval) == 40 and all(ch in "0123456789abcdef" for ch in approval),
                "full run needs Arb and the actual Judge approval commit")
    else:
        require(mode == "smoke" and approval is None, "invalid run mode")
    for item in (HERE / "PREREG_SHA256.txt").read_text(encoding="utf-8").splitlines():
        expected, name = item.split()
        require(digest(HERE / name) == expected, "registration changed: "+name)
    return dict(format="kicked-rotor-5-2/1", model=model, backend=backend,
                precision=PRECISION, mode=mode, approval=approval,
                evidence_grade="DIAGNOSTIC_ONLY", registration=REGISTERED, package=BASE,
                header_sha256=hashlib.sha256(raw).hexdigest(),
                source_sha256={f: digest(HERE/f) for f in SOURCES},
                selection="64x64" if mode == "full" else smoke_cells())


def bounds(domain):
    vals = [Fraction(int(v.numerator)*32, int(v.denominator))
            for pair in domain.bounds for v in pair]
    require(all(t.denominator == 1 and 0 <= t <= 64 for t in vals),
            "not a grid box")
    return tuple(map(int, vals))


def csv_row(i, j, record):
    values = record["counts"]
    return (i, j, "UNDECIDED" if values is None else "COUNTED",
            *(("",)*6 if values is None else values), record["reason"])
