"""Read a finished ledger without access to its classifier or any user code.

From the command line (1.1.0), replay every leaf of the ledger in the directory OUT:

    python -m geoenclosure.check OUT [--leaves all|none] [--backend arb|stdlib]

Exit code 0 when the check passes, 1 when it fails or a file cannot be read, 2 for a
usage error.
"""

import argparse
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import sys
from types import MappingProxyType

from . import __version__, _probes, _wire, ledger
from ._core import decimal, PIN, integer, rational, require, sentence, sequence, typed, versions
from .box import Box, Tile, Tiling, _Partition
from .enclose import precision

_FORMATS = {
    "geoenclosure/0.1": (("0.1.0",), 1, _probes.V01_STATES),
    "geoenclosure/0.2": (("0.2.0",), 2, _probes.V02_STATES),
    ledger.FORMAT: (("0.3.0", "0.3.1", "0.3.2", "0.4.0", "0.5.0", "0.6.0",
                      __version__), 3,
                    _probes.STATES),
    ledger.FORMAT4: (("0.5.0", "0.6.0", __version__), 4, _probes.V04_STATES),
    ledger.FORMAT5: (("0.6.0", __version__), 5, _probes.V05_STATES),
}


class CheckError(ValueError):
    """A malformed or inconsistent record, or an unavailable replay environment."""


@dataclass(frozen=True)
class CheckReport:
    summary: ledger.Summary
    tiling: Tiling
    replay: object
    ruled: int = 0  # claimed leaves whose recorded signs satisfied a rule (format 0.4)
    unruled: int = 0  # visited claimed leaves that no rule covers (every format)
    # 0.6.0 (fix log 21): ruled = ruled_with_witness + ruled_without_witness.
    ruled_with_witness: int = 0  # the rule refers to a witness or has counts on a cover
    ruled_without_witness: int = 0  # the rule checks nothing found for the leaf
    # Replayed claimed leaves with at least one recomputed cover (format 0.5). A leaf whose
    # entries are all null has none to recompute (corrected in 1.1.0, fix log 45).
    covered: int = 0


def _box(data, backend):
    for pair in typed(data, list, "box"):
        for value in typed(pair, list, "endpoints"):
            typed(value, str, "Q")
    return Box(data, backend=backend)


def _scan(obj):
    d = dict(_wire.keys(obj, "name meaning function derivative start end tests roots admit ends"))
    if isinstance(d["tests"], list):
        d["tests"] = [ledger.ScanTest(**_wire.keys(t, "expression meaning excludes")) for t in d["tests"]]
    if isinstance(d["ends"], dict):
        d["ends"] = ledger.ScanEnds(**_wire.keys(d["ends"], "coefficients meaning"))
    return ledger.Scan(**d)


def _read_header(obj, requested, replay):
    fmt = typed(typed(obj, dict, "header").get("format"), str, "format")
    _wire.keys(obj, "type format problem domain claim excluded conventions evidence_grade "
                    "budget limits package_version backend python_flint_version "
                    "flint_version precision_bits" +
                    (" undecided_codes" if fmt == ledger.FORMAT5 else ""))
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
    if version < 4:
        p = _wire.keys(obj["problem"], "name axes formula probes")
    else:
        p = dict(_wire.keys(obj["problem"], "name axes formula probes witnesses rules" +
                            (" scans" if version == 5 else "")))
        if isinstance(p["witnesses"], list):
            p["witnesses"] = [ledger.Witness(**_wire.keys(w, "name meaning"))
                              for w in p["witnesses"]]
        if isinstance(p["rules"], list):
            names = "decision label require" + (" counts" if version == 5 else "")
            p["rules"] = [ledger.Rule(**_wire.keys(r, names)) for r in p["rules"]]
        if version == 5 and isinstance(p["scans"], list):
            p["scans"] = [_scan(sc) for sc in p["scans"]]
    if version < 4:
        _probes.freeze(p["probes"], domain.dim, version=min(version, 3))
    c = _wire.keys(obj["conventions"], "boundaries singularities")
    excluded = obj["excluded"]
    if isinstance(excluded, list):
        excluded = [ledger.Exclusion(**_wire.keys(e, "code where reason")) for e in excluded]
    undecided = obj.get("undecided_codes", "なし")
    if isinstance(undecided, list):
        undecided = [ledger.UndecidedCode(**_wire.keys(u, "code meaning")) for u in undecided]
    fmt_id = {4: ledger.FORMAT4, 5: ledger.FORMAT5}.get(version, ledger.FORMAT)
    h = ledger.Header(problem=ledger.Problem(**p), domain=domain, claim=obj["claim"],
                      excluded=excluded, conventions=ledger.Conventions(**c),
                      budget=obj["budget"], limits=obj["limits"],
                      evidence_grade=obj["evidence_grade"], precision_bits=obj["precision_bits"],
                      undecided_codes=undecided, format=fmt_id)
    return h, states, version


