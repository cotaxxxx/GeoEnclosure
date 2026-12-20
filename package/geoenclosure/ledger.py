"""Immutable problem declarations, exact three-way accounting and the §6 template."""

from dataclasses import dataclass, field
import re
from types import MappingProxyType

from . import __version__, _probes, _wire
from ._core import (decimal, integer, normalize_fraction_fields, precision, qstr, qtype,
                    rational, require, sentence, sequence, typed, versions)
from .box import Box
from .enclose import Interval

FORMAT = "geoenclosure/0.3"
# Format 0.4 (package 0.5.0) adds witnesses, rules and leaf notes. Opt in with
# Header(format=FORMAT4); without witnesses or rules, format 0.3 stays the default.
FORMAT4 = "geoenclosure/0.4"
SIGNS = ("POS", "NEG")
GRADE = "DIAGNOSTIC_ONLY"
REASONS = ("BOUNDARY", "SINGULARITY", "SIGN", "KRAWCZYK", "OVERLAP",
           "DEPTH", "INNER_LIMIT", "INCOMPLETE")
_GROUP = {"DECIDED": 0, "NO_SOLUTION": 0, "EXCLUDED": 1, "UNDECIDED": 2}
_NAMES = ("主張 claimed", "除外 excluded", "未決 undecided", "全体 total")


@dataclass(frozen=True)
class Witness:
    """A rational interval that the classifier finds for each leaf, such as a root window."""
    name: str
    meaning: str

    def __post_init__(self):
        sentence(self.name, "witness name")
        sentence(self.meaning, "witness meaning")


@dataclass(frozen=True)
class Rule:
    """Every leaf with this decision and label must have the strict signs listed in
    `require`: pairs (probe index, "POS" or "NEG") on its recorded observations."""
    decision: str
    label: str | None
    require: tuple

    def __post_init__(self):
        require(self.decision in ("DECIDED", "NO_SOLUTION"),
                "rule decision: expected DECIDED or NO_SOLUTION")
        if self.decision == "DECIDED":
            sentence(self.label, "rule label")
        else:
            require(self.label is None, "a NO_SOLUTION rule takes label None")
        pairs = []
        for pair in sequence(self.require, "rule require"):
            index, sign = sequence(pair, "rule requirement", 2)
            integer(index, "rule probe index")
            require(sign in SIGNS, 'rule sign: expected "POS" or "NEG"')
            pairs.append((index, sign))
        require(pairs, "empty rule")
        object.__setattr__(self, "require", tuple(pairs))


def _declared(values, cls, name):
    if isinstance(values, str):
        require(values == "なし", f"{name}: expected なし or a nonempty list")
        return values
    items = sequence(values, name)
    require(items, f"{name}: expected なし or a nonempty list")
    return tuple(typed(v, cls, f"{name} entry") for v in items)


