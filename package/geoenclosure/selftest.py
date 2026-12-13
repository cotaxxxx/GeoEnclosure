"""Run with python -m geoenclosure.selftest [--backend arb|stdlib|auto]."""

import argparse
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import unittest

from . import box, check, cover, enclose as en, krawczyk as k, ledger
from ._core import qtype, select
from .read import Sign, sign


def _example(backend):
    return ledger.Header(
        problem=ledger.Problem("一次式の零", ["x"], "F(x) = x - 3/8",
                               [["sub", ["axis", 0], ["q", "3/8"]]]),
        domain=box.Box([(0, 1)], backend=backend),
        claim="対象とする各区間で F の零の個数を数える。",
        excluded=[ledger.Exclusion("X_BAND", "3/4 <= x < 7/8", "比較の対象から帯を外す。")],
        conventions=ledger.Conventions("左閉右開、全体の右端だけ含む。", "なし"),
        budget=6, limits="なし")


def _probes(backend):
    x, y = ["axis", 0], ["axis", 1]
    zero, two = ["q", "0"], ["q", "2"]
    empty = ["clip", x, ["range", "4", "5"]]
    bad = ["sqrtp", ["neg", two]]
    div = ["div", y, zero]
    expressions = [x, ["abs", y], ["sq", y], ["sqrtp", two], ["sqrtp", ["q", "1/9"]],
                   ["mul", ["q", "1/3"], x], ["div", ["add", y, x], two],
                   ["hull", y, x], ["clip", x, y], empty, div, bad,
                   ["sub", empty, div], ["add", two, bad]]
    return ledger.Header(
        problem=ledger.Problem("演算の試験", ["x", "y"], "x, y と四則・平方根の包み", expressions),
        domain=box.Box([(0, 2), (-1, 1)], backend=backend),
        claim="区間と定義域外などの状態を区別して記録する。", excluded="なし",
        conventions=ledger.Conventions("共有面を両方に含む。", "零除算は状態として残す。"),
        budget=2, precision_bits=32, limits="なし")


def _exp_log(backend):
    x, zero, one = ["axis", 0], ["q", "0"], ["q", "1"]
    overflow = ["exp", ["q", "1025"]]
    domain = ["logp", ["range", "0", "1"]]
    probes = [["exp", x], ["logp", x], ["logp", ["exp", x]], ["exp", ["logp", x]],
              ["exp", zero], ["logp", one], overflow, domain,
              ["logp", ["exp", ["q", "-1025"]]], ["exp", domain],
              ["add", overflow, domain], ["add", domain, overflow]]
    return ledger.Header(
        problem=ledger.Problem("Exponential and logarithm", ["x"],
                               "exp(x), ln(x), compositions, exact points and invalid inputs.",
                               probes),
        domain=box.Box([("1/2", 2)], backend=backend),
        claim="Enclose exp(x) and ln(x) and distinguish range and domain failures.",
        excluded="なし",
        conventions=ledger.Conventions("Both endpoints included.",
                                       "Record invalid probe inputs as states."),
        budget=1, limits="なし", precision_bits=32)

_REGISTERED = {
    "arb": ("43aa912945845197b0e57e3a382a8371c98cf4cb7a203f8be224be9972d3630b",
            "ea1d66b509f481994ea0a2ee87c4d201f3579eb22db132cac4445ae526858d28",
            "81f6bbc216399d0f6fd5bee7a420d43e1fa835ecb244944df90c671a0501223a"),
    "stdlib": ("fefe8248fd72b8b0ef54914ee08ffdec5f1be97e641432082c406cb80a050ab6",
               "76429bb2cc0c33c8f05bba524491bcf197049572b9b15e166c67a99611d441ba",
               "caa7ff196762c6b2fccc4ffdab9ad88ca5508f78f93b54cc022c801f3e1254df"),
}

# Complete §8 ledgers in format order (0.1, 0.2).
_EXAMPLE_SHA = {
    "arb": ("15dbf4e79d18ab7188799d258e6d4a3eb10ba6e5adf6b4d20ecf4d0d6c5140e5",
            "1957d002a21f035ac1235536529b439777655edfa3f6f3b08b170db33f9aab07"),
    "stdlib": ("8f22229c256e72475b633cbb6113fac52807f2ba7dab40526b7eb8a13dca1461",
               "7cabed49037eca614688dadf5e3c53bd22e4f96075651e44276d651d10ba07f8"),
}