def _read_leaf(obj, header, codes, states, version=3):
    if version < 4:
        _wire.keys(obj, "type path box decision label reason_code calls observed")
    elif version == 4:
        _wire.keys(obj, "type path box decision label reason_code calls observed witness note")
    else:
        _wire.keys(obj, "type path box decision label reason_code calls observed witness note "
                        "cover")
    require(obj["type"] == "leaf", "expected leaf")
    tile = Tile(obj["path"], _box(obj["box"], header.domain.backend))
    decision, label, reason = obj["decision"], obj["label"], obj["reason_code"]
    calls, observed = obj["calls"], obj["observed"]
    ledger._check_decision(decision, label, reason, calls, codes, ledger._ucodes(header))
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
    witness = note = cover = None
    if version >= 4:
        witness, note = obj["witness"], obj["note"]
        cover = obj["cover"] if version == 5 else None
        if not calls:
            require(witness is None and note is None and cover is None,
                    "unvisited leaf must have null witness and note")
        else:
            if note is not None:
                sentence(note, "note")
            count = header.problem.witness_count
            for item in sequence(witness, "witness", count):
                if item is not None:
                    a, b = sequence(item, "witness endpoints", 2)
                    lo = rational(typed(a, str, "witness Q"), "stdlib")
                    hi = rational(typed(b, str, "witness Q"), "stdlib")
                    require(lo <= hi, "reversed witness interval")
    leaf = ledger.Leaf(tile.path, tile.box, decision, label, reason, calls, observed,
                       witness, note, cover)
    ledger.cover_structure(header, leaf)
    return tile, leaf


def _replay(leaf, h):
    if not leaf.calls:
        return "NOT_EVALUATED"
    witness = leaf.witness if leaf.witness is not None else ()
    with precision(h.precision_bits, backend=h.backend):
        values = _probes.observe(h.problem.probes, leaf.box, witness)
    results = []
    for index, (actual, saved) in enumerate(zip(values, leaf.observed)):
        require(actual == saved, f"probe {index} observed mismatch")
        results.append("STATE_MATCH" if isinstance(actual, str) else "INTERVAL_MATCH")
    if leaf.cover is not None:
        # Format 0.5: recompute every piece of the cover on the leaf's box.
        with precision(h.precision_bits, backend=h.backend):
            ledger.check_cover(h, leaf)
    return tuple(results)


