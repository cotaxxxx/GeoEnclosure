"""Bounded depth-first search with explicit accounting for every unvisited subtree."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import warnings

from . import _probes, check, ledger
from ._core import integer, require, sentence, typed, work
from .enclose import precision


class LedgerWarning(UserWarning):
    """A ledger that is valid but cannot confirm its decisions by itself (0.5.0)."""


@dataclass(frozen=True)
class Decision:
    kind: str
    value: str | int | None = None
    witness: tuple | None = None
    note: str | None = None


def _extras(witness, note):
    if note is not None:
        sentence(note, "note")
    if witness is not None:
        witness = tuple(witness)
    return witness, note


def DECIDED(label, *, witness=None, note=None):
    return Decision("DECIDED", sentence(label, "label"), *_extras(witness, note))


def EXCLUDED(reason):
    return Decision("EXCLUDED", ledger._code(reason))


def SPLIT(axis):
    return Decision("SPLIT", integer(axis, "axis"))


def UNDECIDED(reason_code, *, witness=None, note=None):
    require(typed(reason_code, str, "reason") in ledger.REASONS, "unknown or reserved reason")
    return Decision("UNDECIDED", reason_code, *_extras(witness, note))


NO_SOLUTION = Decision("NO_SOLUTION")


def no_solution(*, witness=None, note=None):
    """NO_SOLUTION with witnesses or a note (format 0.4)."""
    return Decision("NO_SOLUTION", None, *_extras(witness, note))


def _terminal(decision, codes):
    kind, value = decision.kind, decision.value
    if kind == "DECIDED":
        label, reason = value, "ANSWER"
    elif kind == "NO_SOLUTION":
        require(value is None, "NO_SOLUTION takes no argument")
        label, reason = None, kind
    else:
        label, reason = None, value
    ledger._check_decision(kind, label, reason, 1, codes)
    return kind, label, reason


def _search(h, classify, stream, digest):
    tally = ledger._Tally(h)
    codes = ledger._codes(h)
    v4 = h.format == ledger.FORMAT4
    count = h.problem.witness_count
    pending = [((), h.domain)]
    calls = 0
    while pending:
        path, box = pending.pop()
        if calls == h.budget:
            leaf = ledger.Leaf(path, box, "UNDECIDED", None, "BUDGET", 0, None)
        else:
            calls += 1
            decision = typed(classify(box), Decision, "classify result")
            with work(h.backend):
                if decision.kind == "SPLIT":
                    axis = decision.value
                    low, high = box.split(axis)
                    pending.append((path + ((axis, 1),), high))
                    pending.append((path + ((axis, 0),), low))
                    continue
                kind, label, reason = _terminal(decision, codes)
                if not v4:
                    require(decision.witness is None and decision.note is None,
                            f"witness and note need format {ledger.FORMAT4!r}")
                witness = ledger.witness_values(decision.witness, count, h.backend)
                observed = _probes.observe(h.problem.probes, box, witness)
                leaf = ledger.Leaf(path, box, kind, label, reason, 1, observed,
                                   witness if v4 else None, decision.note)
                ledger.check_rules(h, leaf)
        raw = ledger._leaf_bytes(leaf, h.format)
        stream.write(raw)
        digest.update(raw)
        tally.add(leaf)
    return tally.finish(calls, digest.hexdigest())


def run(header, classify, *, out):
    first = ledger.header_bytes(header)
    if not callable(classify):
        raise TypeError("classify must be callable")
    if header.problem.rules == "なし":
        # Fix log 2: the ledger stays valid, but nothing in it confirms a decision.
        warnings.warn("no rules: check.verify can replay the observations but cannot confirm "
                      "any decision from the ledger (LEDGER_FORMAT.md §7, format 0.4)",
                      LedgerWarning, stacklevel=2)
    # The classifier can change the process working directory between writes.
    directory = Path(out).absolute()
    directory.mkdir(parents=True, exist_ok=False)
    data = directory / "ledger.jsonl.partial"
    claims = directory / "CLAIMS.md.partial"
    with data.open("xb") as stream:
        stream.write(first)
        stream.flush()
        with precision(header.precision_bits, backend=header.backend):
            summary = _search(header, classify, stream, sha256(first))
    with claims.open("xb") as stream:
        stream.write(ledger.render_claims(header, summary).encode("utf-8"))
    # Check the stored bytes, including the DFS order, before publishing the pair.
    check._verify(data, claims, set(), header.backend)
    data.rename(directory / "ledger.jsonl")
    claims.rename(directory / "CLAIMS.md")
    return summary
