"""Immutable problem declarations, exact three-way accounting and the §6 template."""

from dataclasses import dataclass, field
import re
from types import MappingProxyType

from . import __version__, _probes, _wire, poly
from ._core import (decimal, integer, normalize_fraction_fields, precision, qstr, qtype,
                    rational, require, sentence, sequence, typed, versions)
from .box import Box
from .enclose import Interval, interval, point
from .read import Sign, sign

FORMAT = "geoenclosure/0.3"
# Format 0.4 (package 0.5.0) adds witnesses, rules and leaf notes. Opt in with
# Header(format=FORMAT4); without witnesses or rules, format 0.3 stays the default.
FORMAT4 = "geoenclosure/0.4"
# Format 0.5 (package 0.6.0) adds scans and covers, the operations poly_mv, clip_ok and
# split, ANY requirements and counts in rules, and declared undecided codes U_*.
FORMAT5 = "geoenclosure/0.5"
RICH = (FORMAT4, FORMAT5)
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


def _pair(pair):
    index, required = sequence(pair, "rule requirement", 2)
    integer(index, "rule probe index")
    require(required in SIGNS, 'rule sign: expected "POS" or "NEG"')
    return (index, required)


@dataclass(frozen=True)
class Rule:
    """Every leaf with this decision and label must have the strict signs listed in
    `require`: pairs (probe index, "POS" or "NEG") on its recorded observations.

    Format 0.5 (package 0.6.0): an entry may also be ("ANY", pairs), satisfied when at
    least one of the pairs is; and `counts`, pairs (scan index, n), requires the leaf's
    cover of that scan to hold exactly n root pieces."""
    decision: str
    label: str | None
    require: tuple
    counts: str | tuple = "なし"

    def __post_init__(self):
        require(self.decision in ("DECIDED", "NO_SOLUTION"),
                "rule decision: expected DECIDED or NO_SOLUTION")
        if self.decision == "DECIDED":
            sentence(self.label, "rule label")
        else:
            require(self.label is None, "a NO_SOLUTION rule takes label None")
        pairs = []
        for item in sequence(self.require, "rule require"):
            item = sequence(item, "rule requirement")
            if item and item[0] == "ANY":
                _, members = sequence(item, "ANY requirement", 2)
                members = tuple(_pair(m) for m in sequence(members, "ANY members"))
                require(len(members) >= 2, "ANY needs at least two requirements")
                pairs.append(("ANY", members))
            else:
                pairs.append(_pair(item))
        counts = self.counts
        if isinstance(counts, str):
            require(counts == "なし", "rule counts: expected なし or a nonempty list")
        else:
            items = []
            for pair in sequence(counts, "rule counts"):
                scan, n = sequence(pair, "rule count", 2)
                items.append((integer(scan, "rule scan index"), integer(n, "rule count")))
            require(items, "rule counts: expected なし or a nonempty list")
            require(len({i for i, _ in items}) == len(items), "duplicate scan in rule counts")
            counts = tuple(items)
        require(pairs or counts != "なし", "empty rule")
        object.__setattr__(self, "require", tuple(pairs))
        object.__setattr__(self, "counts", counts)

    def pairs(self):
        """Every (probe index, sign) named by the rule, ANY members included."""
        for item in self.require:
            if item[0] == "ANY":
                yield from item[1]
            else:
                yield item

    @property
    def rich(self):
        """True when the rule uses a format 0.5 feature (ANY or counts)."""
        return self.counts != "なし" or any(item[0] == "ANY" for item in self.require)


@dataclass(frozen=True)
class UndecidedCode:
    """A problem-specific reason for an UNDECIDED leaf (format 0.5): code U_[A-Z][A-Z0-9_]*."""
    code: str
    meaning: str

    def __post_init__(self):
        require(re.fullmatch(r"U_[A-Z][A-Z0-9_]*", typed(self.code, str, "undecided code")),
                "invalid undecided code: expected U_ followed by capitals, digits or _")
        sentence(self.meaning, "undecided code meaning")


@dataclass(frozen=True)
class ScanTest:
    """An expression in ["var"]. Its strict sign `excludes` ("POS" or "NEG") on a piece
    means that no root in the piece is counted (for example: the piece lies outside the
    counted domain); `meaning` says why. Only that sign may mark a TEST piece, and an
    admit pair must require the other sign (0.6.0 review: without a declared sign, a TEST
    piece of the wrong sign could hide a counted root)."""
    expression: object
    meaning: str
    excludes: str

    def __post_init__(self):
        sentence(self.meaning, "scan test meaning")
        require(self.excludes in SIGNS, 'scan test excludes: expected "POS" or "NEG"')


