"""Frozen inputs for experiment 4-2. Building headers never classifies a box."""

import argparse
import csv
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from geoenclosure import __version__, box, ledger

HERE = Path(__file__).resolve().parent
MODELS = {"plus0": "|+0>", "zero1": "|01>"}
BACKENDS = ("stdlib", "arb")
GRID = 64
BITS = 128
MAX_DEPTH = 14
MAX_TESTS = 511
PROBES = ("det_PT", "W_x", "W_y", "W_z", "W_xy", "W_xz", "W_yz", "W_xyz")


def pilot_cells():
    with (HERE / "pilot_cells.csv").open(encoding="ascii", newline="") as f:
        rows = csv.reader(f)
        if next(rows) != ["i", "j"]:
            raise ValueError("wrong pilot columns")
        cells = tuple((int(i), int(j)) for i, j in rows)
    if (len(cells) != 24 or len(set(cells)) != 24
            or any(not (0 <= v < GRID) for pair in cells for v in pair)):
        raise ValueError("expected 24 distinct grid cells")
    return cells


def probes(model):
    """Exact polynomial identities in the public ledger expression grammar."""
    def const(value):
        return ("q", str(value))

    def add(a, b):
        return ("add", a, b)

    def sub(a, b):
        return ("sub", a, b)

    def mul(a, b):
        return ("mul", a, b)

    def sq(a):
        return ("sq", a)

    p, q = ("axis", 0), ("axis", 1)
    one, two, three, four = map(const, (1, 2, 3, 4))
    r, h = sub(one, p), sub(one, q)
    d, t = mul(r, h), mul(r, q)
    g = mul(mul(sq(r), h), add(one, mul(three, q)))
    w = sub(one, mul(two, sq(p)))
    if model == "plus0":
        loss = mul(mul(four, p), sub(one, d))
        u = sub(w, sq(t))
        xz = sub(mul(u, w), sq(mul(p, t)))
    elif model == "zero1":
        loss = mul(four, sq(p))
        u = sub(sub(one, sq(p)), sq(sub(p, t)))
        xz = mul(u, w)
    else:
        raise ValueError("unknown noise model")
    det = mul(const("1/256"), mul(sq(add(d, mul(two, p))), sub(g, loss)))
    return det, u, u, w, sq(u), xz, mul(u, w), mul(u, xz)


def cell_bounds(cell):
    return tuple((str(Fraction(k, GRID)), str(Fraction(k + 1, GRID))) for k in cell)


def make_header(model, backend, cell=None):
    if __version__ != "0.3.2" or backend not in BACKENDS:
        raise ValueError("expected GeoEnclosure 0.3.2 and an explicit backend")
    full = cell is None
    bounds = ((0, 1), (0, 1)) if full else cell_bounds(cell)
    tag = "full 64x64" if full else f"pilot ({cell[0]},{cell[1]})"
    ket = MODELS[model]
    return ledger.Header(
        problem=ledger.Problem(
            f"4-2 {model} {tag}", ("p", "q"),
            f"rho=p*Phi+ + (1-p)*(q*{ket}{ket}^dagger + (1-q)*I/4), "
            "Phi+ denotes the Bell projector. T is the Pauli correlation matrix. "
            "U=T^T*T, W=U-(tr(U)-1)*I. Probes in order are det(rho^TB) "
            "and principal minors W[x,y,z,xy,xz,yz,xyz].",
            probes(model)),
        domain=box.Box(bounds, backend=backend),
        claim="Classify each complete closed 1/64 by 1/64 cell as SEP, ENT or BELL "
              "only with one uniform strict certificate across its entire cover.",
        excluded="なし",
        conventions=ledger.Conventions(
            "Both cells include their common edge. Equality at a classification "
            "boundary prevents counting. No point counts are added.",
            "なし"),
        budget=2 * GRID**2 - 1 if full else 1,
        limits=f"Per cell, at most {MAX_TESTS} inner box sign tests including the "
               f"root at depth 0, maximum depth {MAX_DEPTH}. Bisect the longer "
               "side, p on ties, lower first. Stop on a missing or mixed certificate.",
        precision_bits=BITS)


def header_files():
    """One full line and 24 single-cell pilot lines for each combination."""
    cells = pilot_cells()
    for model in MODELS:
        for backend in BACKENDS:
            name = f"{model}-{backend}.jsonl"
            yield "full-" + name, ledger.header_bytes(make_header(model, backend))
            yield "pilot-" + name, b"".join(
                ledger.header_bytes(make_header(model, backend, cell)) for cell in cells)


def registration_files():
    files = dict(header_files())
    lines = ["file,line,sha256\n"]
    for name, data in files.items():
        for number, raw in enumerate(data.splitlines(keepends=True), 1):
            lines.append(f"{name},{number},{sha256(raw).hexdigest()}\n")
    files["lines.csv"] = "".join(lines).encode("ascii")
    files["SHA256SUMS"] = "".join(
        f"{sha256(data).hexdigest()}  {name}\n" for name, data in files.items()
    ).encode("ascii")
    return files


def check_registration():
    for name, data in registration_files().items():
        if (HERE / "headers" / name).read_bytes() != data:
            raise ValueError(f"registration mismatch in {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", type=Path, help="write headers to a NEW directory")
    args = parser.parse_args()
    if args.emit is None:
        check_registration()
        print("All four full and 96 pilot headers match.")
    else:
        files = registration_files()
        args.emit.mkdir(exist_ok=False)
        for name, data in files.items():
            (args.emit / name).write_bytes(data)