def _verify(data_path, claims_path, selected, backend):
    """The report and the checked header record, both from one reading of the ledger."""
    every = selected is None  # leaves="all" (1.1.0): the leaves are not counted beforehand
    digest = sha256()
    replay = {}
    location = "ledger.jsonl line 1"
    try:
        with data_path.open("rb") as stream:
            first = stream.readline()
            digest.update(first)
            record = _wire.load_line(first)
            h, states, version = _read_header(record, backend, every or bool(selected))
            codes = ledger._codes(h)
            partition = _Partition(h.domain)
            tally = ledger._Tally(h)
            calls = ruled = unruled = with_witness = covered = 0
            for index, raw in enumerate(stream):
                location = f"ledger.jsonl line {index + 2} (leaf {index})"
                digest.update(raw)
                tile, leaf = _read_leaf(_wire.load_line(raw), h, codes, states, version)
                # Newly entered ancestors are internal calls before this leaf.
                calls += partition.add(tile)
                require(calls <= h.budget, "split after budget exhaustion")
                require(leaf.calls == int(calls < h.budget), "budget and calls disagree")
                calls += leaf.calls
                tally.add(leaf)
                hit = ledger.check_rules(h, leaf)
                ruled += hit
                if hit and ledger.rule_uses_witness(h, ledger.rule_for(h, leaf)):
                    with_witness += 1
                if leaf.calls and leaf.decision in ("DECIDED", "NO_SOLUTION") and not hit:
                    unruled += 1
                if every or index in selected:
                    replay[index] = _replay(leaf, h)
                    covered += int(leaf.cover is not None
                                   and any(entry is not None for entry in leaf.cover))
        location = "ledger.jsonl end"
        tiling = partition.finish()
        require(every or selected == replay.keys(), "requested leaf index out of range")
        summary = tally.finish(calls, digest.hexdigest())
        location = "CLAIMS.md"
        rendered = ledger._render_claims(h, summary, record["backend"], record["format"])
        expected = rendered.encode("utf-8")
        require(expected == claims_path.read_bytes(), "summary or ledger SHA-256 mismatch")
    except (ValueError, TypeError, ArithmeticError, RecursionError, ImportError) as exc:
        raise CheckError(f"{location}: {exc}") from exc
    return CheckReport(summary, tiling, MappingProxyType(replay), ruled, unruled,
                       with_witness, ruled - with_witness, covered), record


def _check(out, leaves, backend):
    if isinstance(leaves, str) and leaves == "all":
        selected = None
    else:
        indices = sequence(leaves, "leaves")
        selected = {integer(i, "leaf index") for i in indices}
        require(len(selected) == len(indices), "duplicate leaf index")
    if backend is not None:
        typed(backend, str, "backend")
        require(backend in ("arb", "stdlib"), "invalid replay backend")
    directory = Path(out)
    return _verify(directory / "ledger.jsonl", directory / "CLAIMS.md", selected, backend)


def verify(out, *, leaves=(), backend=None):
    return _check(out, leaves, backend)[0]


def _lines(r, head, every):
    """The text of the command. The header is the one that was checked and hashed."""
    s = r.summary
    evaluated = sum(v != "NOT_EVALUATED" for v in r.replay.values())
    yield f"geoenclosure.check {__version__}"
    yield (f"ledger: {head['format']}, written by package {head['package_version']}, "
           f"backend {head['backend']}, {decimal(head['precision_bits'])} bits")
    yield f"ledger_sha256: {s.ledger_sha256}"
    yield (f"leaves: {s.total.leaves} = claimed {s.claimed.leaves} + excluded "
           f"{s.excluded.leaves} + undecided {s.undecided.leaves}")
    if every:
        yield (f"replayed: {evaluated} leaves; {len(r.replay) - evaluated} were never evaluated "
               "in the run")
    else:
        yield "replayed: none (structure and accounting only; use --leaves all to replay)"
    yield (f"claimed leaves with a rule: {r.ruled_with_witness} referring to a witness or a "
           f"count, {r.ruled_without_witness} not; without a rule: {r.unruled}")
    yield f"claimed leaves with a recomputed cover: {r.covered}"
    yield "PASS" if every else "PASS (nothing was replayed)"
    yield ("DIAGNOSTIC_ONLY: the ledger agrees with its own records. This is not a "
           "mathematical proof.")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m geoenclosure.check",
        description="Check a GeoEnclosure ledger and replay its leaves. No code from the "
                    "ledger or its author is run.")
    parser.add_argument("out", metavar="OUT", help="directory with ledger.jsonl and CLAIMS.md")
    parser.add_argument("--leaves", choices=("all", "none"), default="all",
                        help="replay every leaf (default) or check structure and accounting only")
    parser.add_argument("--backend", choices=("arb", "stdlib"),
                        help="require this recorded backend")
    args = parser.parse_args(argv)
    every = args.leaves == "all"
    try:
        report, head = _check(args.out, "all" if every else (), args.backend)
        text = "\n".join(_lines(report, head, every))
    except (ValueError, OSError) as exc:
        print(f"FAIL {' '.join(str(exc).split())}", file=sys.stderr)
        return 1
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