@dataclass(frozen=True)
class ScanEnds:
    """Coefficients (lowest degree first, expressions without var) of a polynomial whose
    sign stands for the scanned function near 0 (NEAR_ZERO) and towards infinity (TAIL)."""
    coefficients: tuple
    meaning: str

    def __post_init__(self):
        require(sequence(self.coefficients, "ends coefficients"), "ends: no coefficients")
        sentence(self.meaning, "ends meaning")


@dataclass(frozen=True)
class Scan:
    """A function of one variable whose roots a leaf can count in a cover (format 0.5).

    function and derivative are expressions in ["var"] (and axes and witnesses).
    start is an expression or "0+" (the open end 0); end is an expression or "oo".
    roots lists the witness indices that may serve as root windows. admit lists
    (test index, sign) pairs that every root window must satisfy strictly."""
    name: str
    meaning: str
    function: object
    derivative: object = "なし"
    start: object = "0+"
    end: object = "oo"
    tests: str | tuple = "なし"
    roots: tuple = ()
    admit: str | tuple = "なし"
    ends: object = "なし"

    def __post_init__(self):
        sentence(self.name, "scan name")
        sentence(self.meaning, "scan meaning")
        tests = _declared(self.tests, ScanTest, "scan tests")
        if tests != "なし":
            tests = tuple(ScanTest(t.expression, t.meaning, t.excludes) for t in tests)
        object.__setattr__(self, "tests", tests)
        roots = tuple(integer(k, "scan root witness") for k in sequence(self.roots, "scan roots"))
        require(len(set(roots)) == len(roots), "duplicate scan root witness")
        object.__setattr__(self, "roots", roots)
        admit = self.admit
        if not isinstance(admit, str):
            admit = tuple(_pair(a) for a in sequence(admit, "scan admit"))
            require(admit, "scan admit: expected なし or a nonempty list")
        else:
            require(admit == "なし", "scan admit: expected なし or a nonempty list")
        object.__setattr__(self, "admit", admit)
        if self.ends != "なし":
            e = typed(self.ends, ScanEnds, "scan ends")
            object.__setattr__(self, "ends", ScanEnds(tuple(e.coefficients), e.meaning))
        require(self.derivative == "なし" or not isinstance(self.derivative, str),
                "scan derivative: expected なし or an expression")
        require(self.start == "0+" or not isinstance(self.start, str),
                'scan start: expected "0+" or an expression')
        require(self.end == "oo" or not isinstance(self.end, str),
                'scan end: expected "oo" or an expression')

    @property
    def test_count(self):
        return 0 if self.tests == "なし" else len(self.tests)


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
    scans: str | tuple = "なし"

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
        probes = _probes.freeze(self.probes, len(axes), version=5, witnesses=count)
        object.__setattr__(self, "probes", probes)
        scans = _declared(self.scans, Scan, "scans")
        if scans != "なし":
            scans = tuple(_freeze_scan(sc, len(axes), count) for sc in scans)
            require(len({sc.name for sc in scans}) == len(scans), "duplicate scan name")
        object.__setattr__(self, "scans", scans)
        rules = _declared(self.rules, Rule, "rules")
        if rules != "なし":
            rules = tuple(Rule(r.decision, r.label, r.require, r.counts) for r in rules)
            for r in rules:
                require(all(i < len(probes) for i, _ in r.pairs()), "rule probe index out of range")
                if r.counts != "なし":
                    require(all(i < self.scan_count for i, _ in r.counts),
                            "rule scan index out of range")
            keys = [(r.decision, r.label) for r in rules]
            require(len(set(keys)) == len(keys), "duplicate rule for one decision and label")
            for r in rules:
                if r.counts == "なし":
                    continue
                named = set()
                for item in r.require:
                    if item[0] != "ANY":
                        named |= _witnesses_in(probes[item[0]])
                for j, _ in r.counts:
                    loose = sorted(_scan_witnesses(scans[j]) - named)
                    if loose:
                        require(False,
                            f"rule for {r.decision} {r.label or '-'}: scan {scans[j].name} refers "
                            f"to witness {loose[0]}, which no plain requirement of the rule names "
                            "(an unpinned witness would let each leaf move the counted range)")
        object.__setattr__(self, "rules", rules)

    @property
    def scan_count(self):
        return 0 if self.scans == "なし" else len(self.scans)

    @property
    def witness_count(self):
        return 0 if self.witnesses == "なし" else len(self.witnesses)


