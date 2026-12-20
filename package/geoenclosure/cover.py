"""Bounded depth-first search with explicit accounting for every unvisited subtree."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re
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
    cover: object = None


def _extras(witness, note):
    if note is not None:
        sentence(note, "note")
    if witness is not None:
        witness = tuple(witness)
    return witness, note


def DECIDED(label, *, witness=None, note=None, cover=None):
    """A claimed answer. `cover` (format 0.5) maps scan names to pieces; see
    ledger.cover_values."""
    return Decision("DECIDED", sentence(label, "label"), *_extras(witness, note), cover)


def EXCLUDED(reason):
    return Decision("EXCLUDED", ledger._code(reason))


def SPLIT(axis):
    return Decision("SPLIT", integer(axis, "axis"))


def UNDECIDED(reason_code, *, witness=None, note=None):
    """An undecided leaf: one of ledger.REASONS, or a code U_* declared in the header's
    undecided_codes (format 0.5, fix log 23)."""
    code = typed(reason_code, str, "reason")
    require(code in ledger.REASONS or re.fullmatch(r"U_[A-Z][A-Z0-9_]*", code),
            "unknown or reserved reason")
    return Decision("UNDECIDED", reason_code, *_extras(witness, note))


NO_SOLUTION = Decision("NO_SOLUTION")


def no_solution(*, witness=None, note=None, cover=None):
    """NO_SOLUTION with witnesses, a note (format 0.4) or a cover (format 0.5)."""
    return Decision("NO_SOLUTION", None, *_extras(witness, note), cover)


def _terminal(decision, codes, ucodes=()):
    kind, value = decision.kind, decision.value
    if kind == "DECIDED":
        label, reason = value, "ANSWER"
    elif kind == "NO_SOLUTION":
        require(value is None, "NO_SOLUTION takes no argument")
        label, reason = None, kind
    else:
        label, reason = None, value
    ledger._check_decision(kind, label, reason, 1, codes, ucodes)
    return kind, label, reason


def _search(h, classify, stream, digest):
    tally = ledger._Tally(h)
    codes, ucodes = ledger._codes(h), ledger._ucodes(h)
    v4 = h.format in ledger.RICH
    v5 = h.format == ledger.FORMAT5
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
                kind, label, reason = _terminal(decision, codes, ucodes)
                if not v4:
                    require(decision.witness is None and decision.note is None,
                            f"witness and note need format {ledger.FORMAT4!r}")
                if not v5:
                    require(decision.cover is None, f"cover needs format {ledger.FORMAT5!r}")
                witness = ledger.witness_values(decision.witness, count, h.backend)
                observed = _probes.observe(h.problem.probes, box, witness)
                cover_ = ledger.cover_values(decision.cover, h)
                leaf = ledger.Leaf(path, box, kind, label, reason, 1, observed,
                                   witness if v4 else None, decision.note, cover_)
                ledger.check_rules(h, leaf)
                # A cover is recomputed before it is written (fix log 20).
                ledger.check_cover(h, leaf)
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
    else:
        # Fix log 21: a DECIDED rule that refers to no witness and no cover checks nothing
        # found for the leaf's answer, such as w + 1 > 0. NO_SOLUTION rules often need none.
        plain = [f"{r.decision} {r.label}" for r in header.problem.rules
                 if r.decision == "DECIDED" and not ledger.rule_uses_witness(header, r)]
        if plain:
            warnings.warn("rules that refer to no witness and no cover: " + "; ".join(plain)
                          + " (check.verify reports their leaves as ruled_without_witness)",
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
