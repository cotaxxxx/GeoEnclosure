"""Bounded depth-first search with explicit accounting for every unvisited subtree."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from . import _probes, check, ledger
from ._core import integer, require, sentence, typed, work
from .enclose import precision


@dataclass(frozen=True)
class Decision:
    kind: str
    value: str | int | None = None


def DECIDED(label):
    return Decision("DECIDED", sentence(label, "label"))


def EXCLUDED(reason):
    return Decision("EXCLUDED", ledger._code(reason))


def SPLIT(axis):
    return Decision("SPLIT", integer(axis, "axis"))


def UNDECIDED(reason_code):
    require(typed(reason_code, str, "reason") in ledger.REASONS, "unknown or reserved reason")
    return Decision("UNDECIDED", reason_code)


NO_SOLUTION = Decision("NO_SOLUTION")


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
                observed = _probes.observe(h.problem.probes, box)
                leaf = ledger.Leaf(path, box, kind, label, reason, 1, observed)
        raw = ledger._leaf_bytes(leaf)
        stream.write(raw)
        digest.update(raw)
        tally.add(leaf)
    return tally.finish(calls, digest.hexdigest())


def run(header, classify, *, out):
    first = ledger.header_bytes(header)
    if not callable(classify):
        raise TypeError("classify must be callable")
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