def _freeze_scan(sc, dim, witnesses):
    sc = typed(sc, Scan, "scans entry")

    def f(e, var=True):
        return _probes.freeze([e], dim, version=5, witnesses=witnesses, var=var,
                              need_axis=False)[0]

    tests = sc.tests if sc.tests == "なし" else tuple(
        ScanTest(f(t.expression), t.meaning, t.excludes) for t in sc.tests)
    ends = sc.ends if sc.ends == "なし" else ScanEnds(
        tuple(f(c, var=False) for c in sc.ends.coefficients), sc.ends.meaning)
    frozen = Scan(sc.name, sc.meaning, f(sc.function),
                  sc.derivative if sc.derivative == "なし" else f(sc.derivative),
                  sc.start if sc.start == "0+" else f(sc.start, var=False),
                  sc.end if sc.end == "oo" else f(sc.end, var=False),
                  tests, sc.roots, sc.admit, ends)
    require(all(k < witnesses for k in frozen.roots), "scan root witness out of range")
    if frozen.admit != "なし":
        require(all(t < frozen.test_count for t, _ in frozen.admit), "scan admit test out of range")
        require(all(s != frozen.tests[t].excludes for t, s in frozen.admit),
                "scan admit: a root window must have the counted sign, not the test's excludes")
    return frozen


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
    undecided_codes: str | tuple = "なし"
    backend: str = field(init=False)
    python_flint_version: str | None = field(init=False)
    flint_version: str | None = field(init=False)
    package_version: str = field(init=False, default=__version__)
    format: str = FORMAT

    def __post_init__(self):
        backend = typed(self.domain, Box, "domain").backend
        if not isinstance(self.excluded, str):
            object.__setattr__(self, "excluded", sequence(self.excluded, "excluded"))
        if not isinstance(self.undecided_codes, str):
            object.__setattr__(self, "undecided_codes",
                               sequence(self.undecided_codes, "undecided_codes"))
        binding, core = versions(backend)
        object.__setattr__(self, "backend", backend)
        object.__setattr__(self, "python_flint_version", binding)
        object.__setattr__(self, "flint_version", core)
        validate(self)


def _codes(h):
    return () if h.excluded == "なし" else tuple(e.code for e in h.excluded)


def _ucodes(h):
    return () if h.undecided_codes == "なし" else tuple(u.code for u in h.undecided_codes)


def validate(header):
    h = typed(header, Header, "header")
    p = typed(h.problem, Problem, "problem")
    require(len(p.axes) == typed(h.domain, Box, "domain").dim, "axis count mismatch")
    Problem(p.name, p.axes, p.formula, p.probes, p.witnesses, p.rules, p.scans)
    require(h.format in (FORMAT, FORMAT4, FORMAT5),
            f"format: expected {FORMAT!r}, {FORMAT4!r} or {FORMAT5!r}")
    if h.format == FORMAT:
        require(p.witnesses == "なし" and p.rules == "なし",
                f"witnesses and rules need format {FORMAT4!r}")
        # Probes valid in format 0.3 only; the new operations need 0.4.
        _probes.freeze(p.probes, len(p.axes), version=3)
    if h.format != FORMAT5:
        require(p.scans == "なし", f"scans need format {FORMAT5!r}")
        require(p.rules == "なし" or not any(r.rich for r in p.rules),
                f"ANY and counts in rules need format {FORMAT5!r}")
        require(h.undecided_codes == "なし", f"undecided_codes need format {FORMAT5!r}")
    if h.format == FORMAT4:
        _probes.freeze(p.probes, len(p.axes), version=4, witnesses=p.witness_count)
    if isinstance(h.undecided_codes, str):
        require(h.undecided_codes == "なし", "expected explicit なし or declared undecided codes")
    else:
        require(sequence(h.undecided_codes, "undecided_codes"), "empty undecided_codes")
        for u in h.undecided_codes:
            typed(u, UndecidedCode, "undecided_codes entry")
            UndecidedCode(u.code, u.meaning)
        require(len(set(_ucodes(h))) == len(h.undecided_codes), "duplicate undecided code")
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
    if h.format in RICH:
        problem["witnesses"] = "なし" if p.witnesses == "なし" else [
            dict(name=w.name, meaning=w.meaning) for w in p.witnesses]

        def rule(r):
            d = dict(decision=r.decision, label=r.label, require=[list(x) for x in r.require])
            if h.format == FORMAT5:
                d["counts"] = r.counts if r.counts == "なし" else [list(x) for x in r.counts]
            return d

        problem["rules"] = "なし" if p.rules == "なし" else [rule(r) for r in p.rules]
    if h.format == FORMAT5:
        problem["scans"] = "なし" if p.scans == "なし" else [_scan_record(sc) for sc in p.scans]
    record = dict(
        type="header", format=h.format,
        problem=problem,
        domain=_coordinates(h.domain), claim=h.claim, excluded=excluded,
        conventions=dict(boundaries=c.boundaries, singularities=c.singularities),
        evidence_grade=h.evidence_grade, budget=h.budget, limits=h.limits,
        package_version=h.package_version, backend=h.backend,
        python_flint_version=h.python_flint_version, flint_version=h.flint_version,
        precision_bits=h.precision_bits)
    if h.format == FORMAT5:
        record["undecided_codes"] = "なし" if h.undecided_codes == "なし" else [
            dict(code=u.code, meaning=u.meaning) for u in h.undecided_codes]
    return _wire.line(record)


