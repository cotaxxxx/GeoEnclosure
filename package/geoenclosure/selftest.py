"""Run with python -m geoenclosure.selftest [--backend arb|stdlib|auto]."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
import io
import json.scanner
from numbers import Integral
from operator import index
import os
from pathlib import Path
import pickle
import re
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings

from . import (__version__, _wire, box, check, cover, enclose as en, expr, krawczyk as k,
               ledger, matrix, poly, roots1d)
from ._core import qtype, select
from .read import Sign, sign


# A virtual Integral whose products wrap, without a numerical dependency.
@Integral.register
class _Int64:
    bits = 64
    denominator = 1

    def __init__(self, value):
        half = 1 << (self.bits - 1)
        self.value = (value + half) % (2 * half) - half

    @property
    def numerator(self):
        return self

    def __index__(self):
        return self.value

    def __mul__(self, other):
        return type(self)(self.value * index(other))

    __rmul__ = __mul__

    def __floordiv__(self, other):
        return type(self)(self.value // index(other))

    def __lt__(self, other):
        return self.value < index(other)


class _Int8(_Int64):
    bits = 8


if sys.version_info < (3, 11):
    # 3.10 pickles Fraction as text. Exercise the component-based state that
    # a 3.11+ writer can send to a 3.10 reader, without losing the test type.
    class _SavedFraction(Fraction):
        def __reduce__(self):
            return Fraction, (self.numerator, self.denominator)
else:
    _SavedFraction = Fraction


def _legacy(cls, **state):
    """Simulate old objects whose fields bypassed current construction checks."""
    obj = object.__new__(cls)
    for name, value in state.items():
        object.__setattr__(obj, name, value)
    return obj


def _round_trip(value):
    # Only trusted, in-memory fixtures generated here. Never read a pickle file.
    return pickle.loads(pickle.dumps(value))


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


def _angles(backend, precision):
    x, zero, large = ["axis", 0], ["q", "0"], ["q", "2048"]
    other = ["range", "3", "4"]
    bad_sin = ["sin", large]
    bad_cos = ["cos", ["neg", large]]
    log_error = ["logp", zero]
    probes = [["sin", x], ["cos", other], ["atan", x], ["cos", x], ["sin", other],
              ["sin", ["neg", x]], ["cos", ["range", "-1", "1"]], ["atan", large],
              ["atan", ["sin", x]], ["sin", zero], ["cos", zero], ["atan", zero],
              bad_sin, bad_cos, ["atan", bad_cos], ["cos", ["exp", large]],
              ["add", bad_sin, log_error], ["add", log_error, bad_cos]]
    return ledger.Header(
        problem=ledger.Problem("Angles in radians", ["x"],
                               "sin(x), cos(x), atan(x), extrema, compositions and range errors.",
                               probes),
        domain=box.Box([(1, 2)], backend=backend),
        claim="Enclose the three functions and distinguish invalid inputs from intervals.",
        excluded="なし",
        conventions=ledger.Conventions("Both endpoints and all interior extrema included.",
                                       "Propagate the first probe state from left to right."),
        budget=1, limits="なし", precision_bits=precision)

_REGISTERED = {
    # SHA-256 of each line (with its LF) of prereg/v110_selftests.jsonl, Arb first.
    # The file is prereg/v032_selftests.jsonl with only package_version changed.
    "arb": ("13f474e85735c6681e82898c0ae74d9e36820ae1f69d3adc859606628ed2ece7",
            "9cb0a89ed841ad5391767ef8785dc030f86e06021050f51bed531eb779360c7c",
            "6d0681ce6a9568935b27a2ae4ab1e8b985a7a6ba81338cd0651a1a6080852c7d",
            "8c678c915930aa3880097eca7ff9a493e4e5fca43a0202b22ee66da150fc14a5",
            "91590c83fec9d04128810eded17d8d176718ee294b9d59dc5dd1d4d2e31cd0fa"),
    "stdlib": ("4c86c23053ff716d82570e5527cefba3b15c7217e9870da6bed4032079e93b79",
               "90dd3c46120c5ee6fa33abf168851e61eca105daf5e0ea24a96631e2ff125412",
               "2e7fbc29dc3f6d98a341af3b5e1b134c75819f6a26f3625a680c5d676cc15d8e",
               "e4696680bea028bfa4b46a4af4fa6dd32b5e716861c1aea06c9c3f39867e3fa4",
               "c89dbd9affa1616e299fdbed41ff21a5e93938755b75163ad6a39fad600c97f8"),
}

_REGISTERED_032 = {
    # The ten pinned 0.3.2 header digests (prereg/v032_selftests.jsonl). Each
    # current header must equal its 0.3.2 counterpart apart from package_version.
    "arb": ("7f2c06c631ac45c5f18217b848c99f61b06213c48f59d7ef6e5dee89f86c8b9c",
            "405452914775acedd7ca908719fc294281957bbf7aa7c28f1cd2a95fda921136",
            "1a46c23ca7e8c1b700416f7f8c369385015df9da2a74206fa8733755caaded2f",
            "9984c0d5e291cf2f89e9788abbea15991ceefaba34f305935a4f12f5e77b76b0",
            "31686eaa49a3bf76f4ce9370645a9cdd220066ea59ea208ed2b68c3f3d778528"),
    "stdlib": ("ddac69dc99af82a8dc2f07c951862057f70c683a769da563da0ad337d374c444",
               "541232094790508a2f2cb38af0d3656c3c92d48765af42c328a67e46970cdc20",
               "2cee72afcfc224e7d20551e8050079438f2ef78b9c121fac6cee967a561bff3c",
               "62822e0d3d5b6f67f23275c82adc56c5d8c2469329c5c830e831ad1387e18ce0",
               "6ac41ac2c5650ada531ed80bd43c6dc19c0426eb10e447d72a6dde437378894e"),
}

_CURRENT = f'"{__version__}"'.encode()


def _as_032(data):
    """Ledger digests are pinned to the 0.3.2 bytes. A current ledger may differ only
    in the package_version field of its first line, so map that field back before
    comparing digests. No other byte changes."""
    old, new = b'"package_version":' + _CURRENT, b'"package_version":"0.3.2"'
    header, sep, body = data.partition(b"\n")
    if header.count(old) != 1:
        raise AssertionError("expected one package_version field in the first line")
    return header.replace(old, new, 1) + sep + body


# Complete §8 ledgers in package order (0.1.0, 0.2.0, 0.3.0, 0.3.1, 0.3.2).
# Digests of the current ledgers use _as_032.
_EXAMPLE_SHA = {
    "arb": ("15dbf4e79d18ab7188799d258e6d4a3eb10ba6e5adf6b4d20ecf4d0d6c5140e5",
            "1957d002a21f035ac1235536529b439777655edfa3f6f3b08b170db33f9aab07",
            "93c9ce5e0a123cf85185873d1db556440ef0cfeac4955d3daa980dcbca01ded3",
            "1d489abd357e146db94f6a3d9c2cafb250608f8177f1c311d96ab29ac9340b41",
            "cf68da97b1bd4d32691b5064940ab5ce2420604f2d8dda3d41e54981f9f2c52c"),
    "stdlib": ("8f22229c256e72475b633cbb6113fac52807f2ba7dab40526b7eb8a13dca1461",
               "7cabed49037eca614688dadf5e3c53bd22e4f96075651e44276d651d10ba07f8",
               "c32b7550674599607952023abdad01442daac2a960ca8cc532c4ac55e080e07a",
               "f08523991a5e3cabb1a470fd8c36e60b70b4158eaf3a089b5eef3eb4532230b9",
               "09613510797ce01a1c8b723866fc0a2abce118f140cbc0602eb68c89863ad488"),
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
        self.angles = tuple(_angles(self.backend, p) for p in (4, 32))
        self.Q = qtype(self.backend)
        # Reproducible fixtures are pinned to the §8 wheel. Other FLINT builds
        # have their own version strings and cannot claim its byte-level result.
        self.reference = self.h.flint_version in (None, "3.6.0")
        if self.reference:
            fixtures = (self.h, self.p, self.e, *self.angles)
            for h, digest, old in zip(fixtures, _REGISTERED[self.backend],
                                      _REGISTERED_032[self.backend], strict=True):
                self.assertEqual(sha256(ledger.header_bytes(h)).hexdigest(), digest)
                self.assertEqual(sha256(_as_032(ledger.header_bytes(h))).hexdigest(), old)
        context = en.precision(128, backend=self.backend)
        context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        # Format 0.3 ledgers have no rules; cover.run says so once per run (fix log 2).
        quiet = warnings.catch_warnings()
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)
        warnings.simplefilter("ignore", cover.LedgerWarning)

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

    def test_fixed_width_fraction(self):
        n = 2**32
        q = Fraction(_Int64(n), 1)
        small = Fraction(1, _Int64(n))
        self.assertEqual(index(q.numerator * q.numerator), 0)
        with en.precision(backend="stdlib"):
            expected = (Fraction(2**64),) * 2
            self.assertEqual(en.sq(en.point(q)).bounds(), expected)
            direct = en.Interval(q, q, "stdlib")
            self.assertEqual(en.sq(direct).bounds(), expected)
            J = en.Interval(small, small, "stdlib")
            big = box.Box([(small, q)])
            totals = ledger.Totals(1, small, q, small)
            tiling = box.Tiling(1, 0, q)
            result = k.KResult(k.KStatus.UNKNOWN, (direct,), small)
            for value in (*direct.bounds(), *J.bounds(), *big.bounds[0], tiling.volume,
                          totals.leaf_fraction, totals.volume, totals.volume_fraction,
                          result.q_upper):
                self.assertIs(type(value.numerator), int)
                self.assertIs(type(value.denominator), int)
            self.assertEqual(big.volume(), Fraction(n*n - 1, n))
            domain = box.Box([(-1, 1)])

            def F(z):
                return (z[0] / en.point(n) + en.point(n),)

            for C, center in (([[q]], None), (None, [Fraction(_Int64(0))])):
                result = k.test(domain, F, lambda x: ((J,),), C=C, center=center)
                self.assertEqual(result.status, k.KStatus.NO_ROOT)
                self.assertEqual(result.image[0].bounds(), (-n*n, -n*n))
                self.assertEqual(result.q_upper, 0)

    def test_pickle_interval_and_box(self):
        # Use importable class names even when runpy runs this file as __main__.
        from .selftest import _Int8, _Int64

        with en.precision(backend="stdlib"):
            for integer, n in ((_Int64, 16), (_Int8, 16), (_Int64, 2**32)):
                with self.subTest(bits=integer.bits, n=n):
                    q = _SavedFraction(integer(n), 1)
                    self.assertIs(type(_round_trip(q).numerator), integer)
                    x = _legacy(en.Interval, lo=q, hi=q, backend="stdlib")
                    sides = ((Fraction(0), q),) * 2
                    b = _legacy(box.Box, bounds=sides, backend="stdlib")
                    x, b = _round_trip((x, b))
                    for value in (*x.bounds(), b.bounds[0][1], b.bounds[1][1]):
                        self.assertIs(type(value.numerator), int)
                        self.assertIs(type(value.denominator), int)
                    self.assertEqual((x*x).bounds(), (n*n, n*n))
                    self.assertEqual(b.volume(), n*n)
                    # F(t) = t/n + n. The default center is zero, hence F(0) = x.
                    def at_center(z):
                        self.assertEqual(z[0].bounds(), (0, 0))
                        return (x,)

                    domain = box.Box([(-1, 1)])
                    result = k.test(domain, at_center, lambda z: ((en.point(Fraction(1, n)),),),
                                    C=[[n]])
                    self.assertEqual(result.status, k.KStatus.NO_ROOT)
                    self.assertEqual(result.image[0].bounds(), (-n*n, -n*n))

    def test_pickle_result_records(self):
        from .selftest import _Int64

        q = _SavedFraction(_Int64(2**32), 1)
        small = _SavedFraction(1, _Int64(2**32))
        image = (_legacy(en.Interval, lo=small, hi=q, backend="stdlib"),)
        result = _legacy(k.KResult, status=k.KStatus.UNKNOWN, image=image, q_upper=small)
        tiling = _legacy(box.Tiling, leaves=1, splits=0, volume=q)
        totals = _legacy(ledger.Totals, leaves=1, leaf_fraction=small, volume=q,
                         volume_fraction=small)
        result, tiling, totals = _round_trip((result, tiling, totals))
        for value in (*result.image[0].bounds(), result.q_upper, tiling.volume,
                      totals.leaf_fraction, totals.volume, totals.volume_fraction):
            self.assertIs(type(value.numerator), int)
            self.assertIs(type(value.denominator), int)
        self.assertEqual(tiling.volume * totals.volume, 2**64)
        self.assertEqual(result.q_upper * totals.volume_fraction, Fraction(1, 2**64))
        unknown = k.KResult(k.KStatus.UNKNOWN, None, None)
        self.assertEqual(_round_trip(unknown), unknown)

    def test_pickle_revalidates_bounds(self):
        with self.assertRaisesRegex(ValueError, "reversed interval"):
            _round_trip(_legacy(en.Interval, lo=Fraction(1), hi=Fraction(0), backend="stdlib"))
        with self.assertRaisesRegex(ValueError, "positive widths"):
            _round_trip(_legacy(box.Box, bounds=((1, 1),), backend="stdlib"))
        with self.assertRaises(TypeError):
            _round_trip(_legacy(en.Interval, lo=0.5, hi=Fraction(1), backend="stdlib"))

    def test_non_integral_fraction(self):
        class BadNumerator(Fraction):
            numerator = 1.0

        class BadDenominator(Fraction):
            denominator = 1.0

        with en.precision(backend="stdlib"):
            for q in (BadNumerator(1), BadDenominator(1)):
                with self.assertRaises(TypeError):
                    en.point(q)
                with self.assertRaises(TypeError):
                    en.Interval(Fraction(0), q, "stdlib")
                with self.assertRaises(TypeError):
                    box.Box([(0, q)])
                for option in (dict(C=[[q]]), dict(center=[q])):
                    with self.assertRaises(TypeError):
                        k.test(box.Box([(0, 2)]), self.fail, self.fail, **option)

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
                "arb": "f1f4f91c909e11dc830affc54ac1d5c827924b6f253403c0e9f02906c65df084",
                "stdlib": "ef73beb278a38756a35344a964f1518270083b76f83fd07e1a41012c3c520928",
            }
            self.assertEqual(sha256(_as_032(self.data.read_bytes())).hexdigest(), digest[self.backend])
        self.assertEqual(s.ledger_sha256, sha256(self.data.read_bytes()).hexdigest())
        r = check.verify(self.out, leaves=[0])
        self.assertEqual(r.replay[0], ("INTERVAL_MATCH",)*6 + ("STATE_MATCH",)*6)
        self.assertIn(b'["1","1"],["0","0"],"EXP_RANGE","LOG_DOMAIN","EXP_RANGE",'
                      b'"LOG_DOMAIN","EXP_RANGE","LOG_DOMAIN"', self.data.read_bytes())
        self.rewrite(lambda raw: raw.replace(b'"LOG_DOMAIN"', b'"EXP_RANGE"', 1))
        with self.assertRaisesRegex(check.CheckError, "probe 7 observed mismatch"):
            check.verify(self.out, leaves=[0])

    def downgrade(self, minor):
        self.rewrite(lambda raw: raw.replace(b'geoenclosure/0.3', f'geoenclosure/0.{minor}'.encode(), 1)
                     .replace(_CURRENT, f'"0.{minor}.0"'.encode(), 1))
        self.claims.write_bytes(self.claims.read_bytes().replace(
            b'# GeoEnclosure 0.3', f'# GeoEnclosure 0.{minor}'.encode(), 1))

    def legacy_sample(self):
        self.sample()
        self.downgrade(1)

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

    def test_angle_exact(self):
        for f, expected in ((en.sin, 0), (en.cos, 1), (en.atan, 0)):
            self.assertEqual(f(en.point(0)).bounds(), (expected, expected))
            with self.assertRaises(TypeError):
                f(0)

    def test_angle_monotone(self):
        for f, a, b, increasing in ((en.sin, -1, 1, True), (en.sin, 2, 4, False),
                                    (en.cos, -3, -1, True), (en.cos, 0, 3, False),
                                    (en.atan, -7, 11, True), (en.atan, 1, 2**4096, True)):
            left, right = f(en.point(a)), f(en.point(b))
            if not increasing:
                left, right = right, left
            self.assertLess(left.hi, right.lo)
            self.assertEqual(f(en.interval(a, b)), en.hull(left, right))

    def test_angle_extrema(self):
        for f, a, b, peak in ((en.sin, 1, 2, True), (en.sin, -2, -1, False),
                              (en.sin, -5, -4, True), (en.sin, 4, 5, False),
                              (en.cos, 3, 4, False), (en.cos, -4, -3, False),
                              (en.cos, -7, -6, True), (en.cos, 6, 7, True),
                              (en.cos, -1, 1, True)):
            lo, hi = en.hull(f(en.point(a)), f(en.point(b))).bounds()
            self.assertTrue(-1 < lo <= hi < 1)
            self.assertEqual(f(en.interval(a, b)).bounds(), (lo, 1) if peak else (-1, hi))
        for a, b in ((-1, 0), (0, 1)):
            self.assertEqual(en.cos(en.interval(a, b)).hi, 1)
        for f in (en.sin, en.cos):
            self.assertEqual(f(en.interval(-1024, 1024)).bounds(), (-1, 1))

    def test_angle_endpoint_rounding(self):
        # At low precision the upper endpoint image can exceed one on Arb.
        # Replace it by exactly one only when a maximum lies in the interval.
        with en.precision(4, backend=self.backend):
            right = en.sin(en.point("3/2"))
            left = en.sin(en.point(1))
            short = en.sin(en.interval(1, "3/2"))
            self.assertEqual(short, en.hull(left, right))
            if self.reference:
                expected = ((self.Q(11, 16), self.Q(9, 8)) if self.backend == "arb"
                            else (self.Q(13, 16), 1))
                self.assertEqual(short.bounds(), expected)
            self.assertEqual(en.sin(en.interval("3/2", "7/4")).hi, 1)
            self.assertEqual(en.sin(en.interval("-7/4", "-3/2")).lo, -1)

    def test_angle_near_critical_points(self):
        # floor(2**256 * t), t = pi/2 or pi. At 640 bits even endpoint
        # images just to either side are strictly separated from the extremum.
        step = self.Q(1, 2**256)
        with en.precision(640, backend=self.backend):
            for f, k in (
                (en.sin, 181885788445883162140117471388864931326696688664196214979386075558969447233092),
                (en.cos, 363771576891766324280234942777729862653393377328392429958772151117938894466185),
            ):
                for direction in (1, -1):
                    a = (k if direction == 1 else -k - 1) * step
                    b = a + step
                    peak = f == en.sin and direction == 1
                    for u, v in ((a - step, a), (b, b + step)):
                        lo, hi = f(en.interval(u, v)).bounds()
                        self.assertTrue(-1 < lo <= hi < 1)
                    lo, hi = f(en.interval(a, b)).bounds()
                    self.assertEqual(hi if peak else lo, 1 if peak else -1)

    def test_angle_grid(self):
        h = self.Q(1, 2**128)
        for q in (h, self.Q(1, 2**500)):
            for f in (en.sin, en.atan):
                value = f(en.point(q))
                self.assertEqual(f(en.point(-q)), -value)
                if self.backend == "stdlib":
                    self.assertEqual(value.bounds(), (0, h))
                else:
                    self.assertTrue(0 < value.lo <= value.hi)
            value = en.cos(en.point(q))
            self.assertEqual(en.cos(en.point(-q)), value)
            if self.backend == "stdlib":
                self.assertEqual(value.bounds(), (1 - h, 1))
            else:
                self.assertTrue(value.lo <= 1 <= value.hi)

    def test_angle_limits(self):
        for f in (en.sin, en.cos):
            for v in (-1024, 1024):
                lo, hi = f(en.point(v)).bounds()
                self.assertTrue(-1 < lo < hi < 1)
            for x in (en.interval(-1025, 0), en.interval(0, 1025),
                      en.point(self.Q(2049, 2)), en.point(self.Q(-2049, 2))):
                with self.assertRaises(ValueError):
                    f(x)
                self.assertTrue(-2 < en.atan(x).lo <= en.atan(x).hi < 2)

    def test_angle_replay(self):
        digests = {
            "arb": ("69275bf9176de62991dfab81c91ad29902c085bf9198cef4d8e61d1d96ca3e4f",
                    "4e17c0a30464d0c048dfb2857c90d4b70fcc8b376b70fa325237391aada7a8c4"),
            "stdlib": ("2c16ca8db5fbcddcd01bc80fad7798dcec80c32955cb3009d9765c6e5f36ff57",
                       "f0766b92a9d608c21573ed17e68909cd1b58b2ee81ea54fc6c9bc8c18557ff1b"),
        }
        parent = self.out.parent
        for h, digest in zip(self.angles, digests[self.backend], strict=True):
            self.out = parent / str(h.precision_bits)
            self.data, self.claims = self.out / "ledger.jsonl", self.out / "CLAIMS.md"
            s = cover.run(h, lambda b: cover.UNDECIDED("SIGN"), out=self.out)
            if self.reference:
                self.assertEqual(sha256(_as_032(self.data.read_bytes())).hexdigest(), digest)
            self.assertEqual(s.ledger_sha256, sha256(self.data.read_bytes()).hexdigest())
            r = check.verify(self.out, leaves=[0])
            self.assertEqual(r.replay[0], ("INTERVAL_MATCH",)*12 + ("STATE_MATCH",)*6)
            self.assertIn(b'"TRIG_RANGE","TRIG_RANGE","TRIG_RANGE","EXP_RANGE",'
                          b'"TRIG_RANGE","LOG_DOMAIN"', self.data.read_bytes())
            self.rewrite(lambda raw: raw.replace(b'"TRIG_RANGE"', b'"EXP_RANGE"', 1))
            with self.assertRaisesRegex(check.CheckError, "probe 12 observed mismatch"):
                check.verify(self.out, leaves=[0])

    def test_angle_grammar(self):
        x = ["axis", 0]
        for op in ("sin", "cos", "atan"):
            for node in ([op], [op, x, x], ["tan", x]):
                with self.assertRaises(ValueError):
                    replace(self.h.problem, probes=[x, node])

    def test_angle_reject_legacy(self):
        self.sample()
        data, claims = self.data.read_bytes(), self.claims.read_bytes()
        for minor in (1, 2):
            self.data.write_bytes(data)
            self.claims.write_bytes(claims)
            self.downgrade(minor)
            old_data, old_claims = self.data.read_bytes(), self.claims.read_bytes()
            cases = [(b'["-3/8","1/8"]', b'"TRIG_RANGE"', "unknown observed state"),
                     (f'"0.{minor}.0"'.encode(), b'"0.3.0"', "wrong package_version")]
            for op in ("sin", "cos", "atan"):
                # An error in the left operand must not mask illegality on the right.
                nested = f'["add",["div",["q","1"],["q","0"]],["{op}",["axis",0]]]'
                cases.append((b'["axis",0]', nested.encode(), op + " is invalid"))
            for old, new, error in cases:
                with self.subTest(minor=minor, new=new):
                    self.data.write_bytes(old_data)
                    self.claims.write_bytes(old_claims)
                    self.rewrite(lambda raw: raw.replace(old, new, 1))
                    with self.assertRaisesRegex(check.CheckError, error):
                        check.verify(self.out)

    def test_v02_replay(self):
        self.sample()
        self.downgrade(2)
        r = check.verify(self.out, leaves=range(4), backend=self.backend)
        if self.reference:
            self.assertEqual(r.summary.ledger_sha256, _EXAMPLE_SHA[self.backend][1])
        self.assertEqual(r.replay, {0: ("INTERVAL_MATCH",), 1: ("INTERVAL_MATCH",),
                                    2: ("INTERVAL_MATCH",), 3: "NOT_EVALUATED"})
        self.claims.write_bytes(self.claims.read_bytes().replace(
            b'# GeoEnclosure 0.2', b'# GeoEnclosure 0.3', 1))
        with self.assertRaisesRegex(check.CheckError, "CLAIMS.md"):
            check.verify(self.out)

    def test_v030_replay(self):
        self.sample()
        self.downgrade(3)
        report = check.verify(self.out, leaves=range(4))
        self.assertEqual(report.replay[0], ("INTERVAL_MATCH",))
        if self.reference:
            self.assertEqual(report.summary.ledger_sha256, _EXAMPLE_SHA[self.backend][2])
        self.rewrite(lambda raw: raw.replace(b'"0.3.0"', b'"0.3.3"', 1))
        with self.assertRaisesRegex(check.CheckError, "wrong package_version"):
            check.verify(self.out)

    def test_v031_replay(self):
        self.sample()
        self.rewrite(lambda raw: raw.replace(_CURRENT, b'"0.3.1"', 1))
        report = check.verify(self.out, leaves=range(4))
        self.assertEqual(report.replay, {0: ("INTERVAL_MATCH",), 1: ("INTERVAL_MATCH",),
                                         2: ("INTERVAL_MATCH",), 3: "NOT_EVALUATED"})
        if self.reference:
            self.assertEqual(report.summary.ledger_sha256, _EXAMPLE_SHA[self.backend][3])

    def test_v032_replay(self):
        # 0.4.0 keeps reading 0.3.2 ledgers; their bytes are the pinned §8 ledger.
        self.sample()
        self.rewrite(lambda raw: raw.replace(_CURRENT, b'"0.3.2"', 1))
        report = check.verify(self.out, leaves=range(4))
        self.assertEqual(report.replay, {0: ("INTERVAL_MATCH",), 1: ("INTERVAL_MATCH",),
                                         2: ("INTERVAL_MATCH",), 3: "NOT_EVALUATED"})
        if self.reference:
            self.assertEqual(report.summary.ledger_sha256, _EXAMPLE_SHA[self.backend][4])
        self.rewrite(lambda raw: raw.replace(b'"0.3.2"', b'"0.3.9"', 1))
        with self.assertRaisesRegex(check.CheckError, "wrong package_version"):
            check.verify(self.out)

    def test_interval_midpoint(self):
        for x, m in ((en.interval("1/4", "3/4"), self.Q(1, 2)), (en.point("3/8"), self.Q(3, 8)),
                     (en.interval(-2, 3), self.Q(1, 2))):
            self.assertEqual(x.midpoint(), m)
            self.assertIsInstance(x.midpoint(), self.Q)
        lo, hi = en.interval("1/3", "1/2").bounds()
        self.assertEqual(en.interval("1/3", "1/2").midpoint(), (lo + hi) / 2)

    def test_powi(self):
        x = en.interval(-2, 3)
        self.assertEqual(en.powi(x, 0).bounds(), (1, 1))
        self.assertEqual(en.powi(x, 1).bounds(), (-2, 3))
        self.assertEqual(en.powi(x, 2).bounds(), (0, 9))
        self.assertEqual(en.powi(x, 3).bounds(), (-8, 27))
        self.assertEqual(en.powi(en.interval(-3, -2), 2).bounds(), (4, 9))
        self.assertEqual(en.powi(en.interval(-3, -2), 3).bounds(), (-27, -8))
        lo, hi = en.powi(en.point("1/3"), 5).bounds()
        self.assertTrue(lo <= self.Q(1, 243) <= hi)
        lo, hi = en.powi(en.point("-1/3"), 3).bounds()
        self.assertTrue(lo <= self.Q(-1, 27) <= hi < 0)
        for bad in (-1, en.POWI_MAX + 1, 10**12):
            with self.assertRaises(ValueError):
                en.powi(x, bad)
        self.assertEqual(en.powi(en.point(-1), en.POWI_MAX).bounds(), (1, 1))
        for bad in (True, 2.0):
            with self.assertRaises(TypeError):
                en.powi(x, bad)
        with self.assertRaises(TypeError):
            en.powi(3, 2)

    def test_horner(self):
        self.assertEqual(en.horner([1, -3, 0, 1], en.interval(0, 2)).bounds(), (-5, 3))
        self.assertEqual(en.horner(["1/2"], en.interval(0, 2)).bounds(),
                         (self.Q(1, 2), self.Q(1, 2)))
        self.assertEqual(en.horner([en.point(1), en.interval(-1, 1)], en.interval(2, 3)).bounds(),
                         (-2, 4))
        lo, hi = en.horner(["2/9", -1, 1], en.point("1/3")).bounds()
        self.assertTrue(lo <= 0 <= hi)
        with self.assertRaises(ValueError):
            en.horner([], en.point(1))
        for bad in ([0.5], [True], "12"):
            with self.assertRaises(TypeError):
                en.horner(bad, en.point(1))
        if self.backend == "arb":
            with en.precision(backend="stdlib"):
                other = en.interval(1, 2)
            for coefficients in ([other], [1, other]):
                with self.assertRaisesRegex(ValueError, "mixed backends"):
                    en.horner(coefficients, en.interval(0, 1))

    def test_roots1d_moving_root(self):
        # The root c moves across the split point 1/2. No single piece holds it;
        # the two open pieces beside 1/2 join into one window.
        Q = self.Q
        c = en.interval("499/1000", "501/1000")

        def dp(x):
            lo, hi = x.bounds()
            return en.interval(-1, 2) if hi - lo > Q(1, 4) else en.point(1)

        r = roots1d.isolate(0, 1, lambda x: x - c, dp, max_depth=6, max_evals=100)
        self.assertEqual(r, roots1d.Roots1D(
            True, (roots1d.RootWindow(Q(1, 4), Q(3, 4), Sign.POS),), None, 18))
        r = roots1d.isolate(0, 1, lambda x: x - c, dp, max_depth=6, max_evals=100, tighten=3)
        self.assertEqual(r.windows, (roots1d.RootWindow(Q(1, 4), Q(3, 4), Sign.POS),))

    def test_roots1d_counts_and_tighten(self):
        Q = self.Q
        p = lambda x: x - en.point("1/3")
        one = lambda x: en.point(1)
        r = roots1d.isolate(0, 1, p, one, max_depth=4, max_evals=100)
        self.assertEqual((r.complete, r.windows, r.reason, r.evals),
                         (True, (roots1d.RootWindow(Q(0), Q(1), Sign.POS),), None, 4))
        r = roots1d.isolate(0, 1, p, one, max_depth=4, max_evals=100, tighten=4)
        self.assertEqual((r.windows, r.evals),
                         ((roots1d.RootWindow(Q(5, 16), Q(3, 8), Sign.POS),), 8))
        r = roots1d.isolate(0, 1, p, one, max_depth=4, max_evals=6, tighten=4)
        self.assertEqual((r.complete, r.windows, r.evals),
                         (True, (roots1d.RootWindow(Q(1, 4), Q(1, 2), Sign.POS),), 6))
        two = roots1d.isolate(0, 1, lambda x: en.horner(["2/9", -1, 1], x),
                              lambda x: en.horner([-1, 2], x), max_depth=8, max_evals=1000)
        self.assertTrue(two.complete)
        (a, b), (c, d) = ((w.lo, w.hi) for w in two.windows)
        self.assertEqual([w.slope for w in two.windows], [Sign.NEG, Sign.POS])
        self.assertTrue(a < Q(1, 3) < b <= c < Q(2, 3) < d)
        # Tightening stops at a midpoint where p is exactly 0; the window stays valid.
        r = roots1d.isolate(0, 1, lambda x: x - en.point("1/2"), one, max_depth=4,
                            max_evals=100, tighten=3)
        self.assertEqual((r.complete, r.windows, r.evals),
                         (True, (roots1d.RootWindow(Q(0), Q(1), Sign.POS),), 5))
        none = roots1d.isolate("-1/2", "1/2", lambda x: x + en.point(1), one,
                               max_depth=4, max_evals=10)
        self.assertEqual((none.complete, none.windows, none.evals), (True, (), 1))

    def test_roots1d_incomplete(self):
        Q = self.Q
        one = lambda x: en.point(1)
        third = en.point("1/3")
        double = roots1d.isolate(0, 1, lambda x: en.sq(x - third),
                                 lambda x: en.point(2) * (x - third), max_depth=6, max_evals=1000)
        self.assertEqual((double.complete, double.windows, double.reason), (False, (), "DEPTH"))
        edge = roots1d.isolate(0, 1, lambda x: x, one, max_depth=4, max_evals=100)
        self.assertEqual((edge.complete, edge.windows, edge.reason), (False, (), "SIGN"))

        def mixed(x):
            lo, hi = x.bounds()
            if hi <= Q(1, 2):
                return en.point(1)
            return en.point(-1) if lo >= Q(1, 2) else en.interval(-1, 1)

        r = roots1d.isolate(0, 1, lambda x: en.interval(-1, 1), mixed, max_depth=3, max_evals=100)
        self.assertEqual((r.complete, r.reason), (False, "SIGN"))
        r = roots1d.isolate(0, 1, lambda x: en.horner(["2/9", -1, 1], x),
                            lambda x: en.horner([-1, 2], x), max_depth=8, max_evals=3)
        self.assertEqual((r.complete, r.windows, r.reason, r.evals), (False, (), "INNER_LIMIT", 3))
        zero = roots1d.isolate(0, 1, lambda x: en.point(0), lambda x: en.point(0),
                               max_depth=3, max_evals=100)
        self.assertEqual((zero.complete, zero.windows, zero.reason), (False, (), "DEPTH"))
        half = en.point("1/2")
        triple = roots1d.isolate(0, 1, lambda x: en.powi(x - half, 3),
                                 lambda x: en.point(3) * en.sq(x - half), max_depth=6, max_evals=1000)
        self.assertEqual((triple.complete, triple.windows, triple.reason), (False, (), "DEPTH"))
        top = roots1d.isolate(0, 1, lambda x: x - en.point(1), one, max_depth=3, max_evals=100)
        self.assertEqual((top.complete, top.windows, top.reason), (False, (), "SIGN"))
        flat = roots1d.isolate(0, 1, lambda x: en.horner(["2/9", -1, 1], x),
                               lambda x: en.horner([-1, 2], x), max_depth=0, max_evals=100)
        self.assertEqual((flat.complete, flat.reason, flat.evals), (False, "DEPTH", 2))
        c = en.interval("499/1000", "501/1000")

        def wide(x):
            lo, hi = x.bounds()
            return en.interval(-1, 2) if hi - lo > Q(1, 4) else en.point(1)

        # 16 evaluations reach the join; the join needs two more.
        r = roots1d.isolate(0, 1, lambda x: x - c, wide, max_depth=6, max_evals=17)
        self.assertEqual((r.complete, r.windows, r.reason, r.evals), (False, (), "INNER_LIMIT", 17))

    def test_roots1d_errors(self):
        p = lambda x: x - en.point("1/2")
        one = lambda x: en.point(1)
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            roots1d.isolate(0, 1, p, lambda x: en.point(-1), max_depth=2, max_evals=10)
        c = en.interval("499/1000", "501/1000")

        def wrong(x):
            lo, hi = x.bounds()
            return en.interval(-1, 2) if hi - lo > self.Q(1, 4) else en.point(-1)

        # The contradiction shows only when the two open pieces beside 1/2 are joined.
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            roots1d.isolate(0, 1, lambda x: x - c, wrong, max_depth=6, max_evals=100)
        for kwargs, error in (({"lo": 0.0}, TypeError), ({"lo": 1}, ValueError),
                              ({"max_depth": True}, TypeError), ({"max_evals": 0}, ValueError),
                              ({"tighten": -1}, ValueError), ({"p": lambda x: 0}, TypeError),
                              ({"dp": None}, ValueError)):
            args = {"lo": 0, "hi": 1, "p": p, "dp": one, "max_depth": 1, "max_evals": 5}
            args.update(kwargs)
            with self.subTest(kwargs=kwargs), self.assertRaises(error):
                roots1d.isolate(args.pop("lo"), args.pop("hi"), args.pop("p"), args.pop("dp"),
                                **args)

    def test_v02_exp_log(self):
        cover.run(self.e, lambda b: cover.UNDECIDED("SIGN"), out=self.out)
        self.downgrade(2)
        r = check.verify(self.out, leaves=[0])
        self.assertEqual(r.replay[0], ("INTERVAL_MATCH",)*6 + ("STATE_MATCH",)*6)
        if self.reference:
            digest = {
                "arb": "5ff8a2eb1baf32a752ec11f8a858b646f32581db3461fce150cbbb948357e722",
                "stdlib": "1b0a823fd07e7f8e8996fbe6ef6932170c733844018e674c3fb9b46b06026b80",
            }
            self.assertEqual(r.summary.ledger_sha256, digest[self.backend])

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

    def test_classifier_chdir(self):
        start = Path.cwd()
        root = self.out.parent.resolve()
        other = root / "other"
        (other / "result").mkdir(parents=True)

        def classify(tile):
            os.chdir(other)
            return _classify(tile)

        try:
            os.chdir(root)
            summary = cover.run(self.h, classify, out="result")
        finally:
            os.chdir(start)
        self.assertEqual(check.verify(self.out, leaves=range(4)).summary, summary)
        self.assertEqual(set(self.out.iterdir()), {self.data, self.claims})
        self.assertEqual(list((other / "result").iterdir()), [])

    def test_section_8(self):
        s = self.sample()
        if self.reference:
            self.assertEqual(sha256(_as_032(self.data.read_bytes())).hexdigest(),
                             _EXAMPLE_SHA[self.backend][4])
        self.assertEqual(s.ledger_sha256, sha256(self.data.read_bytes()).hexdigest())
        self.assertIn(b'"package_version":' + _CURRENT, self.data.read_bytes())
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

    def test_json_ascii_integer(self):
        # Newer scanners may reject this before calling parse_int.
        for lexeme in ("12８", "1٢", "01", "1" * 601 + "８"):
            with self.assertRaises(ValueError):
                _wire._integer(lexeme)
        self.assertEqual(_wire._integer("1" + "0" * 5000), 10**5000)
        self.sample()
        self.rewrite(lambda raw: raw.replace(b'"precision_bits":128',
                                             '"precision_bits":12８'.encode(), 1))
        with patch.object(json.scanner, "make_scanner", json.scanner.py_make_scanner):
            self.assertEqual(_wire.load_line(b'{"n":128}\n'), {"n": 128})
            with self.assertRaises(ValueError):
                _wire.load_line('{"n":12８}\n'.encode())
            for leaves in ((), range(4)):
                with self.assertRaisesRegex(check.CheckError, "ledger.jsonl line 1"):
                    check.verify(self.out, leaves=leaves)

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

    def test_verify_backend_type(self):
        for bad in (1, True, b"arb", []):
            with self.assertRaises(TypeError):
                check.verify(self.out, backend=bad)
        with self.assertRaises(ValueError):
            check.verify(self.out, backend="auto")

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

    # ---- 0.5.0 ----

    def test_messages_050(self):
        name = "fractions.Fraction" if self.backend == "stdlib" else "flint.fmpq"
        with self.assertRaisesRegex(TypeError, rf'expected {name}, .*got float\. Write {name}\(1, 4\)'):
            en.point(0.25)
        if self.backend == "arb":
            # A Fraction on arb names the type arb takes (found by the 0.5.0 counterexample search).
            with self.assertRaisesRegex(TypeError, "got Fraction. The arb backend takes flint.fmpq"):
                en.point(Fraction(1, 4))
        with self.assertRaisesRegex(TypeError, "got NoneType"):
            en.point(None)
        with self.assertRaisesRegex(ValueError, "accepts only 'DIAGNOSTIC_ONLY'"):
            replace(self.h, evidence_grade="CERTIFIED")

    def test_dyadic(self):
        Q = self.Q
        self.assertEqual(en.dyadic("1/3", 4, "down"), Q(5, 16))
        self.assertEqual(en.dyadic("1/3", 4, "up"), Q(3, 8))
        self.assertEqual(en.dyadic("-1/3", 4, "down"), Q(-3, 8))
        self.assertEqual(en.dyadic("-1/3", 4, "up"), Q(-5, 16))
        self.assertEqual(en.dyadic("3/8", 4, "down"), Q(3, 8))
        self.assertEqual(en.dyadic(7, 0, "up"), Q(7))
        self.assertIsInstance(en.dyadic("1/3", 4, "down"), Q)
        with self.assertRaises(ValueError):
            en.dyadic("1/3", 4, "nearest")

    def test_roots1d_detail(self):
        one = lambda x: en.point(1)
        r = roots1d.isolate(0, 1, lambda x: x - en.point("1/3"), one, max_depth=4, max_evals=100)
        self.assertIsNone(r.detail)
        edge = roots1d.isolate(0, 1, lambda x: x, one, max_depth=4, max_evals=100)
        self.assertEqual(edge.reason, "SIGN")
        self.assertIn("not strict at x = 0", edge.detail)
        third = en.point("1/3")
        double = roots1d.isolate(0, 1, lambda x: en.sq(x - third),
                                 lambda x: en.point(2) * (x - third), max_depth=6, max_evals=1000)
        self.assertEqual(double.reason, "DEPTH")
        self.assertIn("depth limit", double.detail)
        r = roots1d.isolate(0, 1, lambda x: en.horner(["2/9", -1, 1], x),
                            lambda x: en.horner([-1, 2], x), max_depth=8, max_evals=3)
        self.assertEqual((r.reason, r.detail), ("INNER_LIMIT", "max_evals = 3 reached"))

    def test_roots1d_shrink_and_clear_end(self):
        Q = self.Q
        c = en.interval("499/1000", "501/1000")
        p = lambda x: x - c
        window = roots1d.RootWindow(Q(1, 4), Q(3, 4), Sign.POS)
        w, evals = roots1d.shrink(window, p, times=10, max_evals=100)
        self.assertTrue(w.lo < Q(499, 1000) and Q(501, 1000) < w.hi and w.hi - w.lo < Q(1, 100))
        self.assertEqual((w.slope, evals), (Sign.POS, 20))
        self.assertEqual(sign(p(en.point(w.lo))), Sign.NEG)
        self.assertEqual(sign(p(en.point(w.hi))), Sign.POS)
        w, evals = roots1d.shrink(window, p, times=10, max_evals=3)
        self.assertEqual(evals, 3)
        self.assertEqual(sign(p(en.point(w.lo))), Sign.NEG)
        self.assertEqual(roots1d.clear_end(p, "1/2", "-1/64", max_steps=5),
                         (Q(31, 64), Sign.NEG, 2))
        self.assertEqual(roots1d.clear_end(p, "1/2", "-1/64", max_steps=1), (None, None, 1))
        with self.assertRaises(ValueError):
            roots1d.clear_end(p, "1/2", 0, max_steps=3)

    def test_poly(self):
        Q = self.Q
        self.assertEqual([d.bounds() for d in poly.derivative([1, 2, 3])], [(2, 2), (6, 6)])
        self.assertEqual([d.bounds() for d in poly.derivative([5])], [(0, 0)])
        x = en.interval("9/10", "11/10")
        p_lo, p_hi = en.horner([1, -2, 1], x).bounds()
        lo, hi = poly.enclose([1, -2, 1], x).bounds()
        self.assertTrue(p_lo <= lo <= 0 <= hi < p_hi)
        cubic = [0, 0, 1, -10]
        self.assertEqual(poly.near_zero(cubic, "1/20"), Sign.POS)
        self.assertIsNone(poly.near_zero(cubic, "1/5"))
        self.assertEqual(poly.near_zero([en.interval(0, "1/10"), 0, 1, -10], "1/20"), Sign.POS)
        self.assertIsNone(poly.near_zero([en.interval("-1/10", 0), 0, 1, -10], "1/20"))
        self.assertEqual(poly.near_zero([0, -1, 5], "1/10"), Sign.NEG)
        self.assertEqual(poly.tail([-100, 0, 1], 20), Sign.POS)
        self.assertIsNone(poly.tail([-100, 0, 1], 5))
        self.assertEqual(poly.tail([1, 0, en.interval(-3, -2)], 1), Sign.NEG)
        with self.assertRaises(ValueError):
            poly.tail([1, 1], 0)

    def _v4(self, rules=True):
        x, w = ["axis", 0], ["wit", 0]
        f = lambda u: ["sub", u, ["q", "3/8"]]
        probes = [f(x), f(["lo", w]), f(["hi", w]), ["mid", w],
                  ["powi", x, 3], ["horner", x, ["q", "1"], ["q", "-2"], ["q", "1"]]]
        r = "なし"
        if rules:
            r = [ledger.Rule("DECIDED", "roots=1", [(1, "NEG"), (2, "POS")]),
                 ledger.Rule("NO_SOLUTION", None, [(0, "POS")])]
        return ledger.Header(
            problem=ledger.Problem("一次式の零（証人つき）", ["x"], "F(x) = x - 3/8", probes,
                                   [ledger.Witness("root_window", "F の根を含む区間")], r),
            domain=box.Box([(0, 1)], backend=self.backend),
            claim="対象とする各区間で F の零の個数を数える。",
            excluded=[ledger.Exclusion("X_BAND", "3/4 <= x < 7/8", "比較の対象から帯を外す。")],
            conventions=ledger.Conventions("左閉右開、全体の右端だけ含む。", "なし"),
            budget=6, limits="なし", format=ledger.FORMAT4)

    @staticmethod
    def _classify_v4(tile):
        decision = _classify(tile)
        if decision.kind == "DECIDED":
            return cover.DECIDED("roots=1", witness=[tile.bounds[0]], note="根の窓は区画そのもの")
        if decision.kind == "NO_SOLUTION":
            return cover.no_solution(note="F は正")
        return decision

    def test_format_04(self):
        h = self._v4()
        summary = cover.run(h, self._classify_v4, out=self.out)
        self.assertEqual(summary.calls, 6)
        lines = self.data.read_bytes().decode().splitlines()
        head = json.loads(lines[0])
        self.assertEqual((head["format"], head["package_version"]), (ledger.FORMAT4, __version__))
        self.assertEqual(head["problem"]["rules"][0]["require"], [[1, "NEG"], [2, "POS"]])
        leaves = [json.loads(line) for line in lines[1:]]
        self.assertEqual(leaves[0]["witness"], [["0", "1/2"]])
        self.assertEqual(leaves[0]["note"], "根の窓は区画そのもの")
        self.assertEqual(leaves[1]["witness"], [None])
        self.assertEqual(leaves[1]["observed"][1:4], ["NO_WITNESS"] * 3)
        self.assertEqual(leaves[2]["witness"], [None])
        self.assertEqual((leaves[3]["witness"], leaves[3]["note"]), (None, None))
        self.assertTrue(self.claims.read_text(encoding="utf-8").startswith("# GeoEnclosure 0.4\n"))
        report = check.verify(self.out, leaves=range(4))
        self.assertEqual(report.ruled, 2)
        self.assertEqual(report.replay[0], ("INTERVAL_MATCH",) * 6)
        self.assertEqual(report.replay[1], ("INTERVAL_MATCH",) + ("STATE_MATCH",) * 3
                         + ("INTERVAL_MATCH",) * 2)
        self.assertEqual(report.replay[3], "NOT_EVALUATED")
        # ledger.evaluate gives the same values the ledger recorded.
        tile = box.Box([(0, "1/2")], backend=self.backend)
        values = ledger.evaluate(h, tile, [(0, "1/2")])
        self.assertEqual(tuple(tuple(map(str, v.bounds())) for v in values),
                         tuple(tuple(x) for x in leaves[0]["observed"]))
        self.assertEqual(values[3].bounds(), (self.Q(1, 4), self.Q(1, 4)))
        self.assertEqual(report.unruled, 0)
        # In format 0.3 no claim is covered by a rule: leaves 0 and 1 of §8.
        self.assertEqual(cover.run(self.h, _classify, out=self.out.parent / "v3").calls, 6)
        self.assertEqual(check.verify(self.out.parent / "v3").unruled, 2)

    def test_evaluate_uses_header_precision(self):
        # Outer review (2026-12-20, F-01): evaluate must use the header's precision,
        # not the active one, so that it returns what cover.run records.
        h = ledger.Header(problem=ledger.Problem("平方根", ["x"], "sqrt(x)", [["sqrtp", ["axis", 0]]]),
                          domain=box.Box([(0, 2)], backend=self.backend), claim="試験。",
                          excluded="なし", conventions=ledger.Conventions("閉区間。", "なし"),
                          budget=1, limits="なし", precision_bits=2)
        value = ledger.evaluate(h, h.domain)[0]
        cover.run(h, lambda b: cover.NO_SOLUTION, out=self.out)
        recorded = json.loads(self.data.read_text(encoding="utf-8").splitlines()[1])["observed"][0]
        self.assertEqual([str(v) for v in value.bounds()], recorded)

    def test_format_04_rules(self):
        cover.run(self._v4(), self._classify_v4, out=self.out)
        # A recorded observation that breaks a rule is rejected even without replay.
        self.rewrite(lambda raw: raw.replace(b'"observed":[["-3/8","1/8"],["-3/8","-3/8"]',
                                             b'"observed":[["-3/8","1/8"],["3/8","3/8"]', 1))
        with self.assertRaisesRegex(check.CheckError, "leaf 0.*probe 1 is not strictly NEG"):
            check.verify(self.out)
        # A classifier whose decision breaks a rule stops the run.
        out = self.out.parent / "bad"
        bad = lambda t: (cover.DECIDED("roots=1", witness=[(0, "1/4")])
                         if _classify(t).kind == "DECIDED" else self._classify_v4(t))
        with self.assertRaisesRegex(ValueError, "probe 2 is not strictly POS"):
            cover.run(self._v4(), bad, out=out)

    def test_format_04_grammar(self):
        h4 = self._v4()
        with self.assertRaisesRegex(ValueError, "need format"):
            replace(h4, format=ledger.FORMAT)
        with self.assertRaisesRegex(ValueError, "invalid in format 0.3"):
            ledger.Header(problem=ledger.Problem("冪", ["x"], "x^3", [["powi", ["axis", 0], 3]]),
                          domain=box.Box([(0, 1)], backend=self.backend), claim="試験。",
                          excluded="なし", conventions=ledger.Conventions("閉区間。", "なし"),
                          budget=1, limits="なし")
        for probes, error in (([["wit", 1], ["axis", 0]], "witness index"),
                              ([["powi", ["axis", 0], 1025]], "maximum 1024"),
                              ([["horner", ["axis", 0]]], "at least one coefficient"),
                              ([["lo", ["axis", 0], ["axis", 0]]], "expected 2")):
            with self.subTest(probes=probes), self.assertRaisesRegex(ValueError, error):
                ledger.Problem("誤り", ["x"], "x", probes, [ledger.Witness("w", "窓")])
        with self.assertRaisesRegex(ValueError, "rule probe index"):
            ledger.Problem("誤り", ["x"], "x", [["axis", 0]], "なし",
                           [ledger.Rule("DECIDED", "a", [(1, "POS")])])
        with self.assertRaisesRegex(ValueError, "duplicate rule"):
            ledger.Problem("誤り", ["x"], "x", [["axis", 0]], "なし",
                           [ledger.Rule("NO_SOLUTION", None, [(0, "POS")])] * 2)
        with self.assertRaisesRegex(ValueError, "need format"):
            cover.run(self.h, lambda t: cover.no_solution(note="説明"), out=self.out)

    def test_format_04_warning(self):
        with self.assertWarns(cover.LedgerWarning):
            cover.run(self._v4(rules=False), self._classify_v4, out=self.out)
        with warnings.catch_warnings():
            warnings.simplefilter("error", cover.LedgerWarning)
            cover.run(self._v4(), self._classify_v4, out=self.out.parent / "ruled")

    def test_format_04_leaf_fields(self):
        cover.run(self._v4(), self._classify_v4, out=self.out)
        for old, new, error in (
                (b'"witness":[["0","1/2"]]', b'"witness":[["1/2","0"]]', "reversed witness"),
                (b'"witness":[["0","1/2"]]', b'"witness":[]', "expected 1 entries"),
                (b'"note":"F \xe3\x81\xaf\xe6\xad\xa3"', b'"note":" "', "note"),
                (b'"calls":0,"observed":null,"witness":null', b'"calls":0,"observed":null,'
                 b'"witness":[null]', "null witness and note")):
            with self.subTest(old=old):
                data, claims = self.data.read_bytes(), self.claims.read_bytes()
                self.rewrite(lambda raw: raw.replace(old, new, 1))
                with self.assertRaisesRegex(check.CheckError, error):
                    check.verify(self.out)
                self.data.write_bytes(data)
                self.claims.write_bytes(claims)
        check.verify(self.out)


    # ---- 0.6.0 (format 0.5) ----

    def _v5(self, rules=None, ucodes="なし", nwit=2):
        # Kerr's equatorial light rings: r(r - 3)^2 = 4a^2, two roots in [1, 8] for a in [1/4, 1/2].
        a2 = ["sq", ["axis", 0]]
        f = ["poly_mv", ["var"], ["mul", ["q", "-4"], a2], ["q", "9"], ["q", "-6"], ["q", "1"]]
        df = ["poly_mv", ["var"], ["q", "9"], ["q", "-12"], ["q", "3"]]
        scan = ledger.Scan("F", "r(r - 3)^2 - 4a^2 の根", f, df, ["q", "1"], ["q", "8"],
                           tests=[ledger.ScanTest(["sub", ["var"], ["q", "1"]],
                                                  "r < 1 は数える範囲の外", "NEG")],
                           roots=tuple(range(nwit)))
        probes = [["add", ["axis", 0], ["q", "1"]],
                  ["sub", ["hi", ["wit", 1]], ["lo", ["wit", 0]]]]
        if rules is None:
            rules = [ledger.Rule("DECIDED", "rings=2", [(1, "POS")], counts=[(0, 2)])]
        return ledger.Header(
            problem=ledger.Problem("Kerr の光の輪", ["a"], "r(r - 3)^2 = 4a^2", probes,
                                   [ledger.Witness(f"w{k}", f"根の窓 {k}") for k in range(nwit)],
                                   rules, [scan]),
            domain=box.Box([("1/4", "1/2")], backend=self.backend),
            claim="r in [1, 8] の根を数える。", excluded="なし",
            conventions=ledger.Conventions("閉区間。", "なし"), budget=1, limits="なし",
            undecided_codes=ucodes, format=ledger.FORMAT5)

    @staticmethod
    def _rings(h):
        def classify(tile):
            p, dp, _ = ledger.scan_functions(h, "F", tile)
            r = roots1d.isolate(1, 8, p, dp, max_depth=14, max_evals=4000)
            if not r.complete:
                return cover.UNDECIDED(r.reason)
            pieces = roots1d.to_cover(r, list(range(len(r.windows))), merge=p)
            pad = [None] * (h.problem.witness_count - len(r.windows))
            return cover.DECIDED(f"rings={len(r.windows)}",
                                 witness=[(w.lo, w.hi) for w in r.windows] + pad,
                                 cover={"F": pieces})
        return classify

    def _leaf_v5(self, h, cover_, witness):
        n = h.problem.witness_count
        witness = list(witness) + [None] * (n - len(witness))
        return ledger.Leaf((), h.domain, "DECIDED", "rings=2", "ANSWER", 1, None,
                           ledger.witness_values(witness, n, self.backend), None,
                           ledger.cover_values(cover_, h))

    def test_format_05_cover(self):
        h = self._v5()
        summary = cover.run(h, self._rings(h), out=self.out)
        self.assertEqual(summary.claimed.leaves, 1)
        lines = self.data.read_bytes().decode().splitlines()
        head, leaf = json.loads(lines[0]), json.loads(lines[1])
        self.assertEqual((head["format"], head["package_version"]), (ledger.FORMAT5, __version__))
        self.assertEqual(head["problem"]["rules"][0]["counts"], [[0, 2]])
        self.assertEqual(head["problem"]["scans"][0]["roots"], [0, 1])
        self.assertEqual(leaf["label"], "rings=2")
        pieces = leaf["cover"][0]
        self.assertEqual([x[0] for x in pieces].count("ROOT"), 2)
        self.assertEqual(pieces[0][1], "1")
        self.assertEqual(pieces[-1][2], "8")
        for x, y in zip(pieces, pieces[1:]):
            self.assertEqual(x[2], y[1])
        self.assertTrue(self.claims.read_text(encoding="utf-8").startswith("# GeoEnclosure 0.5\n"))
        report = check.verify(self.out, leaves=[0])
        self.assertEqual((report.ruled, report.ruled_with_witness, report.ruled_without_witness,
                          report.covered, report.unruled), (1, 1, 0, 1, 0))
        self.assertEqual(report.replay[0], ("INTERVAL_MATCH",) * 2)
        # Without replay the cover is checked for structure only, and nothing is covered.
        self.assertEqual(check.verify(self.out).covered, 0)

    def test_format_05_cover_rejects(self):
        h = self._v5()
        with en.precision(h.precision_bits, backend=self.backend):
            p, dp, _ = ledger.scan_functions(h, "F", h.domain)
            r = roots1d.isolate(1, 8, p, dp, max_depth=14, max_evals=4000)
            self.assertTrue(r.complete)
            self.assertEqual(len(r.windows), 2)
            pieces = roots1d.to_cover(r, [0, 1])
            windows = [(w.lo, w.hi) for w in r.windows]
            good = self._leaf_v5(h, {"F": pieces}, windows)
            self.assertEqual(ledger.check_cover(h, good), 1)
            roots = [i for i, x in enumerate(pieces) if x[0] == "ROOT"]
            first = next(i for i, x in enumerate(pieces) if x[0] in ("SIGN", "MONO"))

            def bad(new_pieces, error, witness=windows):
                with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                    ledger.check_cover(h, self._leaf_v5(h, {"F": new_pieces}, witness))

            gap = list(pieces)
            x = gap[first]
            mid = (en.exact(x[1]) + en.exact(x[2])) / 2
            gap[first] = (x[0], mid, *x[2:])
            bad(gap, "starts above the start" if first == 0 else "gap or overlap")
            bad(pieces[:-1], "ends below the end")
            flipped = list(pieces)
            y = flipped[first]
            flipped[first] = (y[0], y[1], y[2], "NEG" if y[3] == "POS" else "POS", *y[4:])
            bad(flipped, "not strictly")
            hidden = list(pieces)
            z = hidden[roots[0]]
            hidden[roots[0]] = ("SIGN", z[1], z[2], "POS")
            bad(hidden, "function not strictly")
            twice = list(pieces)
            twice[roots[1]] = (*twice[roots[1]][:3], 0, twice[roots[1]][4])
            bad(twice, "differs from witness|used by two")
            moved = [(w[0], w[1]) for w in windows]
            moved[0] = (en.exact(moved[0][0]) - en.exact("1/1024"), moved[0][1])
            bad(pieces, "differs from witness", moved)
            # The rule's counts read the cover: one root piece is not two.
            one = self._leaf_v5(h, {"F": hidden}, windows)
            with self.assertRaisesRegex(ValueError, "has 1 root pieces, not 2"):
                ledger.check_rules(h, replace(one, observed=(("5/4", "5/4"), ("1", "1"))))

    def test_format_05_ends(self):
        # r^2 - 4 on (0, oo): NEAR_ZERO and TAIL close both ends.
        f = ["poly_mv", ["var"], ["q", "-4"], ["q", "0"], ["q", "1"]]
        scan = ledger.Scan("G", "r^2 - 4 の根", f, ["mul", ["q", "2"], ["var"]], "0+", "oo",
                           roots=(0,), ends=ledger.ScanEnds([["q", "-4"], ["q", "0"], ["q", "1"]],
                                                            "r^2 - 4 そのもの"))
        h = ledger.Header(
            problem=ledger.Problem("二次式", ["a"], "r^2 = 4", [["axis", 0]],
                                   [ledger.Witness("w", "根の窓")], "なし", [scan]),
            domain=box.Box([(0, 1)], backend=self.backend), claim="r > 0 の根を数える。",
            excluded="なし", conventions=ledger.Conventions("閉区間。", "なし"), budget=1,
            limits="なし", format=ledger.FORMAT5)
        good = [("NEAR_ZERO", 1, "NEG"), ("SIGN", 1, "3/2", "NEG"), ("ROOT", "3/2", "5/2", 0, ()),
                ("SIGN", "5/2", 3, "POS"), ("TAIL", 3, "POS")]
        leaf = lambda pieces: ledger.Leaf((), h.domain, "NO_SOLUTION", None, "NO_SOLUTION", 1, None,
                                          ledger.witness_values([("3/2", "5/2")], 1, self.backend),
                                          None, ledger.cover_values({"G": pieces}, h))
        with en.precision(h.precision_bits, backend=self.backend):
            self.assertEqual(ledger.check_cover(h, leaf(good)), 1)
            for pieces, error in (
                    (good[:-1], "must end with TAIL"),
                    ([good[0], ("TAIL", 1, "POS")], "TAIL at 1 not strictly POS"),
                    ([("NEAR_ZERO", 3, "NEG")] + good[2:], "NEAR_ZERO at 3 not strictly NEG|gap"),
                    (good[1:], "must start at 0"),
                    ([good[1], good[0]] + good[2:], "NEAR_ZERO must be the first|gap")):
                with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                    ledger.check_cover(h, leaf(pieces))

    def test_format_05_review3_060(self):
        # Third outside review of 0.6.0 (Codex, 2026-12-21), F-01: NEAR_ZERO gives the sign on
        # (0, eps] only, so it needs start "0+"; with a closed start 0 the root x = 0 of x would
        # go uncounted.
        def header(start):
            scan = ledger.Scan("X", "x の根", ["var"], ["q", "1"], start, ["q", "1"], roots=(0,),
                               ends=ledger.ScanEnds([["q", "0"], ["q", "1"]], "x そのもの"))
            return ledger.Header(
                problem=ledger.Problem("一次式", ["a"], "x = 0", [["axis", 0]],
                                       [ledger.Witness("w", "根の窓")], "なし", [scan]),
                domain=box.Box([(0, 1)], backend=self.backend), claim="x の根を数える。",
                excluded="なし", conventions=ledger.Conventions("閉区間。", "なし"), budget=1,
                limits="なし", format=ledger.FORMAT5)

        def leaf(h):
            return ledger.Leaf((), h.domain, "NO_SOLUTION", None, "NO_SOLUTION", 1, None,
                               ledger.witness_values([("1/2", "3/4")], 1, self.backend), None,
                               ledger.cover_values({"X": [("NEAR_ZERO", 1, "POS")]}, h))

        h = header("0+")
        with en.precision(h.precision_bits, backend=self.backend):
            self.assertEqual(ledger.check_cover(h, leaf(h)), 1)
        for start in (["q", "0"], ["q", "-1"]):
            h = header(start)
            with self.subTest(start=start), en.precision(h.precision_bits, backend=self.backend), \
                    self.assertRaisesRegex(ValueError, "NEAR_ZERO needs start 0\\+"):
                ledger.check_cover(h, leaf(h))

    def test_format_05_review_060(self):
        # Findings of the outside review of 0.6.0 (2026-12-20).
        h = self._v5(nwit=3)
        with en.precision(h.precision_bits, backend=self.backend):
            p, dp, _ = ledger.scan_functions(h, "F", h.domain)
            # A cover reaching below start = 1 must not count the root near r = 4a^2/9.
            r = roots1d.isolate("1/64", 8, p, dp, max_depth=14, max_evals=4000)
            self.assertEqual((r.complete, len(r.windows)), (True, 3))
            wide = self._leaf_v5(h, {"F": roots1d.to_cover(r, [0, 1, 2])},
                                 [(w.lo, w.hi) for w in r.windows])
            with self.assertRaisesRegex(ValueError, "outside the counted range"):
                ledger.check_cover(h, wide)
            # A TEST piece may mark only the sign its test excludes.
            r = roots1d.isolate(1, 8, p, dp, max_depth=14, max_evals=4000)
            pieces = roots1d.to_cover(r, [0, 1])
            windows = [(w.lo, w.hi) for w in r.windows]
            i = next(k for k, x in enumerate(pieces) if x[0] == "ROOT")
            x = pieces[i]
            for s, error in (("POS", "excludes only with sign NEG"), ("NEG", "test 0 not strictly NEG")):
                hidden = pieces[:i] + [("TEST", x[1], x[2], 0, s)] + pieces[i + 1:]
                with self.subTest(sign=s), self.assertRaisesRegex(ValueError, error):
                    ledger.check_cover(h, self._leaf_v5(h, {"F": hidden}, windows))
        with self.assertRaisesRegex(ValueError, "counted sign"):
            ledger.Problem("誤り", ["a"], "x", [["axis", 0]], [ledger.Witness("w", "窓")], "なし",
                           [ledger.Scan("S", "試験", ["var"], tests=[
                               ledger.ScanTest(["var"], "負なら外", "NEG")], roots=(0,),
                               admit=[(0, "NEG")])])
        # An ANY that a witness-free member can meet is not a witness rule.
        mixed = ledger.Rule("DECIDED", "rings=2", [("ANY", ((0, "POS"), (1, "POS")))])
        self.assertFalse(ledger.rule_uses_witness(h, mixed))
        self.assertTrue(ledger.rule_uses_witness(
            h, ledger.Rule("DECIDED", "rings=2", [("ANY", ((1, "POS"), (1, "NEG")))])))
        self.assertTrue(ledger.rule_uses_witness(h, ledger.Rule("DECIDED", "rings=2", [(1, "POS")])))
        with self.assertRaisesRegex(ValueError, "cannot contain another split"):
            ledger.Problem("入れ子", ["x"], "x", [["split", 2, ["add", ["split", 2, ["axis", 0]],
                                                              ["axis", 0]]]])

    def test_format_05_review2_060(self):
        # Second outside review of 0.6.0 (2026-12-20): a witness that a counted scan refers to
        # must be named by a plain requirement of the rule, or each leaf could move the range.
        a2 = ["sq", ["axis", 0]]
        f = ["poly_mv", ["var"], ["mul", ["q", "-4"], a2], ["q", "9"], ["q", "-6"], ["q", "1"]]
        df = ["poly_mv", ["var"], ["q", "9"], ["q", "-12"], ["q", "3"]]
        probes = [["add", ["axis", 0], ["q", "1"]], ["sub", ["hi", ["wit", 2]], ["q", "1"]]]
        wits = [ledger.Witness(f"w{k}", f"窓 {k}") for k in range(3)]

        def problem(require, start=None, tests="なし"):
            start = ["hi", ["wit", 2]] if start is None else start
            scan = ledger.Scan("F", "光の輪", f, df, start, ["q", "8"], tests=tests,
                               roots=(0, 1))
            rule = ledger.Rule("DECIDED", "rings=2", require, counts=[(0, 2)])
            return ledger.Problem("Kerr", ["a"], "r(r - 3)^2 = 4a^2", probes, wits, [rule], [scan])

        for require in ([(0, "POS")], [("ANY", ((1, "POS"), (0, "POS")))]):
            with self.subTest(require=require), self.assertRaisesRegex(
                    ValueError, "scan F refers to witness 2, which no plain requirement"):
                problem(require)
        problem([(1, "POS")])
        problem([(0, "POS")], start=["q", "1"])
        with self.assertRaisesRegex(ValueError, "refers to witness 2"):
            problem([(0, "POS")], start=["q", "1"], tests=[ledger.ScanTest(
                ["sub", ["var"], ["lo", ["wit", 2]]], "窓より下は数えない", "NEG")])
        # Root windows alone need no requirement: each ROOT piece equals its witness.
        self.assertEqual(problem([(0, "POS")], start=["q", "1"]).scans[0].roots, (0, 1))

    def test_format_05_exact_ends(self):
        # A start or end that is a non-dyadic constant or a witness end is compared exactly;
        # on arb its conversion rounds outward (found by the 0.6.0 counterexample search).
        scan = ledger.Scan("H", "x - 1/2 の根", ["sub", ["var"], ["q", "1/2"]], ["q", "1"],
                           ["q", "1/3"], ["hi", ["wit", 1]], roots=(0,))
        h = ledger.Header(
            problem=ledger.Problem("一次式", ["a"], "x = 1/2", [["axis", 0]],
                                   [ledger.Witness("w", "根の窓"), ledger.Witness("e", "終わり")],
                                   "なし", [scan]),
            domain=box.Box([(0, 1)], backend=self.backend), claim="根を数える。",
            excluded="なし", conventions=ledger.Conventions("閉区間。", "なし"), budget=1,
            limits="なし", format=ledger.FORMAT5)
        good = [("SIGN", "1/3", "2/5", "NEG"), ("ROOT", "2/5", "3/5", 0, ()), ("SIGN", "3/5", "5/7", "POS")]
        leaf = lambda pieces, end="5/7": ledger.Leaf(
            (), h.domain, "NO_SOLUTION", None, "NO_SOLUTION", 1, None,
            ledger.witness_values([("2/5", "3/5"), ("1/7", end)], 2, self.backend), None,
            ledger.cover_values({"H": pieces}, h))
        with en.precision(h.precision_bits, backend=self.backend):
            self.assertEqual(ledger.check_cover(h, leaf(good)), 1)
            with self.assertRaisesRegex(ValueError, "starts above the start"):
                ledger.check_cover(h, leaf(good[1:]))
            with self.assertRaisesRegex(ValueError, "ends below the end"):
                ledger.check_cover(h, leaf(good, end="6/7"))

    def test_format_05_operations(self):
        x = ["axis", 0]
        probes = [["poly_mv", x, ["q", "-1"], ["q", "0"], ["q", "1"]],
                  ["horner", x, ["q", "-1"], ["q", "0"], ["q", "1"]],
                  ["clip_ok", ["div", ["q", "1"], ["sub", x, x]], ["add", x, ["q", "1"]]],
                  ["clip_ok", ["range", "0", "1"], ["range", "2", "3"]],
                  ["clip_ok", ["div", ["q", "1"], ["sub", x, x]], ["sqrtp", ["q", "-1"]]],
                  ["split", 4, ["mul", x, ["sub", ["q", "1"], x]]],
                  ["mul", x, ["sub", ["q", "1"], x]]]
        h = ledger.Header(problem=ledger.Problem("演算 0.5", ["x"], "試験", probes),
                          domain=box.Box([(0, 1)], backend=self.backend), claim="試験。",
                          excluded="なし", conventions=ledger.Conventions("閉区間。", "なし"),
                          budget=1, limits="なし", format=ledger.FORMAT5)
        v = ledger.evaluate(h, h.domain)
        Q = self.Q
        with en.precision(h.precision_bits, backend=self.backend):
            direct = poly.enclose([-1, 0, 1], en.interval(0, 1))
        self.assertEqual(v[0], direct)
        self.assertTrue(v[0].lo >= v[1].lo and v[0].hi <= v[1].hi)
        self.assertEqual(v[2].bounds(), (Q(1), Q(2)))
        self.assertEqual(v[3], "EMPTY")
        self.assertEqual(v[4], "DIV_ZERO")
        self.assertEqual(v[5].bounds(), (Q(0), Q(3, 8)))
        self.assertEqual(v[6].bounds(), (Q(0), Q(1)))
        cover.run(h, lambda b: cover.NO_SOLUTION, out=self.out)
        self.assertEqual(check.verify(self.out, leaves=[0]).replay[0],
                         ("INTERVAL_MATCH",) * 3 + ("STATE_MATCH",) * 2 + ("INTERVAL_MATCH",) * 2)

    def test_format_05_grammar(self):
        def header(probes, fmt, **extra):
            return ledger.Header(problem=ledger.Problem("誤り", ["x"], "x", probes, **extra),
                                 domain=box.Box([(0, 1)], backend=self.backend), claim="試験。",
                                 excluded="なし", conventions=ledger.Conventions("閉区間。", "なし"),
                                 budget=1, limits="なし", format=fmt)
        poly_mv = [["poly_mv", ["axis", 0], ["q", "1"]]]
        with self.assertRaisesRegex(ValueError, "invalid in format 0.4"):
            header(poly_mv, ledger.FORMAT4)
        with self.assertRaisesRegex(ValueError, "invalid in format 0.3"):
            header([["split", 2, ["axis", 0]]], ledger.FORMAT)
        header(poly_mv, ledger.FORMAT5)
        for probes, error in (([["var"]], "only in scan"),
                              ([["split", 9, ["axis", 0]]], "2 to 8"),
                              ([["split", 1, ["axis", 0]]], "2 to 8"),
                              ([["poly_mv", ["axis", 0]]], "at least one coefficient"),
                              ([["clip_ok", ["axis", 0]]], "expected 3")):
            with self.subTest(probes=probes), self.assertRaisesRegex(ValueError, error):
                ledger.Problem("誤り", ["x"], "x", probes)
        scan = ledger.Scan("S", "試験", ["var"], roots=())
        with self.assertRaisesRegex(ValueError, "scans need format"):
            header([["axis", 0]], ledger.FORMAT4, scans=[scan])
        anyrule = ledger.Rule("DECIDED", "a", [("ANY", ((0, "POS"), (0, "NEG")))])
        with self.assertRaisesRegex(ValueError, "ANY and counts"):
            header([["axis", 0]], ledger.FORMAT4, rules=[anyrule])
        with self.assertRaisesRegex(ValueError, "at least two"):
            ledger.Rule("DECIDED", "a", [("ANY", ((0, "POS"),))])
        with self.assertRaisesRegex(ValueError, "rule scan index"):
            ledger.Problem("誤り", ["x"], "x", [["axis", 0]], "なし",
                           [ledger.Rule("DECIDED", "a", [], counts=[(0, 1)])])
        with self.assertRaisesRegex(ValueError, "scan root witness out of range"):
            ledger.Problem("誤り", ["x"], "x", [["axis", 0]], "なし", "なし",
                           [ledger.Scan("S", "試験", ["var"], roots=(0,))])
        with self.assertRaisesRegex(ValueError, "invalid undecided code"):
            ledger.UndecidedCode("X_BAD", "試験")
        with self.assertRaisesRegex(ValueError, "undecided_codes need format"):
            replace(header([["axis", 0]], ledger.FORMAT),
                    undecided_codes=[ledger.UndecidedCode("U_A", "試験")])

    def test_format_05_any_rule(self):
        rule = ledger.Rule("DECIDED", "a", [("ANY", ((0, "POS"), (1, "NEG"))), (2, "POS")])
        h = ledger.Header(problem=ledger.Problem("または", ["x"], "x",
                                                 [["axis", 0], ["axis", 0], ["axis", 0]],
                                                 "なし", [rule]),
                          domain=box.Box([(0, 1)], backend=self.backend), claim="試験。",
                          excluded="なし", conventions=ledger.Conventions("閉区間。", "なし"),
                          budget=1, limits="なし", format=ledger.FORMAT5)
        leaf = lambda obs: ledger.Leaf((), h.domain, "DECIDED", "a", "ANSWER", 1, obs, (), None)
        self.assertEqual(ledger.check_rules(h, leaf(("DIV_ZERO", ("-2", "-1"), ("1", "2")))), 1)
        self.assertEqual(ledger.check_rules(h, leaf((("1", "2"), "EMPTY", ("1", "2")))), 1)
        with self.assertRaisesRegex(ValueError, "none of probes"):
            ledger.check_rules(h, leaf((("0", "2"), ("-1", "1"), ("1", "2"))))
        with self.assertRaisesRegex(ValueError, "probe 2 is not strictly POS"):
            ledger.check_rules(h, leaf((("1", "2"), ("-1", "1"), ("0", "2"))))
        header = json.loads(ledger.header_bytes(h))
        self.assertEqual(header["problem"]["rules"][0]["require"],
                         [["ANY", [[0, "POS"], [1, "NEG"]]], [2, "POS"]])

    def test_format_05_undecided_codes_and_report(self):
        codes = [ledger.UndecidedCode("U_TOO_MANY", "根が 3 個以上")]
        plain = [ledger.Rule("DECIDED", "rings=2", [(0, "POS")])]
        h = self._v5(rules=plain, ucodes=codes)
        with self.assertWarnsRegex(cover.LedgerWarning, "no witness and no cover"):
            cover.run(h, self._rings(h), out=self.out)
        report = check.verify(self.out)
        self.assertEqual((report.ruled, report.ruled_with_witness, report.ruled_without_witness),
                         (1, 0, 1))
        self.assertIn("undecided U_TOO_MANY = 根が 3 個以上",
                      self.claims.read_text(encoding="utf-8"))
        out = self.out.parent / "u"
        cover.run(h, lambda b: cover.UNDECIDED("U_TOO_MANY"), out=out)
        self.assertIn(b'"reason_code":"U_TOO_MANY"', (out / "ledger.jsonl").read_bytes())
        check.verify(out)
        with self.assertRaisesRegex(ValueError, "unknown undecided reason"):
            cover.run(h, lambda b: cover.UNDECIDED("U_OTHER"), out=self.out.parent / "v")
        with self.assertRaisesRegex(ValueError, "unknown or reserved"):
            cover.UNDECIDED("TOO_MANY")

    def test_format_04_written_by_050(self):
        # 0.6.0 reads a format 0.4 ledger written by 0.5.0 (the bytes differ only in the version).
        cover.run(self._v4(), self._classify_v4, out=self.out)
        self.rewrite(lambda raw: raw.replace(_CURRENT, b'"0.5.0"', 1))
        report = check.verify(self.out, leaves=range(4))
        self.assertEqual((report.ruled, report.unruled), (2, 0))
        self.assertEqual((report.ruled_with_witness, report.ruled_without_witness), (1, 1))

    def test_fraction_exact_and_poly_060(self):
        Q = self.Q
        q = Q(-7, 12)
        self.assertEqual(en.fraction(q), Fraction(-7, 12))
        self.assertEqual(en.fraction("3/4"), Fraction(3, 4))
        self.assertEqual(en.fraction(5), Fraction(5))
        with en.precision(64, backend=self.backend):
            self.assertEqual(en.exact(Fraction(-7, 12)), q)
            self.assertEqual(en.exact(en.fraction(q)), q)
            self.assertEqual(en.exact("1/3"), Q(1, 3))
            with self.assertRaises(TypeError):
                en.fraction(0.5)
            c = [en.interval(-1, 1), en.point(0), en.point(1)]
            self.assertEqual(poly.enclose(c, en.point(2)), en.horner(c, en.point(2)))
            cell = box.Box([(0, 1)], backend=self.backend)
            coefficients = lambda b: [en.interval(*b.bounds[0]) * en.point(-1), en.point(1)]
            whole = poly.enclose(coefficients(cell), en.interval(0, 1))
            split = poly.enclose_split(coefficients, cell, en.interval(0, 1), 4)
            self.assertEqual(split, whole)
            sq = lambda b: [en.sq(en.interval(*b.bounds[0])) - en.interval(*b.bounds[0])]
            self.assertTrue(poly.enclose_split(sq, cell, en.point(0), 4).hi
                            < poly.enclose(sq(cell), en.point(0)).hi)
            with self.assertRaisesRegex(ValueError, "at most 512"):
                poly.enclose_split(sq, cell, en.point(0), 513)

    def test_roots1d_to_cover(self):
        Q = self.Q
        p = lambda x: x - en.point("1/3")
        one = lambda x: en.point(1)
        r = roots1d.isolate(0, 1, p, one, max_depth=4, max_evals=100)
        self.assertEqual(roots1d.to_cover(r, [0]), [("ROOT", Q(0), Q(1), 0, ())])
        narrow, _ = roots1d.shrink(r.windows[0], p, times=3, max_evals=20)
        pieces = roots1d.to_cover(r, [0], windows=[narrow])
        self.assertEqual([x[0] for x in pieces], ["MONO", "ROOT", "MONO"])
        self.assertEqual((pieces[0][1], pieces[-1][2]), (Q(0), Q(1)))
        self.assertEqual((pieces[0][3], pieces[2][3]), ("NEG", "POS"))
        self.assertEqual((pieces[1][1], pieces[1][2]), (narrow.lo, narrow.hi))
        two = roots1d.isolate(0, 1, lambda x: en.horner(["2/9", -1, 1], x),
                              lambda x: en.horner([-1, 2], x), max_depth=8, max_evals=1000)
        pieces = roots1d.to_cover(two, [0, 1])
        self.assertEqual(sum(x[0] == "ROOT" for x in pieces), 2)
        for x, y in zip(pieces, pieces[1:]):
            self.assertEqual(x[2], y[1])
        self.assertEqual((pieces[0][1], pieces[-1][2]), (Q(0), Q(1)))
        merged = roots1d.to_cover(two, [0, 1], merge=lambda x: en.horner(["2/9", -1, 1], x))
        self.assertLessEqual(len(merged), len(pieces))
        with self.assertRaisesRegex(ValueError, "one witness index per window"):
            roots1d.to_cover(two, [0])
        bad = roots1d.isolate(0, 1, lambda x: x, one, max_depth=4, max_evals=100)
        with self.assertRaisesRegex(ValueError, "complete result"):
            roots1d.to_cover(bad, [])

    # ---- 1.1.0 ----

    def test_decimal_110(self):
        d = en.decimal
        for q, places, down, up in (
            ("1/3", 2, "0.33", "0.34"), ("-1/3", 2, "-0.34", "-0.33"),
            (0, 3, "0.000", "0.000"), (0, 0, "0", "0"), ("1/4", 2, "0.25", "0.25"),
            ("999/1000", 2, "0.99", "1.00"), ("-999/1000", 2, "-1.00", "-0.99"),
            ("1/1000", 2, "0.00", "0.01"), ("-1/1000", 2, "-0.01", "0.00"),
            ("7/2", 0, "3", "4"), ("-7/2", 0, "-4", "-3"), (-12, 1, "-12.0", "-12.0"),
        ):
            with self.subTest(q=q, places=places):
                self.assertEqual((d(q, places, "down"), d(q, places, "up")), (down, up))
        self.assertEqual(d(self.Q(-1, 3), 2, "down"), "-0.34")
        self.assertEqual(d(Fraction(1, 3), 2, "up"), "0.34")  # on both backends
        self.assertEqual(d("1/3", 4096, "down"), "0." + "3" * 4096)
        self.assertEqual(d(10 ** 5000, 1, "up"), "1" + "0" * 5000 + ".0")
        self.assertEqual(en.decimals(en.interval("-1/4", "3/4"), 1), ("-0.3", "0.8"))
        for error, args in ((TypeError, (0.5, 2, "up")), (TypeError, (True, 2, "up")),
                            (TypeError, (1, 2.0, "up")), (ValueError, (1, -1, "up")),
                            (ValueError, (1, 4097, "up")), (ValueError, (1, 2, "out"))):
            with self.subTest(args=args), self.assertRaises(error):
                d(*args)
        with self.assertRaises(TypeError):
            en.decimals("1/3", 2)

    def test_significant_110(self):
        Q = self.Q
        both = lambda q, n: (en.significant(q, n, "down"), en.significant(q, n, "up"))
        for q, n, down, up in (
            (0, 5, Q(0), Q(0)), (1, 1, Q(1), Q(1)), (3, 1, Q(2), Q(4)), (-3, 1, Q(-4), Q(-2)),
            (5, 2, Q(4), Q(6)), (7, 2, Q(6), Q(8)), (8, 2, Q(8), Q(8)), (9, 2, Q(8), Q(12)),
            ("1/3", 2, Q(1, 4), Q(3, 8)), ("-1/3", 2, Q(-3, 8), Q(-1, 4)),
            ("1/8", 3, Q(1, 8), Q(1, 8)), ("15/16", 3, Q(7, 8), Q(1)),
        ):
            with self.subTest(q=q, n=n):
                self.assertEqual(both(q, n), (down, up))
        big = 7 * 10 ** 21 + 1
        for q in (Fraction(big), Fraction(1, big), Fraction(-big, 3), Fraction(-3, big),
                  Fraction(2 ** 90 - 1, 2 ** 90), Fraction(2 ** 90 + 1, 2 ** 90)):
            for n in (1, 2, 24, 64):
                down, up = map(en.fraction, both(q, n))
                with self.subTest(q=q, n=n):
                    self.assertTrue(down < q < up)
                    self.assertTrue(up - down <= abs(q) * Fraction(2) / 2 ** n)
                    self.assertTrue(down * q > 0 and up * q > 0)
        self.assertIsInstance(en.significant(3, 1, "up"), Q)
        x = en.interval("-1/3", big)
        y = en.coarsen(x, 8)
        self.assertTrue(y.lo < x.lo and x.hi < y.hi)
        self.assertEqual(y.bounds()[0], Q(-171, 512))
        self.assertEqual(en.coarsen(y, 8), y)
        zero = en.coarsen(en.interval(0, "1/3"), 2)
        self.assertEqual(zero.bounds(), (Q(0), Q(3, 8)))
        for error, args in ((TypeError, (0.5, 8, "up")), (ValueError, (1, 0, "up")),
                            (TypeError, (1, True, "up")), (ValueError, (1, 8, "near"))):
            with self.subTest(args=args), self.assertRaises(error):
                en.significant(*args)
        with self.assertRaises(TypeError):
            en.coarsen(1, 8)

    @staticmethod
    def _matrix(rows, width=0):
        w = Fraction(width)
        return [[en.interval(en.exact(v - w), en.exact(v + w)) for v in row] for row in rows]

    def test_definite_110(self):
        m = self._matrix
        plain = matrix.definite(m([[2, 1], [1, 2]]))
        self.assertTrue(plain)
        self.assertIs(plain.positive, True)
        self.assertEqual(plain.margin, 1)
        self.assertIsInstance(plain.margin, Fraction)
        # Positive definite (determinant 1) but not diagonally dominant: S is needed.
        H = m([[5, 2], [2, 1]])
        self.assertFalse(matrix.definite(H))
        self.assertEqual(matrix.definite(H, [[1, "-2/5"], [0, 1]]).margin, Fraction(1, 5))
        S = matrix.suggest(H)
        self.assertEqual(S[1][0], 0)
        self.assertGreater(matrix.definite(H, S).margin, Fraction(99, 100))
        self.assertTrue(matrix.definite(m([[5, 2], [2, 1]], Fraction(1, 100)), S))
        # With radius 1/2 the box holds an indefinite matrix, so no S may succeed.
        wide = m([[5, 2], [2, 1]], Fraction(1, 2))
        self.assertFalse(matrix.definite(wide, S))
        self.assertFalse(matrix.definite(wide, matrix.suggest(wide)))
        for rows in ([[1, 1], [1, 1]], [[1, 2], [2, 1]], [[-1, 0], [0, 3]], [[0]]):
            with self.subTest(rows=rows):
                self.assertFalse(matrix.definite(m(rows)))
                self.assertFalse(matrix.definite(m(rows), [[0] * len(rows)] * len(rows)))
                self.assertIsNone(matrix.suggest(m(rows)))
        self.assertFalse(matrix.definite(m([[2, 1], [1, 2]]), [[1, 1], [1, 1]]))  # singular S
        self.assertEqual(matrix.definite(m([[3]])).margin, 3)

    def test_definite_grouping_110(self):
        # With S = [[1, 1], [1, -1]] the entry T_01 is M_00 - M_11: M_01 enters with the
        # coefficients -1 and +1, which must cancel before the interval is used.
        one, wide = en.point(1), en.interval("-1/2", "1/2")
        r = matrix.definite([[one, wide], [wide, one]], [[1, 1], [1, -1]])
        self.assertEqual(r.margin, 1)
        self.assertTrue(r)

    def test_definite_rejects_110(self):
        one, two = en.point(1), en.point(2)
        identity = [[one if i == j else en.point(0) for j in range(33)] for i in range(33)]
        self.assertTrue(matrix.definite([row[:32] for row in identity[:32]]))
        for error, args in (
            (ValueError, (identity,)), (ValueError, ([],)), (ValueError, ([[one, two]],)),
            (ValueError, ([[one, two], [one, one]],)), (TypeError, ([[1]],)),
            (TypeError, (one,)), (ValueError, ([[one]], [[1, 0], [0, 1]])),
            (TypeError, ([[one]], [[0.5]])),
        ):
            with self.subTest(args=str(args)[:60]), self.assertRaises(error):
                matrix.definite(*args)
        with self.assertRaises(ValueError):
            matrix.suggest([[one]], bits=0)

    def _same_as_range(self, leaves):
        every, listed = check.verify(self.out, leaves="all"), check.verify(self.out,
                                                                           leaves=range(leaves))
        self.assertEqual(dict(every.replay), dict(listed.replay))
        self.assertEqual(replace(every, replay=None), replace(listed, replay=None))
        self.assertEqual(len(every.replay), leaves)
        return every

    def test_verify_all_110(self):
        self.sample()
        self.assertEqual(self._same_as_range(4).replay[3], "NOT_EVALUATED")
        for leaves in ("ALL", "none", "0"):
            with self.subTest(leaves=leaves), self.assertRaises(TypeError):
                check.verify(self.out, leaves=leaves)

    def test_verify_all_formats_110(self):
        cover.run(self._v4(), self._classify_v4, out=self.out)
        self.assertEqual(self._same_as_range(4).ruled, 2)
        self.out = self.out.parent / "five"
        h = self._v5()
        cover.run(h, self._rings(h), out=self.out)
        self.assertEqual(self._same_as_range(1).covered, 1)

    def test_verify_all_finds_a_late_change_110(self):
        # Leaf 2 is the last evaluated leaf of the §8 ledger. Its recorded interval is
        # changed and the digest repaired, so only replay can notice.
        self.sample()
        lines = self.data.read_bytes().split(b"\n")
        leaf = json.loads(lines[3])
        self.assertEqual(leaf["calls"], 1)
        old = json.dumps(leaf["observed"], separators=(",", ":")).encode()
        self.assertEqual(lines[3].count(old), 1)
        lines[3] = lines[3].replace(old, b'[["1/3","1/2"]]')
        self.rewrite(lambda raw: b"\n".join(lines))
        check.verify(self.out)
        check.verify(self.out, leaves=[0, 1])
        with self.assertRaisesRegex(check.CheckError, "observed mismatch"):
            check.verify(self.out, leaves="all")

    def _command(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = check.main([str(a) for a in args])
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def test_check_command_110(self):
        self.sample()
        code, out, err = self._command(self.out)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("leaves: 4 = claimed 2 + excluded 1 + undecided 1", out)
        self.assertIn("replayed: 3 leaves; 1 were never evaluated", out)
        self.assertIn("\nPASS\n", out)
        self.assertIn("not a mathematical proof", out)
        code, out, _ = self._command(self.out, "--leaves", "none")
        self.assertEqual(code, 0)
        self.assertIn("PASS (nothing was replayed)", out)
        self.assertEqual(self._command(self.out, "--leaves", "some")[0], 2)
        self.assertEqual(self._command()[0], 2)
        code, out, err = self._command(self.out / "missing")
        self.assertEqual((code, out), (1, ""))
        self.assertTrue(err.startswith("FAIL ") and err.count("\n") == 1)
        self.claims.write_bytes(self.claims.read_bytes() + b"x")
        code, out, err = self._command(self.out)
        self.assertEqual((code, out), (1, ""))
        self.assertIn("SHA-256 mismatch", err)

    def test_expr_trees_110(self):
        e = expr
        x, y, c = e.axis(0), e.axis(1), lambda v: ("q", v)
        X, Y = ("axis", 0), ("axis", 1)
        for built, tree in (
            (x - "3/8", ("sub", X, c("3/8"))), ("3/8" - x, ("sub", c("3/8"), X)),
            (x + 0, ("add", X, c("0"))), (Fraction(2, 4) * x, ("mul", c("1/2"), X)),
            (self.Q(1, 2) * x, ("mul", c("1/2"), X)), (1 / (x + 2), ("div", c("1"),
                                                                    ("add", X, c("2")))),
            (x / y, ("div", X, Y)), (-x, ("neg", X)), (abs(x - y), ("abs", ("sub", X, Y))),
            (x ** 3, ("powi", X, 3)), (e.rng("-1/2", 1), ("range", "-1/2", "1")),
            (e.sq(e.sin(x)), ("sq", ("sin", X))), (e.hi(e.wit(1)), ("hi", ("wit", 1))),
            (e.clip(x, 1), ("clip", X, c("1"))), (e.hull(x, y), ("hull", X, Y)),
            (e.clip_ok(x, y), ("clip_ok", X, Y)), (e.split(4, x), ("split", 4, X)),
            (e.horner(x, 1, y), ("horner", X, c("1"), Y)),
            (e.polynomial([1, "-2/3", y], x), ("horner", X, c("1"), c("-2/3"), Y)),
            (e.poly_mv(e.var(), 0, 1), ("poly_mv", ("var",), c("0"), c("1"))),
        ):
            with self.subTest(tree=tree):
                self.assertEqual(built.tree, tree)
        for name in ("sq", "sqrtp", "exp", "logp", "sin", "cos", "atan", "lo", "hi", "mid"):
            self.assertEqual(getattr(e, name)(x).tree, (name, X))
        self.assertEqual(x + 1, e.axis(0) + 1)
        self.assertNotEqual(x + 1, 1 + x)
        self.assertEqual(len({x, e.axis(0), y}), 2)

    def test_expr_rejects_110(self):
        e, x = expr, expr.axis(0)
        for error, f in (
            (TypeError, lambda: x + 0.5), (TypeError, lambda: True * x),
            (TypeError, lambda: x ** 0.5), (TypeError, lambda: x ** True),
            (ValueError, lambda: x ** -1), (ValueError, lambda: x ** 1025),
            (TypeError, lambda: 2 ** x), (TypeError, lambda: bool(x)),
            (TypeError, lambda: x < 1), (TypeError, lambda: min(x, x)),
            (ValueError, lambda: x + "2/4"), (ValueError, lambda: e.rng(1, 0)),
            (TypeError, lambda: e.axis("0")), (ValueError, lambda: e.axis(-1)),
            (ValueError, lambda: e.split(1, x)), (ValueError, lambda: e.horner(x)),
            (TypeError, lambda: e.trees(("axis", 0))), (ValueError, lambda: e.trees()),
            (TypeError, lambda: e.polynomial("12", x)),
        ):
            with self.assertRaises(error):
                f()

    def test_expr_in_a_ledger_110(self):
        e = expr
        x, w = e.axis(0), e.wit(0)
        f = lambda u: u - "3/8"
        probes = e.trees(f(x), f(e.lo(w)), f(e.hi(w)), e.mid(w), x ** 3,
                         e.polynomial([1, -2, 1], x))
        h = self._v4()
        built = replace(h, problem=replace(h.problem, probes=probes))
        self.assertEqual(ledger.header_bytes(built), ledger.header_bytes(h))
        cover.run(built, self._classify_v4, out=self.out)
        cover.run(h, self._classify_v4, out=self.out.parent / "hand")
        self.assertEqual(self.data.read_bytes(),
                         (self.out.parent / "hand" / "ledger.jsonl").read_bytes())
        self.assertEqual(check.verify(self.out, leaves="all").ruled, 2)
        # The format decides which operations are allowed, as for hand-written trees.
        with self.assertRaises(ValueError):
            replace(self.h, problem=replace(self.h.problem, probes=e.trees(x ** 2)))

    def test_formats_written_by_060(self):
        # 1.1.0 reads what 0.6.0 wrote in every format (the bytes differ only in the version).
        self.sample()
        self.rewrite(lambda raw: raw.replace(_CURRENT, b'"0.6.0"', 1))
        check.verify(self.out, leaves="all")
        self.rewrite(lambda raw: raw.replace(b"geoenclosure/0.3", b"geoenclosure/0.2", 1))
        with self.assertRaisesRegex(check.CheckError, "wrong package_version"):
            check.verify(self.out)
        root = self.out.parent
        for name, h, classify in (("four", self._v4(), self._classify_v4),
                                  ("five", self._v5(), self._rings(self._v5()))):
            self.out = root / name
            self.data, self.claims = self.out / "ledger.jsonl", self.out / "CLAIMS.md"
            cover.run(h, classify, out=self.out)
            self.rewrite(lambda raw: raw.replace(_CURRENT, b'"0.6.0"', 1))
            with self.subTest(name=name):
                self.assertEqual(check.verify(self.out, leaves="all").unruled, 0)
        self.rewrite(lambda raw: raw.replace(b'"0.6.0"', b'"0.5.0"', 1))
        with self.assertRaisesRegex(check.CheckError, "wrong package_version"):
            check.verify(self.out)

    # Regression tests after the outside review of 1.1.0 by Codex (fix log 43-48).

    def test_definite_counts_every_entry_110(self):
        # Row 1 is dominated only if the entry in column 2 is counted: eigenvalue -1.
        r = matrix.definite(self._matrix([[1, 0, 0], [0, 1, 2], [0, 2, 1]]))
        self.assertEqual(r.margin, -1)
        self.assertFalse(r)
        r = matrix.definite(self._matrix([[9, 1, 2, 3], [1, 9, 4, 1], [2, 4, 9, 2],
                                          [3, 1, 2, 9]]))
        self.assertEqual(r.margin, 1)

    def test_coarsen_points_110(self):
        for q, lo, hi in (("1/3", (1, 4), (3, 8)), ("-1/3", (-3, 8), (-1, 4)),
                          (5, (4, 1), (6, 1)), ("3/4", (3, 4), (3, 4))):
            x = en.interval(q, q)
            with self.subTest(q=q):
                self.assertEqual(en.coarsen(x, 2).bounds(), (self.Q(*lo), self.Q(*hi)))

    def test_huge_fractions_110(self):
        n = 10 ** 5000
        for q in (Fraction(n, 3), Fraction(1, n), Fraction(-n)):
            self.assertEqual(en.fraction(en.exact(q)), q)
        self.assertEqual(en.exact(self.Q(-2, 3)), self.Q(-2, 3))
        self.assertEqual(en.exact(Fraction(_Int64(3), _Int64(4))), self.Q(3, 4))

    def test_direction_types_110(self):
        for f in (en.decimal, en.significant):
            for value in (False, 1.5, None):
                with self.subTest(f=f.__name__, value=value), self.assertRaises(TypeError):
                    f(1, 2, value)
            with self.assertRaises(ValueError):
                f(1, 2, "LEFT")

    def test_expr_order_and_ranges_110(self):
        e = expr
        x, y = e.axis(0), e.axis(1)
        self.assertEqual((x * y).tree, ("mul", ("axis", 0), ("axis", 1)))
        self.assertEqual((x + y).tree, ("add", ("axis", 0), ("axis", 1)))
        n = 2 ** 32
        wide, small = Fraction(_Int64(n), 1), Fraction(1, n)
        self.assertEqual(e.rng(small, wide).tree, ("range", f"1/{n}", str(n)))
        self.assertEqual(e.rng(wide, n).tree, ("range", str(n), str(n)))
        with self.assertRaises(ValueError):
            e.rng(wide, small)

    def test_expr_is_fixed_110(self):
        for tree in (("add", ("axis", 0), ["q", "1"]), ["axis", 0], (), ("q", 0.5),
                     ("axis", True), ("neg", ()), "axis"):
            with self.subTest(tree=tree), self.assertRaises(TypeError):
                expr.Expr(tree)
        same = expr.Expr(("add", ("axis", 0), ("q", "1")))
        self.assertEqual(same, expr.axis(0) + 1)
        self.assertEqual(hash(same), hash(expr.axis(0) + 1))

    def test_replay_recomputes_covers_110(self):
        h = self._v5()
        cover.run(h, self._rings(h), out=self.out)
        self.assertIn(b'"SIGN"', self.data.read_bytes())
        pattern = re.compile(rb'(\["SIGN","[^"]+","[^"]+",)"POS"\]')
        self.rewrite(lambda raw: pattern.sub(rb'\1"NEG"]', raw, count=1))
        self.assertEqual(check.verify(self.out).covered, 0)  # the structure is still valid
        with self.assertRaisesRegex(check.CheckError, "cover of F"):
            check.verify(self.out, leaves="all")
        self.assertEqual(self._command(self.out)[0], 1)

    def test_empty_cover_is_not_counted_110(self):
        h = self._v5(rules=[ledger.Rule("DECIDED", "rings=2", [(1, "POS")])])
        found = [(1, 2), (3, 4)]
        cover.run(h, lambda tile: cover.DECIDED("rings=2", witness=found, cover={}),
                  out=self.out)
        self.assertEqual(check.verify(self.out, leaves="all").covered, 0)
        code, out, _ = self._command(self.out)
        self.assertEqual(code, 0)
        self.assertIn("claimed leaves with a recomputed cover: 0\n", out)

    def test_command_reads_the_ledger_once_110(self):
        self.sample()
        opened, original = [], Path.open

        def counted(path, *args, **kwargs):
            opened.append(path.name)
            return original(path, *args, **kwargs)

        with patch.object(Path, "open", counted):
            code, out, _ = self._command(self.out)
        self.assertEqual((code, opened.count("ledger.jsonl")), (0, 1))
        self.assertIn(f"backend {self.backend}, {self.h.precision_bits} bits\n", out)
        self.assertIn(sha256(self.data.read_bytes()).hexdigest(), out)

    def test_command_backend_110(self):
        self.sample()
        other = "arb" if self.backend == "stdlib" else "stdlib"
        self.assertEqual(self._command(self.out, "--backend", self.backend)[0], 0)
        code, out, err = self._command(self.out, "--backend", other)
        self.assertEqual((code, out), (1, ""))
        self.assertTrue(err.startswith("FAIL "))

    def test_command_long_precision_110(self):
        if self.backend != "stdlib":
            return  # a working precision, not a grid, on arb
        bits = 10 ** 4500  # longer than the default limit on decimal strings
        cover.run(replace(self.h, precision_bits=bits), _classify, out=self.out)
        code, out, err = self._command(self.out)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("backend stdlib, 1" + "0" * 4500 + " bits\n", out)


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
