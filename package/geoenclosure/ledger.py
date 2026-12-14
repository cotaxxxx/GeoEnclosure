"""Immutable problem declarations, exact three-way accounting and the §6 template."""

from dataclasses import dataclass, field
import re
from types import MappingProxyType

from . import __version__, _probes, _wire
from ._core import (decimal, integer, normalize_fraction_fields, qstr, qtype,
                    require, sentence, sequence, typed, versions)
from .box import Box

FORMAT = "geoenclosure/0.3"
GRADE = "DIAGNOSTIC_ONLY"
REASONS = ("BOUNDARY", "SINGULARITY", "SIGN", "KRAWCZYK", "OVERLAP",
           "DEPTH", "INNER_LIMIT", "INCOMPLETE")
_GROUP = {"DECIDED": 0, "NO_SOLUTION": 0, "EXCLUDED": 1, "UNDECIDED": 2}
_NAMES = ("主張 claimed", "除外 excluded", "未決 undecided", "全体 total")


@dataclass(frozen=True)
class Problem:
    name: str
    axes: tuple
    formula: str
    probes: tuple

    def __post_init__(self):
        sentence(self.name, "name")
        sentence(self.formula, "formula")
        axes = tuple(sentence(x, "axis name") for x in sequence(self.axes, "axes"))
        require(axes and len(set(axes)) == len(axes), "missing or duplicate axes")
        object.__setattr__(self, "axes", axes)
        object.__setattr__(self, "probes", _probes.freeze(self.probes, len(axes)))


def _code(value):
    require(re.fullmatch(r"X_[A-Z][A-Z0-9_]*", typed(value, str, "code")),
            "invalid exclusion code")
    return value


@dataclass(frozen=True)
class Exclusion:
    code: str
    where: str
    reason: str

    def __post_init__(self):
        _code(self.code)
        sentence(self.where, "where")
        sentence(self.reason, "reason")


@dataclass(frozen=True)
class Conventions:
    boundaries: str
    singularities: str

    def __post_init__(self):
        sentence(self.boundaries, "boundaries")
        sentence(self.singularities, "singularities")


@dataclass(frozen=True, kw_only=True)
class Header:
    problem: Problem
    domain: Box
    claim: str
    excluded: str | tuple
    conventions: Conventions
    budget: int
    limits: str
    evidence_grade: str = GRADE
    precision_bits: int = 128
    backend: str = field(init=False)
    python_flint_version: str | None = field(init=False)
    flint_version: str | None = field(init=False)
    package_version: str = field(init=False, default=__version__)
    format: str = field(init=False, default=FORMAT)

    def __post_init__(self):
        backend = typed(self.domain, Box, "domain").backend
        if not isinstance(self.excluded, str):
            object.__setattr__(self, "excluded", sequence(self.excluded, "excluded"))
        binding, core = versions(backend)
        object.__setattr__(self, "backend", backend)
        object.__setattr__(self, "python_flint_version", binding)
        object.__setattr__(self, "flint_version", core)
        validate(self)


def _codes(h):
    return () if h.excluded == "なし" else tuple(e.code for e in h.excluded)


def validate(header):
    h = typed(header, Header, "header")
    p = typed(h.problem, Problem, "problem")
    require(len(p.axes) == typed(h.domain, Box, "domain").dim, "axis count mismatch")
    Problem(p.name, p.axes, p.formula, p.probes)
    sentence(h.claim, "claim")
    sentence(h.limits, "limits")
    c = typed(h.conventions, Conventions, "conventions")
    Conventions(c.boundaries, c.singularities)
    if isinstance(h.excluded, str):
        require(h.excluded == "なし", "expected explicit なし or declared exclusions")
    else:
        require(sequence(h.excluded, "excluded"), "empty exclusions")
        for e in h.excluded:
            typed(e, Exclusion, "excluded entry")
            Exclusion(e.code, e.where, e.reason)
        require(len(set(_codes(h))) == len(h.excluded), "duplicate exclusion")
    integer(h.budget, "budget", 1)
    integer(h.precision_bits, "precision_bits", 2)
    require(typed(h.evidence_grade, str, "evidence_grade") == GRADE, "wrong evidence grade")
    require(h.format == FORMAT and h.package_version == __version__, "wrong package or format")
    require(h.backend == h.domain.backend, "header backend mismatch")
    require(versions(h.backend) == (h.python_flint_version, h.flint_version),
            "FLINT version mismatch")


def _coordinates(box):
    return [(qstr(a), qstr(b)) for a, b in box.bounds]


def header_bytes(header):
    """Canonical bytes to preregister in Git, including exactly one terminal LF."""
    validate(header)
    h, p, c = header, header.problem, header.conventions
    excluded = "なし" if h.excluded == "なし" else [
        dict(code=e.code, where=e.where, reason=e.reason) for e in h.excluded]
    return _wire.line(dict(
        type="header", format=h.format,
        problem=dict(name=p.name, axes=p.axes, formula=p.formula, probes=p.probes),
        domain=_coordinates(h.domain), claim=h.claim, excluded=excluded,
        conventions=dict(boundaries=c.boundaries, singularities=c.singularities),
        evidence_grade=h.evidence_grade, budget=h.budget, limits=h.limits,
        package_version=h.package_version, backend=h.backend,
        python_flint_version=h.python_flint_version, flint_version=h.flint_version,
        precision_bits=h.precision_bits))


@dataclass(frozen=True)
class Leaf:
    path: tuple
    box: Box
    decision: str
    label: str | None
    reason_code: str
    calls: int
    observed: tuple | None

    def __post_init__(self):
        object.__setattr__(self, "path", tuple(tuple(step) for step in self.path))
        if self.observed is not None:
            frozen = tuple(x if isinstance(x, str) else tuple(x) for x in self.observed)
            object.__setattr__(self, "observed", frozen)