def _scan_record(sc):
    return dict(
        name=sc.name, meaning=sc.meaning, function=sc.function, derivative=sc.derivative,
        start=sc.start, end=sc.end,
        tests="なし" if sc.tests == "なし" else [
            dict(expression=t.expression, meaning=t.meaning, excludes=t.excludes)
            for t in sc.tests],
        roots=list(sc.roots),
        admit="なし" if sc.admit == "なし" else [list(a) for a in sc.admit],
        ends="なし" if sc.ends == "なし" else dict(
            coefficients=list(sc.ends.coefficients), meaning=sc.ends.meaning))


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
    cover: tuple | None = None

    def __post_init__(self):
        object.__setattr__(self, "path", tuple(tuple(step) for step in self.path))
        if self.observed is not None:
            frozen = tuple(x if isinstance(x, str) else tuple(x) for x in self.observed)
            object.__setattr__(self, "observed", frozen)
        if self.witness is not None:
            frozen = tuple(None if x is None else tuple(x) for x in self.witness)
            object.__setattr__(self, "witness", frozen)
        if self.cover is not None:
            def freeze(x):
                return tuple(freeze(y) for y in x) if isinstance(x, (list, tuple)) else x
            object.__setattr__(self, "cover", freeze(self.cover))


def _leaf_bytes(leaf, fmt=FORMAT):
    record = dict(type="leaf", path=leaf.path, box=_coordinates(leaf.box),
                  decision=leaf.decision, label=leaf.label, reason_code=leaf.reason_code,
                  calls=leaf.calls, observed=leaf.observed)
    if fmt in RICH:
        record["witness"] = leaf.witness
        record["note"] = leaf.note
    if fmt == FORMAT5:
        record["cover"] = leaf.cover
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


def rule_for(header, leaf):
    """The declared rule for the leaf's decision and label, or None."""
    rules = header.problem.rules
    if rules == "なし" or not leaf.calls:
        return None
    for rule in rules:
        if (rule.decision, rule.label) == (leaf.decision, leaf.label):
            return rule
    return None


def _witnesses_in(node):
    """The witness indices an expression refers to."""
    found = set()
    if isinstance(node, (list, tuple)) and node:
        if node[0] == "wit":
            found.add(node[1])
        else:
            for child in node[1:]:
                found |= _witnesses_in(child)
    return found


def _scan_witnesses(sc):
    """Witnesses a scan's expressions refer to (function, derivative, start, end, tests,
    ends); its root windows are not among them unless an expression names them too."""
    exprs = [sc.function]
    exprs += [] if sc.derivative == "なし" else [sc.derivative]
    exprs += [] if sc.start == "0+" else [sc.start]
    exprs += [] if sc.end == "oo" else [sc.end]
    exprs += [] if sc.tests == "なし" else [t.expression for t in sc.tests]
    exprs += [] if sc.ends == "なし" else list(sc.ends.coefficients)
    found = set()
    for e in exprs:
        found |= _witnesses_in(e)
    return found


def _refers_to_witness(node):
    if isinstance(node, (list, tuple)):
        if node and node[0] == "wit":
            return True
        return any(_refers_to_witness(child) for child in node[1:])
    return False