@dataclass(frozen=True)
class Problem:
    name: str
    axes: tuple
    formula: str
    probes: tuple
    witnesses: str | tuple = "なし"
    rules: str | tuple = "なし"

    def __post_init__(self):
        sentence(self.name, "name")
        sentence(self.formula, "formula")
        axes = tuple(sentence(x, "axis name") for x in sequence(self.axes, "axes"))
        require(axes and len(set(axes)) == len(axes), "missing or duplicate axes")
        object.__setattr__(self, "axes", axes)
        witnesses = _declared(self.witnesses, Witness, "witnesses")
        if witnesses != "なし":
            for w in witnesses:
                Witness(w.name, w.meaning)
            require(len({w.name for w in witnesses}) == len(witnesses), "duplicate witness name")
        object.__setattr__(self, "witnesses", witnesses)
        count = 0 if witnesses == "なし" else len(witnesses)
        probes = _probes.freeze(self.probes, len(axes), version=4, witnesses=count)
        object.__setattr__(self, "probes", probes)
        rules = _declared(self.rules, Rule, "rules")
        if rules != "なし":
            for r in rules:
                Rule(r.decision, r.label, r.require)
                require(all(i < len(probes) for i, _ in r.require), "rule probe index out of range")
            keys = [(r.decision, r.label) for r in rules]
            require(len(set(keys)) == len(keys), "duplicate rule for one decision and label")
        object.__setattr__(self, "rules", rules)

    @property
    def witness_count(self):
        return 0 if self.witnesses == "なし" else len(self.witnesses)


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
    format: str = FORMAT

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
    Problem(p.name, p.axes, p.formula, p.probes, p.witnesses, p.rules)
    require(h.format in (FORMAT, FORMAT4), f"format: expected {FORMAT!r} or {FORMAT4!r}")
    if h.format == FORMAT:
        require(p.witnesses == "なし" and p.rules == "なし",
                f"witnesses and rules need format {FORMAT4!r}")
        # Probes valid in format 0.3 only; the new operations need 0.4.
        _probes.freeze(p.probes, len(p.axes), version=3)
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
    grade = typed(h.evidence_grade, str, "evidence_grade")
    require(grade == GRADE, f"wrong evidence grade {grade!r}: this version accepts only {GRADE!r}")
    require(h.package_version == __version__, "wrong package version")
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
    problem = dict(name=p.name, axes=p.axes, formula=p.formula, probes=p.probes)
    if h.format == FORMAT4:
        problem["witnesses"] = "なし" if p.witnesses == "なし" else [
            dict(name=w.name, meaning=w.meaning) for w in p.witnesses]
        problem["rules"] = "なし" if p.rules == "なし" else [
            dict(decision=r.decision, label=r.label, require=[list(x) for x in r.require])
            for r in p.rules]
    return _wire.line(dict(
        type="header", format=h.format,
        problem=problem,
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
    witness: tuple | None = None
    note: str | None = None

    def __post_init__(self):
        object.__setattr__(self, "path", tuple(tuple(step) for step in self.path))
        if self.observed is not None:
            frozen = tuple(x if isinstance(x, str) else tuple(x) for x in self.observed)
            object.__setattr__(self, "observed", frozen)
        if self.witness is not None:
            frozen = tuple(None if x is None else tuple(x) for x in self.witness)
            object.__setattr__(self, "witness", frozen)


def _leaf_bytes(leaf, fmt=FORMAT):
    record = dict(type="leaf", path=leaf.path, box=_coordinates(leaf.box),
                  decision=leaf.decision, label=leaf.label, reason_code=leaf.reason_code,
                  calls=leaf.calls, observed=leaf.observed)
    if fmt == FORMAT4:
        record["witness"] = leaf.witness
        record["note"] = leaf.note
    return _wire.line(record)


def witness_values(values, count, backend):
    """Normalize a classifier's witnesses to a tuple of (lo, hi) rational strings or None."""
    if values is None:
        return (None,) * count
    items = sequence(values, "witness", count)
    result = []
    for item in items:
        if item is None:
            result.append(None)
            continue
        if isinstance(item, Interval):
            require(item.backend == backend, "witness backend differs from ledger")
            lo, hi = item.bounds()
        else:
            a, b = sequence(item, "witness interval", 2)
            lo, hi = rational(a, backend), rational(b, backend)
        require(lo <= hi, "reversed witness interval")
        result.append((qstr(lo), qstr(hi)))
    return tuple(result)


def check_rules(header, leaf):
    """Raise ValueError if a claimed leaf breaks a declared rule (format 0.4)."""
    rules = header.problem.rules
    if rules == "なし" or not leaf.calls:
        return 0
    for rule in rules:
        if (rule.decision, rule.label) == (leaf.decision, leaf.label):
            for index, required in rule.require:
                require(_probes.sign_of(leaf.observed[index], required),
                        f"rule for {leaf.decision} {leaf.label or '-'}: probe {index} "
                        f"is not strictly {required}")
            return 1
    return 0


def evaluate(header, box, witness=None):
    """Evaluate the header's probes on a box and witnesses, as cover.run will record them.

    Returns Intervals and state strings. A classifier that decides from these values
    agrees with the ledger's observations and rules by construction (0.5.0). The
    evaluation uses the header's backend and precision_bits, as cover.run and replay do,
    whatever precision is active when it is called.
    """
    h = typed(header, Header, "header")
    typed(box, Box, "box")
    require(box.backend == h.backend, "box backend differs from ledger")
    values = witness_values(witness, h.problem.witness_count, h.backend)
    with precision(h.precision_bits, backend=h.backend):
        return _probes.evaluate(h.problem.probes, box, values)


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
    return _render_claims(header, summary, header.backend, header.format)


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
