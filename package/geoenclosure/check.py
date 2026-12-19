"""Read a finished ledger without access to its classifier or any user code."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType

from . import __version__, _probes, _wire, ledger
from ._core import PIN, integer, rational, require, sequence, typed, versions
from .box import Box, Tile, Tiling, _Partition
from .enclose import precision

_FORMATS = {
    "geoenclosure/0.1": (("0.1.0",), 1, _probes.V01_STATES),
    "geoenclosure/0.2": (("0.2.0",), 2, _probes.V02_STATES),
    ledger.FORMAT: (("0.3.0", "0.3.1", "0.3.2", __version__), 3, _probes.STATES),
}


class CheckError(ValueError):
    """A malformed or inconsistent record, or an unavailable replay environment."""


@dataclass(frozen=True)
class CheckReport:
    summary: ledger.Summary
    tiling: Tiling
    replay: object


def _box(data, backend):
    for pair in typed(data, list, "box"):
        for value in typed(pair, list, "endpoints"):
            typed(value, str, "Q")
    return Box(data, backend=backend)


def _read_header(obj, requested, replay):
    _wire.keys(obj, "type format problem domain claim excluded conventions evidence_grade "
                    "budget limits package_version backend python_flint_version "
                    "flint_version precision_bits")
    fmt = typed(obj["format"], str, "format")
    require(obj["type"] == "header" and fmt in _FORMATS, "wrong header format")
    packages, version, states = _FORMATS[fmt]
    require(obj["package_version"] in packages, "wrong package_version")
    backend = obj["backend"]
    require(backend in ("arb", "stdlib"), "unknown recorded backend")
    require(requested is None or requested == backend, "requested backend differs from ledger")
    binding, core = obj["python_flint_version"], obj["flint_version"]
    if backend == "stdlib":
        require(binding is None and core is None, "stdlib requires null FLINT versions")
    else:
        require(binding == PIN and isinstance(core, str) and core, "invalid FLINT versions")
    if replay:
        require(versions(backend) == (binding, core), "FLINT version mismatch for replay")

    # Structural verification must work even on machines without FLINT.
    domain = _box(obj["domain"], backend if replay else "stdlib")
    p = _wire.keys(obj["problem"], "name axes formula probes")
    if version < 3:
        _probes.freeze(p["probes"], domain.dim, version=version)
    c = _wire.keys(obj["conventions"], "boundaries singularities")
    excluded = obj["excluded"]
    if isinstance(excluded, list):
        excluded = [ledger.Exclusion(**_wire.keys(e, "code where reason")) for e in excluded]
    h = ledger.Header(problem=ledger.Problem(**p), domain=domain, claim=obj["claim"],
                      excluded=excluded, conventions=ledger.Conventions(**c),
                      budget=obj["budget"], limits=obj["limits"],
                      evidence_grade=obj["evidence_grade"], precision_bits=obj["precision_bits"])
    return h, states


def _read_leaf(obj, header, codes, states):
    _wire.keys(obj, "type path box decision label reason_code calls observed")
    require(obj["type"] == "leaf", "expected leaf")
    tile = Tile(obj["path"], _box(obj["box"], header.domain.backend))
    decision, label, reason = obj["decision"], obj["label"], obj["reason_code"]
    calls, observed = obj["calls"], obj["observed"]
    ledger._check_decision(decision, label, reason, calls, codes)
    if not calls:
        require(observed is None, "unvisited leaf must have null observed")
    else:
        for result in sequence(observed, "observed", len(header.problem.probes)):
            if isinstance(result, str):
                require(result in states, "unknown observed state")
            else:
                a, b = sequence(result, "observed endpoints", 2)
                lo = rational(typed(a, str, "observed Q"), "stdlib")
                hi = rational(typed(b, str, "observed Q"), "stdlib")
                require(lo <= hi, "reversed observed interval")
    return tile, ledger.Leaf(tile.path, tile.box, decision, label, reason, calls, observed)


def _replay(leaf, h):
    if not leaf.calls:
        return "NOT_EVALUATED"
    with precision(h.precision_bits, backend=h.backend):
        values = _probes.observe(h.problem.probes, leaf.box)
    results = []
    for index, (actual, saved) in enumerate(zip(values, leaf.observed)):
        require(actual == saved, f"probe {index} observed mismatch")
        results.append("STATE_MATCH" if isinstance(actual, str) else "INTERVAL_MATCH")
    return tuple(results)


def _verify(data_path, claims_path, selected, backend):
    digest = sha256()
    replay = {}
    location = "ledger.jsonl line 1"
    try:
        with data_path.open("rb") as stream:
            first = stream.readline()
            digest.update(first)
            record = _wire.load_line(first)
            h, states = _read_header(record, backend, bool(selected))
            codes = ledger._codes(h)
            partition = _Partition(h.domain)
            tally = ledger._Tally(h)
            calls = 0
            for index, raw in enumerate(stream):
                location = f"ledger.jsonl line {index + 2} (leaf {index})"
                digest.update(raw)
                tile, leaf = _read_leaf(_wire.load_line(raw), h, codes, states)
                # Newly entered ancestors are internal calls before this leaf.
                calls += partition.add(tile)
                require(calls <= h.budget, "split after budget exhaustion")
                require(leaf.calls == int(calls < h.budget), "budget and calls disagree")
                calls += leaf.calls
                tally.add(leaf)
                if index in selected:
                    replay[index] = _replay(leaf, h)
        location = "ledger.jsonl end"
        tiling = partition.finish()
        require(selected == replay.keys(), "requested leaf index out of range")
        summary = tally.finish(calls, digest.hexdigest())
        location = "CLAIMS.md"
        rendered = ledger._render_claims(h, summary, record["backend"], record["format"])
        expected = rendered.encode("utf-8")
        require(expected == claims_path.read_bytes(), "summary or ledger SHA-256 mismatch")
    except (ValueError, TypeError, ArithmeticError, RecursionError, ImportError) as exc:
        raise CheckError(f"{location}: {exc}") from exc
    return CheckReport(summary, tiling, MappingProxyType(replay))


def verify(out, *, leaves=(), backend=None):
    indices = sequence(leaves, "leaves")
    selected = {integer(i, "leaf index") for i in indices}
    require(len(selected) == len(indices), "duplicate leaf index")
    if backend is not None:
        typed(backend, str, "backend")
        require(backend in ("arb", "stdlib"), "invalid replay backend")
    directory = Path(out)
    return _verify(directory / "ledger.jsonl", directory / "CLAIMS.md", selected, backend)