def rule_uses_witness(header, rule):
    """True when the rule surely checks something found for the leaf: counts on a cover,
    a plain requirement on an observation that refers to a witness, or an ANY whose every
    member refers to one (0.6.0, fix log 21; an ANY that a witness-free member can meet
    does not count, found by the 0.6.0 review)."""
    probes = header.problem.probes
    if rule.counts != "なし":
        return True
    for item in rule.require:
        members = item[1] if item[0] == "ANY" else (item,)
        if all(_refers_to_witness(probes[i]) for i, _ in members):
            return True
    return False


def check_rules(header, leaf):
    """Raise ValueError if a claimed leaf breaks a declared rule (format 0.4 and 0.5).

    Returns 1 when a rule covers the leaf, else 0."""
    rule = rule_for(header, leaf)
    if rule is None:
        return 0
    where = f"rule for {leaf.decision} {leaf.label or '-'}"
    for item in rule.require:
        if item[0] == "ANY":
            require(any(_probes.sign_of(leaf.observed[i], s) for i, s in item[1]),
                    f"{where}: none of probes {[i for i, _ in item[1]]} has its sign")
        else:
            index, required = item
            require(_probes.sign_of(leaf.observed[index], required),
                    f"{where}: probe {index} is not strictly {required}")
    if rule.counts != "なし":
        require(leaf.cover is not None, f"{where}: counts need a cover")
        for scan, n in rule.counts:
            pieces = leaf.cover[scan]
            require(pieces is not None, f"{where}: no cover for scan {scan}")
            roots = sum(1 for piece in pieces if piece[0] == "ROOT")
            require(roots == n, f"{where}: scan {scan} has {roots} root pieces, not {n}")
    return 1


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


def _check_decision(decision, label, reason, calls, codes, ucodes=()):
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
        require(reason in REASONS + ("BUDGET",) or reason in ucodes,
                f"unknown undecided reason {reason!r}")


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
    if format_id == FORMAT5:
        if h.undecided_codes == "なし":
            intro.append("undecided_codes = なし")
        else:
            intro.extend(f"undecided {u.code} = {u.meaning}" for u in h.undecided_codes)
    intro += [f"evidence_grade = {h.evidence_grade}", f"calls = {s.calls} / {decimal(h.budget)}",
              f"limits = {h.limits}", f"backend = {backend}", f"ledger_sha256 = {s.ledger_sha256}"]
    title = "# GeoEnclosure " + format_id.split("/")[1]
    lines = [title, "", *("    " + item for item in intro), "",
             "| 区分 | 葉数 | 葉数比 | 体積 | 体積比 |", "|---|---:|---:|---:|---:|"]
    for name, t in zip(_NAMES, (s.claimed, s.excluded, s.undecided, s.total)):
        lines.append(f"| {name} | {t.leaves} | {qstr(t.leaf_fraction)} | "
                     f"{qstr(t.volume)} | {qstr(t.volume_fraction)} |")
    lines += ["", "## 内訳", ""]
    order = {code: i for i, code in enumerate(_codes(h) + _ucodes(h))}

    def sort_key(key):
        decision, reason, label = key
        return (tuple(_GROUP).index(decision), order.get(reason, 0), reason, label or "")

    for key in sorted(s.breakdown, key=sort_key):
        decision, reason, label = key
        t = s.breakdown[key]
        lines.append(f"    {_NAMES[_GROUP[decision]]} {decision} {reason} {t.leaves} "
                     f"{qstr(t.volume)} {qstr(t.volume_fraction)} {label or '-'}")
    return "\n".join(lines) + "\n"


# ---- Format 0.5: covers (package 0.6.0, fix log 20) -------------------------------

KINDS = ("SIGN", "MONO", "ROOT", "TEST", "NEAR_ZERO", "TAIL")
_SHAPES = {"SIGN": 4, "MONO": 5, "ROOT": 5, "TEST": 5, "NEAR_ZERO": 3, "TAIL": 3}


def _q(value, backend, name):
    """A rational of any accepted input form, as its canonical string."""
    if isinstance(value, str):
        return qstr(rational(value, "stdlib"))
    return qstr(rational(value, backend))