def _classify(tile):
    (a, b), = tile.bounds
    Q = qtype(tile.backend)
    left, right = Q(3, 4), Q(7, 8)
    if left <= a and b <= right:
        return cover.EXCLUDED("X_BAND")
    if a < right and left < b:
        return cover.SPLIT(0)
    result = k.test(tile, lambda z: (z[0] - en.point("3/8"),),
                    lambda z: ((en.point(1),),))
    if result.status == k.KStatus.UNIQUE_ROOT:
        return cover.DECIDED("roots=1")
    if result.status == k.KStatus.NO_ROOT:
        return cover.NO_SOLUTION
    return cover.UNDECIDED("KRAWCZYK")


class Tests(unittest.TestCase):
    backend = "auto"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "result"
        self.data = self.out / "ledger.jsonl"
        self.claims = self.out / "CLAIMS.md"
        self.h = _example(self.backend)
        self.p = _probes(self.backend)
        self.e = _exp_log(self.backend)
        self.Q = qtype(self.backend)
        # Reproducible fixtures are pinned to the §8 wheel. Other FLINT builds
        # have their own version strings and cannot claim its byte-level result.
        self.reference = self.h.flint_version in (None, "3.6.0")
        if self.reference:
            fixtures = (self.h, self.p, self.e)
            for h, digest in zip(fixtures, _REGISTERED[self.backend], strict=True):
                self.assertEqual(sha256(ledger.header_bytes(h)).hexdigest(), digest)
        context = en.precision(128, backend=self.backend)
        context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)

    def sample(self):
        return cover.run(self.h, _classify, out=self.out)

    def rewrite(self, transform):
        """Update the real hash too, so a stale digest cannot make a negative test pass."""
        original = self.data.read_bytes()
        modified = transform(original)
        self.assertNotEqual(original, modified)
        self.data.write_bytes(modified)
        self.claims.write_bytes(self.claims.read_bytes().replace(
            sha256(original).hexdigest().encode(), sha256(modified).hexdigest().encode()))

    def corrupt(self, old, new, error, leaves=()):
        self.sample()
        self.rewrite(lambda raw: raw.replace(old, new, 1))
        with self.assertRaisesRegex(check.CheckError, error):
            check.verify(self.out, leaves=leaves)

    def test_unique_and_no_root(self):
        def f(z):
            return (en.sq(z[0]) - en.point(2),)

        def j(z):
            return ((en.point(2) * z[0],),)

        result = k.test(box.Box([(1, 2)]), f, j)
        self.assertEqual(result.status, k.KStatus.UNIQUE_ROOT)
        self.assertLess(result.q_upper, 1)
        self.assertEqual(k.test(box.Box([(2, 3)]), f, j).status, k.KStatus.NO_ROOT)
        self.assertIsNone(k.test(box.Box([(-1, 1)]), f, j).image)
        self.assertEqual(k.test(box.Box([(1, 2)]), f, j, C=[[0]]).status, k.KStatus.UNKNOWN)
        with self.assertRaises(ValueError):
            k.test(self.h.domain, f, j, center=[0])

    def test_contact_and_pivot(self):
        def identity(z):
            return z

        def derivative(z):
            return ((en.point(1),),)

        self.assertEqual(k.test(self.h.domain, identity, derivative).status, k.KStatus.UNKNOWN)
        z, one = en.point(0), en.point(1)
        b = box.Box([(-1, 1), (-1, 1)])
        result = k.test(b, lambda v: v[::-1], lambda v: ((z, one), (one, z)))
        self.assertEqual(result.status, k.KStatus.UNIQUE_ROOT)
        self.assertEqual(result.q_upper, 0)
        with self.assertRaises(ValueError):
            k.test(b, identity, derivative)

    def test_exact_zero(self):
        for a, b, expected in [(0, 0, Sign.EXACT_ZERO), (0, 1, Sign.CONTAINS_ZERO),
                               (-1, 0, Sign.CONTAINS_ZERO), (-1, 1, Sign.CONTAINS_ZERO),
                               (-3, -1, Sign.NEG), (1, 3, Sign.POS)]:
            self.assertEqual(sign(en.interval(a, b)), expected)

    def test_interval_corners(self):
        x, y = en.interval(-2, 3), en.interval(-4, -2)
        for value, bounds in [(x*y, (-12, 8)), (x/y, (self.Q(-3, 2), 1)),
                              (abs(x), (0, 3)), (en.sq(x), (0, 9)), (-x, (-3, 2)),
                              (en.clip(x, y), (-2, -2)), (en.hull(x, y), (-4, 3))]:
            self.assertEqual(value.bounds(), bounds)
        self.assertIsNone(en.clip(y, en.point(0)))
        with self.assertRaises(ZeroDivisionError):
            y / x
        with self.assertRaises(ValueError):
            en.sqrtp(x)
        with self.assertRaises(TypeError):
            x + 1

    def test_exact_negation_across_precisions(self):
        with en.precision(258):
            x = en.point("1/3")
            y = en.point("-1/3")
        a, b = x.bounds()
        with en.precision(4):
            self.assertEqual((-x).bounds(), (-b, -a))
            self.assertEqual(abs(y).bounds(), (a, b))
            self.assertEqual(abs(x).bounds(), (a, b))

    def test_precision_and_sqrt(self):
        before = en.sqrtp(en.point(2)).bounds()
        with self.assertRaisesRegex(RuntimeError, "restore"):
            with en.precision(4):
                a, b = en.sqrtp(en.point(2)).bounds()
                self.assertLess(a*a, 2)
                self.assertGreater(b*b, 2)
                if self.backend == "stdlib":
                    self.assertEqual((a, b), (self.Q(11, 8), self.Q(23, 16)))
                    self.assertEqual(en.sqrtp(en.point("1/9")).bounds(), (self.Q(1, 3),)*2)
                raise RuntimeError("restore")
        self.assertEqual(before, en.sqrtp(en.point(2)).bounds())
        if self.backend == "arb":
            import flint
            self.assertEqual(en.from_arb(flint.arb(2)).bounds(), (2, 2))
            with self.assertRaises(ArithmeticError):
                en.from_arb(flint.arb("nan"))
            with en.precision(backend="stdlib"):
                with self.assertRaises(ValueError):
                    en.from_arb(flint.arb(1))
        else:
            with self.assertRaises(ValueError):
                en.from_arb(None)

    def test_exp_log_exact(self):
        self.assertEqual(en.exp(en.point(0)).bounds(), (1, 1))
        self.assertEqual(en.logp(en.point(1)).bounds(), (0, 0))
        for f in en.exp, en.logp:
            with self.assertRaises(TypeError):
                f(1)

    def test_exp_log_monotone(self):
        for f, a, b, lo, hi in ((en.exp, -1, 1, 5, 44), (en.logp, "1/2", 2, -12, 12)):
            with en.precision(4):
                y = f(en.interval(a, b))
                self.assertEqual(y.bounds(), (f(en.point(a)).bounds()[0], f(en.point(b)).bounds()[1]))
                if self.backend == "stdlib":
                    self.assertEqual(y.bounds(), (self.Q(lo, 16), self.Q(hi, 16)))
                    self.assertEqual(f(en.point(a)).bounds()[1], self.Q(lo + 1, 16))
                    self.assertEqual(f(en.point(b)).bounds()[0], self.Q(hi - 1, 16))
            with en.precision(37):
                x = en.interval("1/3", "7/5")
                if self.backend == "arb":
                    raw = type(x.lo).exp if f is en.exp else type(x.lo).log
                    self.assertEqual(f(x).bounds(), (raw(x.lo).lower().fmpq(),
                                                     raw(x.hi).upper().fmpq()))
                else:
                    self.assertEqual(f(x).bounds(), (f(en.point("1/3")).lo, f(en.point("7/5")).hi))

    def test_exp_log_limits(self):
        for x in (en.interval(-1025, 0), en.interval(0, 1025), en.point("2049/2")):
            with self.assertRaises(ValueError):
                en.exp(x)
        for x in (en.point(0), en.interval(-2, -1), en.interval(0, 1), en.interval(-1, 2)):
            with self.assertRaises(ValueError):
                en.logp(x)
        a, b = en.exp(en.point(1024)).bounds()
        self.assertTrue(2**1477 < a < b < 2**1478)
        c, d = en.exp(en.point(-1024)).bounds()
        self.assertTrue(0 <= c < d < self.Q(1, 2**127))
        self.assertEqual(en.exp(en.interval(-1024, 1024)).bounds(), (c, b))
        if self.backend == "stdlib":
            step = self.Q(1, 2**128)
            self.assertEqual((b - a, c, d), (step, 0, step))
            with self.assertRaises(ValueError):
                en.logp(en.exp(en.point(-1024)))
        x = en.interval(self.Q(1, 2**4096), 2**4096)
        lo, hi = en.logp(x).bounds()
        self.assertTrue(-2840 < lo < -2839 and 2839 < hi < 2840)

    def test_exp_log_close_to_grid(self):
        # These integers bracket ln(2) and e after scaling by 2**256.
        ln2 = 80260960185991308862233904206310070533990667611589946606122867505419956976171
        e = 314755532053104800366792994148650327680839049479391720089470383831132767571951
        h = self.Q(1, 2**128)
        for f, k, target in ((en.exp, ln2, 2), (en.logp, e, 1)):
            # At 128 absolute fractional bits the stdlib floor must change by one.
            # Arb uses enough significant bits here to separate the two inputs.
            p = 128 if self.backend == "stdlib" else 300
            with en.precision(p):
                left = f(en.point(self.Q(k, 2**256))).bounds()
                right = f(en.point(self.Q(k + 1, 2**256))).bounds()
                if self.backend == "stdlib":
                    self.assertEqual(left, (target - h, target))
                    self.assertEqual(right, (target, target + h))
                else:
                    self.assertLess(left[1], target)
                    self.assertGreater(right[0], target)
        if self.backend == "stdlib":
            for f, x, y in ((en.exp, 0, 1), (en.logp, 1, 0)):
                tiny = self.Q(1, 2**500)
                self.assertEqual(f(en.point(x - tiny)).bounds(), (y - h, y))
                self.assertEqual(f(en.point(x + tiny)).bounds(), (y, y + h))

    def test_exp_log_replay(self):
        s = cover.run(self.e, lambda b: cover.UNDECIDED("SIGN"), out=self.out)
        if self.reference:
            digest = {
                "arb": "5ff8a2eb1baf32a752ec11f8a858b646f32581db3461fce150cbbb948357e722",
                "stdlib": "1b0a823fd07e7f8e8996fbe6ef6932170c733844018e674c3fb9b46b06026b80",
            }
            self.assertEqual(s.ledger_sha256, digest[self.backend])
        r = check.verify(self.out, leaves=[0])
        self.assertEqual(r.replay[0], ("INTERVAL_MATCH",)*6 + ("STATE_MATCH",)*6)
        self.assertIn(b'["1","1"],["0","0"],"EXP_RANGE","LOG_DOMAIN","EXP_RANGE",'
                      b'"LOG_DOMAIN","EXP_RANGE","LOG_DOMAIN"', self.data.read_bytes())
        self.rewrite(lambda raw: raw.replace(b'"LOG_DOMAIN"', b'"EXP_RANGE"', 1))
        with self.assertRaisesRegex(check.CheckError, "probe 7 observed mismatch"):
            check.verify(self.out, leaves=[0])

    def legacy_sample(self):
        self.sample()
        self.rewrite(lambda raw: raw.replace(b'geoenclosure/0.2', b'geoenclosure/0.1', 1)
                     .replace(b'"0.2.0"', b'"0.1.0"', 1))
        self.claims.write_bytes(self.claims.read_bytes().replace(
            b'# GeoEnclosure 0.2', b'# GeoEnclosure 0.1', 1))

    def test_legacy_replay(self):
        self.legacy_sample()
        r = check.verify(self.out, leaves=range(4), backend=self.backend)
        if self.reference:
            self.assertEqual(r.summary.ledger_sha256, _EXAMPLE_SHA[self.backend][0])
        self.assertEqual(r.replay, {0: ("INTERVAL_MATCH",), 1: ("INTERVAL_MATCH",),
                                    2: ("INTERVAL_MATCH",), 3: "NOT_EVALUATED"})

    def test_legacy_reject_new_syntax_and_states(self):
        self.legacy_sample()
        original, claims = self.data.read_bytes(), self.claims.read_bytes()
        self.claims.write_bytes(claims.replace(b'# GeoEnclosure 0.1', b'# GeoEnclosure 0.2'))
        with self.assertRaisesRegex(check.CheckError, "CLAIMS.md"):
            check.verify(self.out)
        for old, new, error in (
            (b'["axis",0]', b'["exp",["axis",0]]', "exp is invalid"),
            (b'["axis",0]', b'["logp",["axis",0]]', "logp is invalid"),
            (b'["axis",0]', b'["log",["axis",0]]', "unknown operation"),
            (b'["-3/8","1/8"]', b'"EXP_RANGE"', "unknown observed state"),
            (b'["-3/8","1/8"]', b'"LOG_DOMAIN"', "unknown observed state"),
            (b'"0.1.0"', b'"0.2.0"', "wrong package_version"),
            (b'geoenclosure/0.1', b'geoenclosure/0.2', "wrong package_version"),
        ):
            with self.subTest(new=new):
                self.data.write_bytes(original)
                self.claims.write_bytes(claims)
                self.rewrite(lambda raw: raw.replace(old, new, 1))
                with self.assertRaisesRegex(check.CheckError, error):
                    check.verify(self.out)

    def test_exp_log_grammar(self):
        x = ["axis", 0]
        for node in (["exp"], ["exp", x, x], ["logp"], ["logp", x, x], ["log", x]):
            with self.assertRaises(ValueError):
                replace(self.h.problem, probes=[x, node])

    def test_rationals(self):
        for q in ("-0", "2/4", "1/1", "0/7", "0.5", "1e3", "02", "１", "+1", "3/0"):
            with self.subTest(q=q), self.assertRaises(ValueError):
                en.point(q)
        for q in (True, 0.5, None):
            with self.assertRaises(TypeError):
                en.point(q)
        with self.assertRaises(ValueError):
            box.Box([(1, 1)])
        b = box.Box([("-1/3", "2/3"), (2, 4)])
        self.assertEqual(b.midpoint(), (self.Q(1, 6), 3))
        self.assertEqual(b.volume(), 2)
        self.assertEqual(b.split(0)[1].backend, self.backend)

    def test_tiling(self):
        domain = self.p.domain
        a, b = domain.split(1)
        lo, hi = box.Tile([(1, 0)], a), box.Tile([(1, 1)], b)
        self.assertEqual(box.check_tiling(domain, [lo, hi]).volume, 4)
        for tiles in ([], [lo], [hi], [lo, lo], [hi, lo], [lo, hi, hi],
                      [lo, box.Tile([(1, 1)], a)], [lo, box.Tile([(0, 1)], b)]):
            with self.assertRaises(ValueError):
                box.check_tiling(domain, tiles)

    def test_missing_header_stops(self):
        args = {n: getattr(self.h, n) for n in
                ("problem", "domain", "claim", "excluded", "conventions", "limits", "budget")}
        seen = []
        for missing in ("claim", "excluded", "conventions", "limits"):
            with self.subTest(missing=missing), self.assertRaises(TypeError):
                h = ledger.Header(**{k: v for k, v in args.items() if k != missing})
                cover.run(h, seen.append, out=self.out)
        for key, value in (("limits", ""), ("claim", " leading"), ("claim", "a\u2028b"),
                           ("excluded", []), ("excluded", self.h.excluded * 2), ("budget", 0),
                           ("precision_bits", True), ("conventions", None), ("limits", "\u3000")):
            with self.subTest(key=key), self.assertRaises((TypeError, ValueError)):
                cover.run(replace(self.h, **{key: value}), seen.append, out=self.out)
        self.assertEqual(seen, [])
        self.assertFalse(self.out.exists())

    def test_probe_validation_and_freezing(self):
        for expr in (["axis", 1], ["axis", False], ["q", "1"], ["range", "4", "2"],
                     ["sqrtp"], ["eval", "foo"], ["q", 1]):
            with self.assertRaises((TypeError, ValueError)):
                replace(self.h.problem, probes=[expr])
        nodes = [["axis", 0]]
        problem = replace(self.h.problem, probes=nodes)
        nodes[0][1] = 1
        self.assertEqual(problem.probes, (("axis", 0),))

    def test_unregistered_exclusion_and_header_first(self):
        def unexpected(tile):
            initial = (self.out / "ledger.jsonl.partial").read_bytes()
            self.assertEqual(initial, ledger.header_bytes(self.h))
            return cover.EXCLUDED("X_OTHER")

        with self.assertRaisesRegex(ValueError, "undeclared"):
            cover.run(self.h, unexpected, out=self.out)
        self.assertFalse(self.data.exists())
        self.assertFalse(self.claims.exists())
        with self.assertRaises(FileExistsError):
            self.sample()

    def test_user_errors_propagate(self):
        with self.assertRaises(ZeroDivisionError):
            cover.run(self.h, lambda tile: 1 // 0, out=self.out)
        self.assertFalse(self.claims.exists())
        with self.assertRaises(ValueError):
            cover.UNDECIDED("BUDGET")
        with self.assertRaises(ValueError):
            cover.UNDECIDED("OTHER")

    def test_section_8(self):
        s = self.sample()
        if self.reference:
            self.assertEqual(s.ledger_sha256, _EXAMPLE_SHA[self.backend][1])
        self.assertEqual((s.calls, s.total.leaves, s.budget), (6, 4, 6))
        self.assertEqual(s.claimed.leaf_fraction, self.Q(1, 2))
        self.assertEqual(s.claimed.volume_fraction, self.Q(3, 4))
        self.assertEqual(s.excluded.volume_fraction, self.Q(1, 8))
        self.assertEqual(s.undecided.volume_fraction, self.Q(1, 8))
        self.assertIn(("NO_SOLUTION", "NO_SOLUTION", None), s.breakdown)
        self.assertEqual(check.verify(self.out).replay, {})
        report = check.verify(self.out, leaves=range(4), backend=self.backend)
        self.assertEqual(report.summary, s)
        self.assertEqual(report.tiling.splits, 3)
        self.assertEqual(report.replay, {0: ("INTERVAL_MATCH",), 1: ("INTERVAL_MATCH",),
                                         2: ("INTERVAL_MATCH",), 3: "NOT_EVALUATED"})
        with self.assertRaises(ValueError):
            check.verify(self.out, leaves=[1, 1])
        with self.assertRaises(check.CheckError):
            check.verify(self.out, leaves=[4])

    def test_last_call_split(self):
        axes = iter((1, 0))
        s = cover.run(self.p, lambda b: cover.SPLIT(next(axes)), out=self.out)
        self.assertEqual((s.calls, s.total.leaves, s.undecided.volume), (2, 3, 4))
        r = check.verify(self.out, leaves=[0, 1, 2])
        self.assertEqual(tuple(r.replay.values()), ("NOT_EVALUATED",)*3)
        self.assertEqual(s.claimed.leaves + s.excluded.leaves, 0)

    def test_state_and_interval_replay(self):
        s = cover.run(self.p, lambda b: cover.UNDECIDED("SIGN"), out=self.out)
        self.assertEqual((s.calls, s.undecided.leaves, s.excluded.leaves), (1, 1, 0))
        result = check.verify(self.out, leaves=[0])
        self.assertEqual(result.replay[0], ("INTERVAL_MATCH",)*9 + ("STATE_MATCH",)*5)
        self.assertIn(b'"EMPTY","DIV_ZERO","SQRT_DOMAIN","EMPTY","SQRT_DOMAIN"',
                      self.data.read_bytes())
        self.rewrite(lambda data: data.replace(b'"EMPTY"', b'"DIV_ZERO"', 1))
        with self.assertRaisesRegex(check.CheckError, "observed mismatch"):
            check.verify(self.out, leaves=[0])

    def test_json_duplicate_key(self):
        self.corrupt(b'"calls":1', b'"calls":1,"ca\\u006cls":1', "duplicate key")

    def test_json_negative_zero(self):
        self.corrupt(b'[0,0]', b'[0,-0]', "negative integer")

    def test_json_exponent(self):
        self.corrupt(b'"calls":1', b'"calls":1e0', "exponent")

    def test_json_nonfinite(self):
        self.corrupt(b'"budget":6', b'"budget":NaN', "nonfinite")

    def test_json_unpaired_surrogate(self):
        self.corrupt(b'"name":"', b'"name":"\\ud800', "unpaired surrogate")

    def test_strict_fields(self):
        self.sample()
        original, claims = self.data.read_bytes(), self.claims.read_bytes()
        for old, new in [(b'"calls":1', b'"calls":true'), (b'"calls":1', b'"calls":1.0'),
                         (b'"budget":6', b'"budget":Infinity'), (b'"axis",0', b'"axis",false'),
                         (b'"limits":', b'"other":'), (b'"budget":6', b'"budget":6,"foo":0'),
                         (b'"0","1"', b'0,"1"'), (b'"1/2"', b'"2/4"'),
                         (b'"X_BAND","calls"', b'"X_OTHER","calls"'),
                         (b'"type":"leaf"', b'"type":"other"'),
                         (b'\n', b'\r\n'), (b'\n', b' {}\n'), (b'\n', b'\n\n'),
                         (b'{"type"', b'\xef\xbb\xbf{"type"')]:
            with self.subTest(new=new):
                self.data.write_bytes(original)
                self.claims.write_bytes(claims)
                self.rewrite(lambda raw: raw.replace(old, new, 1))
                with self.assertRaisesRegex(check.CheckError, "ledger.jsonl line"):
                    check.verify(self.out)

    def test_raw_hash_and_whitespace(self):
        self.sample()
        self.rewrite(lambda raw: raw.replace(b'{"type"', b' \t{ "type"'))
        self.assertEqual(check.verify(self.out).summary.ledger_sha256,
                         sha256(self.data.read_bytes()).hexdigest())
        self.rewrite(lambda raw: raw[:-1])
        with self.assertRaisesRegex(check.CheckError, "LF-terminated"):
            check.verify(self.out)

    def test_missing_leaf(self):
        self.sample()
        self.rewrite(lambda raw: b"".join(raw.splitlines(keepends=True)[:-1]))
        with self.assertRaisesRegex(check.CheckError, "incomplete tiling"):
            check.verify(self.out)

    def test_equal_volume_duplicate(self):
        self.sample()
        self.rewrite(lambda raw: raw.replace(raw.splitlines()[4], raw.splitlines()[3]))
        with self.assertRaisesRegex(check.CheckError, "duplicated"):
            check.verify(self.out)

    def test_budget_order(self):
        self.corrupt(b'"budget":6', b'"budget":7', "budget and calls")

    def test_split_after_budget(self):
        self.corrupt(b'"budget":6', b'"budget":4', "split after budget")

    def test_replay_mismatch(self):
        self.sample()
        self.rewrite(lambda raw: raw.replace(b'["1/8","3/8"]', b'["1/8","1/2"]'))
        self.assertEqual(check.verify(self.out).replay, {})
        with self.assertRaisesRegex(check.CheckError, "leaf 1.*observed mismatch"):
            check.verify(self.out, leaves=[1])

    def test_backend_mismatch(self):
        self.sample()
        other = "stdlib" if self.backend == "arb" else "arb"
        for leaves in ([], [0]):
            with self.assertRaisesRegex(check.CheckError, "backend differs"):
                check.verify(self.out, leaves=leaves, backend=other)

    def test_version_mismatch(self):
        self.sample()
        if self.backend == "arb":
            self.rewrite(lambda raw: raw.replace(b'"flint_version":"', b'"flint_version":"bad'))
            self.assertEqual(check.verify(self.out).replay, {})
            with self.assertRaisesRegex(check.CheckError, "version mismatch"):
                check.verify(self.out, leaves=[0])
        else:
            self.rewrite(lambda raw: raw.replace(b'"flint_version":null', b'"flint_version":"null"'))
            with self.assertRaisesRegex(check.CheckError, "null FLINT"):
                check.verify(self.out)

    def test_summary_tamper(self):
        self.sample()
        self.claims.write_bytes(self.claims.read_bytes().replace(b"claimed | 2", b"claimed | 1"))
        with self.assertRaisesRegex(check.CheckError, "CLAIMS.md"):
            check.verify(self.out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("auto", "stdlib", "arb"), default="auto")
    args = parser.parse_args()
    try:
        Tests.backend = select(args.backend)
    except ValueError as exc:
        parser.error(str(exc))
    print("BACKEND", Tests.backend)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Tests)
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
    failures = len(result.failures) + len(result.errors) + len(result.unexpectedSuccesses)
    print("FAILURES", failures)
    return int(not result.wasSuccessful())


if __name__ == "__main__":
    raise SystemExit(main())
