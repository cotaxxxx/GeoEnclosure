"""Experiment 4-3 inputs and frozen observation trees. No counting here."""

import argparse
import csv
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from geoenclosure import __version__, box, ledger

HERE = Path(__file__).resolve().parent
MODELS = {"step": "1/4", "flat": "0"}
BACKENDS = ("stdlib", "arb")
PRODUCTION = "arb"
GRID = 64
BITS = 128
FIELDS = ("R", "w", "d", "u", "z", "A", "Xplus", "Fplus",
          "Xminus", "Fminus", "Xzero", "Fzero")
N_PROBES = 1 + 2 * len(FIELDS)


def pilot_cells():
    with (HERE / "pilot_cells.csv").open(encoding="ascii", newline="") as stream:
        rows = csv.reader(stream)
        if next(rows) != ["i", "j"]:
            raise ValueError("pilot columns")
        cells = tuple((int(i), int(j)) for i, j in rows)
    if (len(cells) != 24 or len(set(cells)) != 24
            or any(not 0 <= x < GRID for key in cells for x in key)):
        raise ValueError("need 24 distinct grid cells")
    return cells


def cell_bounds(key):
    return tuple((str(Fraction(k, denom)), str(Fraction(k + 1, denom)))
                 for k, denom in zip(key, (4, 64), strict=True))


def q(value):
    return ("q", str(value))


def add(a, b):
    return ("add", a, b)


def sub(a, b):
    return ("sub", a, b)


def mul(a, b):
    return ("mul", a, b)


def half(x):
    return mul(q("1/2"), x)


def corner(axis, width, upper):
    # A closed interval of width h meets its translate by +/-h at one endpoint.
    x = ("axis", axis)
    return ("clip", x, (add if upper else sub)(x, q(width)))


def endpoint_probes(model, upper):
    R, w = corner(0, "1/4", upper), corner(1, "1/64", upper)
    length = half(R)
    beta = ("sqrtp", sub(q(1), ("sq", w)))
    d = sub(("sq", w), q(MODELS[model]))
    g = ("sqrtp", ("abs", d))
    u, z = mul(length, w), mul(length, g)
    A, B = ("cos", u), ("neg", mul(w, ("sin", u)))

    def matching(X, Y):
        return X, add(mul(B, X), mul(A, Y))

    def scaled(C, K):
        # X and Y are both multiplied by the same g > 0 in the active branch.
        X = add(mul(g, C), mul(beta, K))
        Y = sub(mul(mul(g, beta), C), mul(d, K))
        return matching(X, Y)

    positive = scaled(("cos", z), ("sin", z))
    ep, em = ("exp", z), ("exp", ("neg", z))
    negative = scaled(half(add(ep, em)), half(sub(ep, em)))
    at_zero = matching(add(q(1), mul(beta, length)), beta)
    return (R, w, d, u, z, A, *positive, *negative, *at_zero)


def probes(model):
    pi = mul(q(4), ("atan", q(1)))
    return (pi, *endpoint_probes(model, False), *endpoint_probes(model, True))


def make_header(model, backend, cell=None):
    full = cell is None
    if __version__ != "0.3.2" or backend not in BACKENDS or (full and backend != PRODUCTION):
        raise ValueError("unregistered version or backend")
    tag = "full 64x64" if full else f"pilot ({cell[0]},{cell[1]})"
    domain = ((0, 16), (0, 1)) if full else cell_bounds(cell)
    return ledger.Header(
        problem=ledger.Problem(
            f"4-3 {model} {tag}", ("R", "w"),
            f"Bound states in a unit well, sigma={MODELS[model]}. Match the two "
            "inward solutions at the midpoint. At epsilon=w^2, d=w^2-sigma, "
            "u=Rw/2, z=R*sqrt(abs(d))/2, A=cos(u). X is the right solution, "
            "F the matching determinant. Use only the pair for sign(d), scaled "
            "by sqrt(abs(d)) for nonzero d and unscaled at zero. Probes are pi "
            "then lower-left and upper-right " + ",".join(FIELDS) + ".",
            probes(model)),
        domain=box.Box(domain, backend=backend),
        claim="A single number of bound states for every point of each closed "
              "1/4 by 1/64 cell, by monotonicity and two threshold phase counts.",
        excluded="なし",
        conventions=ledger.Conventions(
            "Shared edges included on both sides. Only 0 < epsilon < w^2 counts. "
            "R=0 or w=0 has zero states. Do not add counts across cells.",
            "Use the linear propagator at epsilon=sigma. Unresolved signs remain open."),
        budget=2 * GRID**2 - 1 if full else 1,
        limits="Per cell two opposite-corner threshold evaluations, inner depth "
               "0, no parameter or energy bisection. At most 3 period comparisons "
               "per oscillatory half per corner. The outer grid has depth 12 in full.",
        precision_bits=BITS)


def registration_files():
    cells = pilot_cells()
    files = {}
    for model in MODELS:
        name = f"full-{model}-{PRODUCTION}.jsonl"
        files[name] = ledger.header_bytes(make_header(model, PRODUCTION))
        for backend in BACKENDS:
            files[f"pilot-{model}-{backend}.jsonl"] = b"".join(
                ledger.header_bytes(make_header(model, backend, cell)) for cell in cells)
    lines = ["file,line,sha256\n"]
    for name, data in files.items():
        for number, line in enumerate(data.splitlines(keepends=True), 1):
            lines.append(f"{name},{number},{sha256(line).hexdigest()}\n")
    files["lines.csv"] = "".join(lines).encode("ascii")
    files["SHA256SUMS"] = "".join(
        f"{sha256(data).hexdigest()}  {name}\n" for name, data in files.items()
    ).encode("ascii")
    return files


def check_registration():
    for name, data in registration_files().items():
        if (HERE / "headers" / name).read_bytes() != data:
            raise ValueError(f"registration mismatch: {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", type=Path, help="new directory for registration")
    args = parser.parse_args()
    if args.emit is None:
        check_registration()
        print("Two full and 96 pilot headers match.")
    else:
        files = registration_files()
        args.emit.mkdir(exist_ok=False)
        for name, data in files.items():
            (args.emit / name).write_bytes(data)