def cover_values(values, header):
    """Normalize a classifier's cover to the recorded form: a tuple with one entry per
    scan, each None or a tuple of pieces whose rationals are canonical strings.

    `values` is None, a mapping from scan name to pieces, or a sequence of one entry
    per scan. A piece is one of
      ("SIGN", lo, hi, s)            the function has the strict sign s on [lo, hi]
      ("MONO", lo, hi, s, cuts)      the derivative has one strict sign on every piece
                                     between the cuts, and the function has the strict
                                     sign s at lo and at hi
      ("ROOT", lo, hi, k, cuts)      witness k is [lo, hi] and holds exactly one simple root:
                                     the derivative has one strict sign on every piece
                                     between the cuts, and the function has opposite
                                     strict signs at lo and hi
      ("TEST", lo, hi, t, s)         test t has the strict sign s on [lo, hi]
      ("NEAR_ZERO", eps, s)          the ends polynomial has the strict sign s on (0, eps];
                                     only first, and only with start "0+"
      ("TAIL", X, s)                 the ends polynomial has the strict sign s on [X, oo)
    with s "POS" or "NEG", on every point of the leaf's box."""
    if values is None:
        return None
    p = header.problem
    require(p.scans != "なし", "cover needs declared scans")
    names = [sc.name for sc in p.scans]
    if hasattr(values, "keys"):
        require(set(values.keys()) <= set(names), "cover names an undeclared scan")
        entries = [values.get(n) for n in names]
    else:
        entries = list(sequence(values, "cover", len(names)))
    backend = header.backend
    result = []
    for entry in entries:
        if entry is None:
            result.append(None)
            continue
        pieces = []
        for piece in sequence(entry, "cover pieces"):
            piece = tuple(x.value if isinstance(x, Sign) else x
                          for x in sequence(piece, "cover piece"))
            require(piece and piece[0] in KINDS, f"cover piece kind: expected one of {KINDS}")
            kind = piece[0]
            require(len(piece) == _SHAPES[kind], f"{kind} piece: expected {_SHAPES[kind]} entries")
            if kind == "SIGN":
                pieces.append((kind, _q(piece[1], backend, "lo"), _q(piece[2], backend, "hi"),
                               piece[3]))
            elif kind in ("MONO", "ROOT"):
                cuts = tuple(_q(c, backend, "cut") for c in sequence(piece[4], f"{kind} cuts"))
                pieces.append((kind, _q(piece[1], backend, "lo"), _q(piece[2], backend, "hi"),
                               piece[3], cuts))
            elif kind == "TEST":
                pieces.append((kind, _q(piece[1], backend, "lo"), _q(piece[2], backend, "hi"),
                               piece[3], piece[4]))
            else:
                pieces.append((kind, _q(piece[1], backend, "end"), piece[2]))
        result.append(tuple(pieces))
    return tuple(result)


def _span(piece):
    """(lo, hi) as stdlib Fractions; hi None for TAIL."""
    kind = piece[0]
    if kind == "NEAR_ZERO":
        return rational("0", "stdlib"), rational(piece[1], "stdlib")
    if kind == "TAIL":
        return rational(piece[1], "stdlib"), None
    return rational(piece[1], "stdlib"), rational(piece[2], "stdlib")