def _leaf_bytes(leaf):
    return _wire.line(dict(type="leaf", path=leaf.path, box=_coordinates(leaf.box),
                           decision=leaf.decision, label=leaf.label, reason_code=leaf.reason_code,
                           calls=leaf.calls, observed=leaf.observed))


def _check_decision(decision, label, reason, calls, codes):
    typed(decision, str, "decision")
    typed(reason, str, "reason_code")
    integer(calls, "calls")
    require(decision in _GROUP, "unknown leaf decision")
    require(calls == (0 if reason == "BUDGET" else 1), "calls and reason disagree")
    if decision == "DECIDED":
        sentence(label, "label")
        require(reason == "ANSWER", "DECIDED requires ANSWER")
        return
    require(label is None, "unexpected label")
    if decision == "NO_SOLUTION":
        require(reason == "NO_SOLUTION", "wrong reason for NO_SOLUTION")
    elif decision == "EXCLUDED":
        require(reason in codes, f"undeclared exclusion {reason!r}")
    else:
        require(reason in REASONS + ("BUDGET",), "unknown undecided reason")


@dataclass(frozen=True)
class Totals:
    leaves: int
    leaf_fraction: object
    volume: object
    volume_fraction: object

    def __post_init__(self):
        normalize_fraction_fields(self, "leaf_fraction", "volume", "volume_fraction")

    def __setstate__(self, state):
        self.__init__(**state)


@dataclass(frozen=True)
class Summary:
    claimed: Totals
    excluded: Totals
    undecided: Totals
    total: Totals
    breakdown: object
    calls: int
    budget: int
    ledger_sha256: str

    def __post_init__(self):
        object.__setattr__(self, "breakdown", MappingProxyType(dict(self.breakdown)))


class _Tally:
    def __init__(self, header):
        self.header = header
        self.Q = qtype(header.domain.backend)
        self.groups = [[0, self.Q(0)] for _ in range(3)]
        self.details = {}
        self.leaves = self.calls = 0

    def add(self, leaf):
        key = leaf.decision, leaf.reason_code, leaf.label
        volume = leaf.box.volume()
        detail = self.details.setdefault(key, [0, self.Q(0)])
        for entry in (self.groups[_GROUP[leaf.decision]], detail):
            entry[0] += 1
            entry[1] += volume
        self.leaves += 1
        self.calls += leaf.calls

    def finish(self, calls, digest):
        volume, count = self.header.domain.volume(), self.leaves
        require(count > 0 and calls == count - 1 + self.calls <= self.header.budget,
                "wrong total calls")
        require(sum(n for n, _ in self.groups) == count, "wrong leaf count")
        require(sum(v for _, v in self.groups) == volume, "wrong volume")

        def totals(n, v):
            return Totals(n, self.Q(n) / count, v, v / volume)

        groups = [totals(*pair) for pair in self.groups]
        require(sum(t.leaf_fraction for t in groups) == 1, "wrong leaf fractions")
        require(sum(t.volume_fraction for t in groups) == 1, "wrong volume fractions")
        breakdown = {key: totals(*pair) for key, pair in self.details.items()}
        for i, group in enumerate(groups):
            entries = [v for k, v in breakdown.items() if _GROUP[k[0]] == i]
            require(sum(t.leaves for t in entries) == group.leaves and
                    sum((t.volume for t in entries), self.Q(0)) == group.volume,
                    "wrong breakdown")
        return Summary(*groups, totals(count, volume), breakdown, calls, self.header.budget, digest)


def render_claims(header, summary):
    return _render_claims(header, summary, header.backend)


def _render_claims(h, s, backend, format_id=FORMAT):
    p, c = h.problem, h.conventions
    intro = [f"problem = {p.name}", f"formula = {p.formula}"]
    for i, (name, (a, b)) in enumerate(zip(p.axes, h.domain.bounds)):
        intro.append(f"axis {i} = {name} [{qstr(a)},{qstr(b)}]")
    intro += [f"claim = {h.claim}", f"boundaries = {c.boundaries}",
              f"singularities = {c.singularities}"]
    if h.excluded == "なし":
        intro.append("excluded = なし")
    else:
        intro.extend(f"excluded {e.code} = {e.where} ・ {e.reason}" for e in h.excluded)
    intro += [f"evidence_grade = {h.evidence_grade}", f"calls = {s.calls} / {decimal(h.budget)}",
              f"limits = {h.limits}", f"backend = {backend}", f"ledger_sha256 = {s.ledger_sha256}"]
    title = "# GeoEnclosure " + format_id.split("/")[1]
    lines = [title, "", *("    " + item for item in intro), "",
             "| 区分 | 葉数 | 葉数比 | 体積 | 体積比 |", "|---|---:|---:|---:|---:|"]
    for name, t in zip(_NAMES, (s.claimed, s.excluded, s.undecided, s.total)):
        lines.append(f"| {name} | {t.leaves} | {qstr(t.leaf_fraction)} | "
                     f"{qstr(t.volume)} | {qstr(t.volume_fraction)} |")
    lines += ["", "## 内訳", ""]
    order = {code: i for i, code in enumerate(_codes(h))}

    def sort_key(key):
        decision, reason, label = key
        return (tuple(_GROUP).index(decision), order.get(reason, 0), reason, label or "")

    for key in sorted(s.breakdown, key=sort_key):
        decision, reason, label = key
        t = s.breakdown[key]
        lines.append(f"    {_NAMES[_GROUP[decision]]} {decision} {reason} {t.leaves} "
                     f"{qstr(t.volume)} {qstr(t.volume_fraction)} {label or '-'}")
    return "\n".join(lines) + "\n"
