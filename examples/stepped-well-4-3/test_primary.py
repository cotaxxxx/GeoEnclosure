"""Checks at registered corners and synthetic tests of the stopping rules."""

import unittest

from geoenclosure import cover, enclose as en, read

from phase import (InconsistentCount, Rows, classifier, count_from_wronskian,
                   endpoint, evaluate, nodes)
from registration import (BACKENDS, BITS, FIELDS, MODELS, check_registration,
                          make_header, pilot_cells)
from run import overlaps


def sine_quotient(delta, length):
    """S(delta) including the removable singularity, for the test only."""
    sign = read.sign(delta)
    if sign == read.Sign.EXACT_ZERO:
        return length
    g = en.sqrtp(abs(delta))
    z = g * length
    if sign == read.Sign.CONTAINS_ZERO:
        # Taylor remainder for sin(z)/z and sinh(z)/z, with continuous value 1.
        err = en.sq(z) * en.exp(z) / en.point(6)
        return length * (en.point(1) + en.interval(-1, 1) * err)
    if sign == read.Sign.POS:
        return en.sin(z) / g
    return (en.exp(z) - en.exp(-z)) / (en.point(2) * g)


def propagate(R, w, sigma):
    """Shoot through both halves to the right wall using the unscaled quotients."""
    one, two = en.point(1), en.point(2)
    length = R / two
    energy = en.sq(w)
    y, dy = one, en.point(0)
    for delta in (energy, energy - en.point(sigma)):
        z = length * en.sqrtp(abs(delta))
        if read.sign(delta) == read.Sign.NEG:
            c = (en.exp(z) + en.exp(-z)) / two
        else:
            c = en.cos(z)
        s = sine_quotient(delta, length)
        y, dy = c * y + s * dy, c * dy - delta * s * y
    return dy + en.sqrtp(one - energy) * y


class Tests(unittest.TestCase):
    def test_headers(self):
        check_registration()

    def test_periods_and_upper_cut(self):
        for backend in BACKENDS:
            with en.precision(BITS, backend=backend):
                pi = en.point(4) * en.atan(en.point(1))
                self.assertEqual(nodes(en.point(0), "+", pi), 0)
                self.assertEqual(nodes(en.point(3), "-", pi), 1)
                self.assertEqual(nodes(en.point(4), "-", pi), 1)
                self.assertEqual(nodes(en.point(8), "-", pi), 3)
                self.assertIsNone(nodes(pi, "-", pi))
                self.assertIsNone(nodes(en.point(1), "0", pi))
        for m in range(7):
            self.assertEqual(count_from_wronskian(m, "0"), m)
            self.assertIsNone(count_from_wronskian(m, "?"))
            self.assertEqual(count_from_wronskian(m, "-" if m % 2 else "+"), m)
            self.assertEqual(count_from_wronskian(m, "+" if m % 2 else "-"), m + 1)

    def test_near_zero(self):
        for backend in BACKENDS:
            with en.precision(BITS, backend=backend):
                length = en.point(8)
                self.assertEqual(sine_quotient(en.point(0), length).bounds(), (8, 8))
                enclosure = sine_quotient(en.interval("-1/4096", "1/4096"), length)
                lo, hi = enclosure.bounds()
                self.assertLess(lo, 8)
                self.assertGreater(hi, 8)
                for value in ("-1/4096", "0", "1/4096"):
                    a, b = sine_quotient(en.point(value), length).bounds()
                    self.assertLessEqual(lo, a)
                    self.assertLessEqual(b, hi)

    def test_registered_corners(self):
        for backend in BACKENDS:
            with en.precision(BITS, backend=backend):
                branches = set()
                for model, sigma in MODELS.items():
                    for key in pilot_cells():
                        header = make_header(model, backend, key)
                        region = header.domain
                        values = evaluate(header.problem.probes, region)
                        pi = values[0]
                        for side in (0, 1):
                            start = 1 + side * len(FIELDS)
                            args = values[start:start + len(FIELDS)]
                            v = dict(zip(FIELDS, args, strict=True))
                            corner = endpoint(args, pi, tuple(pair[side] for pair in region.bounds))
                            branches.add(corner.branch)
                            R, w = v["R"], v["w"]
                            if corner.branch == "axis":
                                self.assertEqual(corner.count, 0)
                                continue
                            residual = propagate(R, w, sigma)
                            if corner.branch != "zero":
                                residual = residual * en.sqrtp(abs(v["d"]))
                            self.assertIsNotNone(en.clip(residual, v["F" + corner.branch]))
                            if model == "flat" and w.bounds() == (1, 1):
                                n = corner.count
                                self.assertIsNotNone(n)
                                self.assertEqual(read.sign(R - en.point(n - 1) * pi), read.Sign.POS)
                                self.assertEqual(read.sign(R - en.point(n) * pi), read.Sign.NEG)
                self.assertEqual(branches, {"axis", "zero", "minus", "plus"})

    def test_monotonicity_with_skipped_cells(self):
        rows = Rows()
        rows.add((20, 63), 3)
        rows.add((8, 63), None)
        rows.add((4, 63), 0)
        rows.add((24, 62), 1)
        with self.assertRaises(InconsistentCount):
            rows.add((28, 63), 2)
        with self.assertRaises(InconsistentCount):
            rows.add((6, 63), 4)
        self.assertTrue(overlaps(("0", "1/4"), ("1/4", "1")))
        self.assertFalse(overlaps(("0", "1/4"), ("1/3", "1")))

    def test_grid_route(self):
        # Only the outer path to one pilot cell. No production search.
        target = (12, 63)
        h = make_header("step", "arb")
        result = {}
        visit = classifier(h, result, Rows())
        region = h.domain
        for level in range(12):
            axis = level % 2
            self.assertEqual(visit(region), cover.SPLIT(axis))
            region = region.split(axis)[(target[axis] >> (5 - level // 2)) & 1]
        self.assertEqual(region, make_header("step", "arb", target).domain)
        self.assertEqual(result, {})


if __name__ == "__main__":
    unittest.main()