def cover_structure(header, leaf):
    """Check a recorded cover without arithmetic: shapes, canonical rationals,
    contiguity, ends, root windows equal to their witnesses. Raise ValueError."""
    p = header.problem
    if leaf.cover is None:
        return
    require(leaf.calls and leaf.decision in ("DECIDED", "NO_SOLUTION"),
            "a cover belongs to a claimed leaf")
    require(p.scans != "なし", "cover needs declared scans")
    entries = sequence(leaf.cover, "cover", len(p.scans))
    used = set()
    for sc, entry in zip(p.scans, entries):
        if entry is None:
            continue
        pieces = sequence(entry, f"cover of {sc.name}")
        require(pieces, f"cover of {sc.name}: expected null or a nonempty list")
        previous = None
        for i, piece in enumerate(pieces):
            piece = sequence(piece, "cover piece")
            require(piece and piece[0] in KINDS, "unknown cover piece kind")
            kind = piece[0]
            require(len(piece) == _SHAPES[kind], f"{kind} piece: expected {_SHAPES[kind]} entries")
            for value in piece[1:3] if kind not in ("NEAR_ZERO", "TAIL") else piece[1:2]:
                rational(typed(value, str, "cover Q"), "stdlib")
            if kind in ("SIGN", "MONO"):
                require(piece[3] in SIGNS, f"{kind} sign: expected POS or NEG")
            if kind == "TEST":
                require(integer(piece[3], "TEST index") < sc.test_count, "TEST index out of range")
                require(piece[4] == sc.tests[piece[3]].excludes,
                        f"TEST piece: test {piece[3]} excludes only with sign "
                        f"{sc.tests[piece[3]].excludes}")
            elif kind == "ROOT":
                k = integer(piece[3], "ROOT witness")
                require(k in sc.roots, f"witness {k} is not a root window of {sc.name}")
                require(k not in used, f"witness {k} used by two root pieces")
                used.add(k)
                require(leaf.witness is not None and leaf.witness[k] is not None,
                        f"ROOT piece needs witness {k}")
                require(tuple(leaf.witness[k]) == (piece[1], piece[2]),
                        f"ROOT piece differs from witness {k}")
            if kind in ("MONO", "ROOT"):
                lo, hi = _span(piece)
                last = lo
                for c in sequence(piece[4], f"{kind} cuts"):
                    c = rational(typed(c, str, "cut Q"), "stdlib")
                    require(last < c < hi, f"{kind} cuts must increase strictly inside the piece")
                    last = c
            if kind in ("NEAR_ZERO", "TAIL"):
                require(piece[2] in SIGNS, f"{kind} sign: expected POS or NEG")
                require(sc.ends != "なし", f"{kind} needs declared ends for {sc.name}")
            if kind in ("MONO", "ROOT"):
                require(sc.derivative != "なし", f"{kind} needs a declared derivative")
            lo, hi = _span(piece)
            if kind == "NEAR_ZERO":
                require(hi > 0, "NEAR_ZERO: expected eps > 0")
                require(i == 0, "NEAR_ZERO must be the first piece")
                # The lemma gives the sign on (0, eps] only: a closed start at or below 0 would
                # leave the point 0 uncounted (0.6.0 Codex review F-01).
                require(sc.start == "0+", f"NEAR_ZERO needs start 0+ in {sc.name}")
            elif kind == "TAIL":
                require(lo > 0, "TAIL: expected X > 0")
            else:
                require(lo < hi, f"{kind} piece: expected lo < hi")
            if kind == "TAIL":
                require(i == len(pieces) - 1, "TAIL must be the last piece")
            if previous is not None:
                require(lo == previous, f"cover of {sc.name}: gap or overlap at {qstr(previous)}")
            previous = hi
        first, last = _span(pieces[0]), _span(pieces[-1])
        if sc.start == "0+":
            require(first[0] == 0, f"cover of {sc.name} must start at 0")
        if sc.end == "oo":
            require(pieces[-1][0] == "TAIL", f"cover of {sc.name} must end with TAIL")
        else:
            require(pieces[-1][0] != "TAIL", f"TAIL needs end oo in {sc.name}")


def _exact_end(expr, leaf):
    """The exact value of a start or end that is a rational constant ["q", r] or an end
    or midpoint of a recorded witness, as a stdlib rational; else None. On arb these
    convert with outward rounding, which a cover that starts exactly there must not fail
    (found by the 0.6.0 counterexample search on arb)."""
    op = expr[0]
    if op == "q":
        return rational(expr[1], "stdlib")
    if op in ("lo", "hi", "mid") and expr[1][0] == "wit":
        k = expr[1][1]
        if leaf.witness is None or leaf.witness[k] is None:
            return None
        a, b = (rational(v, "stdlib") for v in leaf.witness[k])
        return a if op == "lo" else b if op == "hi" else (a + b) / 2
    return None


def _sign_name(x):
    if isinstance(x, str):
        return None
    s = sign(x)
    return s.value if s in (Sign.POS, Sign.NEG) else None


def check_cover(header, leaf):
    """Recompute every piece of a leaf's cover on its box (format 0.5). Raise ValueError
    on the first piece that fails. Call under the header's backend and precision."""
    if leaf.cover is None:
        return 0
    cover_structure(header, leaf)
    p = header.problem
    witness = leaf.witness if leaf.witness is not None else ()

    def ev(expr, var=None):
        return _probes.evaluate((expr,), leaf.box, witness, var)[0]

    def bounds(expr, where, name):
        """(lower, upper) of a start or end as stdlib rationals: exact for a constant or
        a witness end, else the endpoints of its enclosure on the box."""
        exact = _exact_end(expr, leaf)
        if exact is not None:
            return exact, exact
        v = ev(expr)
        require(not isinstance(v, str), f"{where}: {name} has a state")
        return tuple(rational(qstr(b), "stdlib") for b in v.bounds())

    for sc, entry in zip(p.scans, leaf.cover):
        if entry is None:
            continue
        where = f"cover of {sc.name}"
        f = lambda x: ev(sc.function, x)
        df = lambda x: ev(sc.derivative, x)
        s_lo, s_hi = (0, 0) if sc.start == "0+" else bounds(sc.start, where, "start")
        e_lo, e_hi = (None, None) if sc.end == "oo" else bounds(sc.end, where, "end")
        for piece in entry:
            kind = piece[0]
            if kind in ("SIGN", "MONO", "ROOT", "TEST"):
                lo, hi = rational(piece[1], header.backend), rational(piece[2], header.backend)
                span = f"{kind} [{piece[1]}, {piece[2]}]"
            if kind == "SIGN":
                require(_sign_name(f(interval(lo, hi))) == piece[3],
                        f"{where}: {span}: function not strictly {piece[3]}")
            elif kind == "TEST":
                t = sc.tests[piece[3]]
                require(_sign_name(ev(t.expression, interval(lo, hi))) == piece[4],
                        f"{where}: {span}: test {piece[3]} not strictly {piece[4]}")
            elif kind == "MONO":
                cuts = [lo] + [rational(c, header.backend) for c in piece[4]] + [hi]
                slopes = {_sign_name(df(interval(a, b))) for a, b in zip(cuts, cuts[1:])}
                require(len(slopes) == 1 and None not in slopes,
                        f"{where}: {span}: derivative not strictly of one sign")
                for x in (lo, hi):
                    require(_sign_name(f(point(x))) == piece[3],
                            f"{where}: {span}: function not strictly {piece[3]} at {qstr(x)}")
            elif kind == "ROOT":
                # A counted root window lies in [start, end] for every parameter point
                # (0.6.0 review: a cover reaching past start could count a root outside).
                w_lo, w_hi = _span(piece)
                require(w_lo >= s_hi and (e_lo is None or w_hi <= e_lo),
                        f"{where}: {span}: root window outside the counted range [start, end]")
                cuts = [lo] + [rational(c, header.backend) for c in piece[4]] + [hi]
                slopes = {_sign_name(df(interval(a, b))) for a, b in zip(cuts, cuts[1:])}
                require(len(slopes) == 1 and None not in slopes,
                        f"{where}: {span}: derivative not strictly of one sign")
                slope, = slopes
                ends = (_sign_name(f(point(lo))), _sign_name(f(point(hi))))
                want = ("NEG", "POS") if slope == "POS" else ("POS", "NEG")
                require(ends == want, f"{where}: {span}: function signs at the ends are {ends}")
                if sc.admit != "なし":
                    for t, s in sc.admit:
                        require(_sign_name(ev(sc.tests[t].expression, interval(lo, hi))) == s,
                                f"{where}: {span}: admit test {t} not strictly {s}")
            else:
                coefficients = [ev(c) for c in sc.ends.coefficients]
                require(not any(isinstance(c, str) for c in coefficients),
                        f"{where}: ends coefficients have a state")
                end = rational(piece[1], header.backend)
                found = poly.near_zero(coefficients, end) if kind == "NEAR_ZERO" else \
                    poly.tail(coefficients, end)
                require(found is not None and found.value == piece[2],
                        f"{where}: {kind} at {piece[1]} not strictly {piece[2]}")
        if sc.start != "0+":
            require(_span(entry[0])[0] <= s_lo, f"{where}: the cover starts above the start")
        if sc.end != "oo":
            require(_span(entry[-1])[1] >= e_hi, f"{where}: the cover ends below the end")
    return 1


def scan_functions(header, name, box, witness=None):
    """Callables (p, dp, tests) that enclose a declared scan's function, derivative and
    tests over an Interval of the variable, for every point of `box` (format 0.5).

    They evaluate exactly as the ledger recomputes a cover, at the header's backend and
    precision, so pieces found with them pass check_cover (pass p and dp to
    roots1d.isolate, then roots1d.to_cover). A state (such as DIV_ZERO) raises
    ArithmeticError naming it; dp is None when the scan declares no derivative."""
    h = typed(header, Header, "header")
    typed(box, Box, "box")
    require(box.backend == h.backend, "box backend differs from ledger")
    require(h.problem.scans != "なし", "no scans declared")
    found = [sc for sc in h.problem.scans if sc.name == name]
    require(found, f"no scan named {name!r}")
    sc, = found
    values = witness_values(witness, h.problem.witness_count, h.backend)

    def make(expr):
        def f(x):
            typed(x, Interval, "x")
            with precision(h.precision_bits, backend=h.backend):
                v = _probes.evaluate((expr,), box, values, x)[0]
            if isinstance(v, str):
                raise ArithmeticError(f"scan {name}: {v}")
            return v
        return f

    tests = () if sc.tests == "なし" else tuple(make(t.expression) for t in sc.tests)
    dp = None if sc.derivative == "なし" else make(sc.derivative)
    return make(sc.function), dp, tests
