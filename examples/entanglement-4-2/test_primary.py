"""Small checks. No production cover and no external reference results."""

import unittest
from fractions import Fraction as Q
from itertools import permutations, product
from unittest.mock import patch

from geoenclosure import box, cover, enclose as en

import classify
from registration import (BACKENDS, BITS, GRID, MAX_DEPTH, MODELS,
                          check_registration, make_header, pilot_cells, probes)
from run import compare

X = ((0, 1), (1, 0))
IY = ((0, 1), (-1, 0))  # i times the Pauli Y matrix
Z = ((1, 0), (0, -1))


def determinant(matrix):
    n = len(matrix)
    total = Q(0)
    for perm in permutations(range(n)):
        inversions = sum(x > y for i, x in enumerate(perm) for y in perm[i + 1:])
        term = (-1) ** inversions
        for i, j in enumerate(perm):
            term *= matrix[i][j]
        total += term
    return total


def direct(model, p, q):
    """Reference from projectors, partial transpose and Pauli traces, at a point."""
    bell = (1, 0, 0, 1)
    noise = (1, 0, 1, 0) if model == "plus0" else (0, 1, 0, 0)
    rho = [[p * bell[i] * bell[j] / 2
            + (1 - p) * (q * noise[i] * noise[j] / sum(noise)
                         + (1 - q) * (i == j) / 4)
            for j in range(4)] for i in range(4)]
    pt = [[rho[2 * (i // 2) + j % 2][2 * (j // 2) + i % 2]
           for j in range(4)] for i in range(4)]

    def trace(left, right):
        # A single Y has zero trace against this real symmetric rho.
        if (left is IY) != (right is IY):
            return Q(0)
        factor = -1 if left is IY else 1
        return factor * sum(rho[i][j] * left[j // 2][i // 2] * right[j % 2][i % 2]
                            for i, j in product(range(4), repeat=2))

    pauli = (X, IY, Z)
    t = [[trace(a, b) for b in pauli] for a in pauli]
    u = [[sum(row[i] * row[j] for row in t) for j in range(3)] for i in range(3)]
    s = sum(u[i][i] for i in range(3)) - 1
    w = [[u[i][j] - (i == j) * s for j in range(3)] for i in range(3)]
    indices = ((0,), (1,), (2,), (0, 1), (0, 2), (1, 2), (0, 1, 2))
    return (determinant(pt), *(determinant([[w[i][j] for j in ix] for i in ix])
                               for ix in indices))


class PrimaryTests(unittest.TestCase):
    def test_registration(self):
        check_registration()

    def test_projectors(self):
        for model, backend in product(MODELS, BACKENDS):
            with en.precision(BITS, backend=backend):
                for i, j in pilot_cells():
                    for a, b in ((0, 0), (2, 0), (0, 2), (2, 2), (1, 1)):
                        p, q = Q(2 * i + a, 2 * GRID), Q(2 * j + b, 2 * GRID)
                        reference = direct(model, p, q)
                        axes = en.point(str(p)), en.point(str(q))
                        actual = classify.evaluate(probes(model), axes)
                        for x, y in zip(actual, reference, strict=True):
                            lo, hi = (Q(str(v)) for v in x.bounds())
                            self.assertLessEqual(lo, y)
                            self.assertLessEqual(y, hi)
                            if backend == "stdlib":
                                self.assertEqual(lo, hi)

    def test_strictness_and_stop(self):
        self.assertEqual(classify.certificate("+???????"), "SEP")
        self.assertEqual(classify.certificate("-+??+??+"), "ENT")
        self.assertEqual(classify.certificate("-????-??"), "BELL")
        for signs in ("0+++++++", "?+++++++", "-+++0+++", "-++++++?"):
            self.assertIsNone(classify.certificate(signs))
        for signs in ("+?????-?", "-+-+++++"):
            with self.assertRaises(classify.Contradiction):
                classify.certificate(signs)

    def test_grid_path_to_one_registered_cell(self):
        # Walk only the 12 outer splits leading to the pilot cell (21,0).
        for backend in BACKENDS:
            header = make_header("plus0", backend)
            region = header.domain
            result = {}
            decide = classify.classifier(header, result)
            for level in range(12):
                axis = level % 2
                self.assertEqual(decide(region), cover.SPLIT(axis))
                bit = ((21, 0)[axis] >> (5 - level // 2)) & 1
                region = region.split(axis)[bit]
            self.assertEqual(classify.cell_index(region), (21, 0))
            self.assertEqual(result, {})

    def test_inner_tree_and_limits(self):
        with en.precision(BITS, backend="stdlib"):
            cell = box.Box([(0, "1/64"), (0, "1/64")])
            positive = (en.point(1),) * 8
            entangled = (en.point(-1),) + positive[1:]
            open_box = (en.interval(-1, 1),) + positive[1:]
            with patch.object(classify, "evaluate", side_effect=[open_box, positive, positive]):
                result = classify.solve_cell(cell, ())
                self.assertEqual(result.label, "SEP")
                self.assertEqual([path for path, _ in result.visits], ["", "0", "1"])
            with patch.object(classify, "evaluate", side_effect=[open_box, positive, entangled]):
                self.assertEqual(classify.solve_cell(cell, ()).reason, "BOUNDARY")
            with patch.object(classify, "evaluate", return_value=open_box):
                result = classify.solve_cell(cell, ())
                self.assertEqual(result.reason, "DEPTH")
                self.assertEqual(result.depth, MAX_DEPTH)
                self.assertEqual(len(result.visits), MAX_DEPTH + 1)
                with patch.object(classify, "MAX_TESTS", 2):
                    result = classify.solve_cell(cell, ())
                    self.assertEqual(result.reason, "INNER_LIMIT")
                    self.assertEqual(len(result.visits), 2)

    def test_backend_difference_is_reported(self):
        left = classify.Result("SEP", "ANSWER", (), ())
        right = classify.Result(None, "DEPTH", (), ())
        differences = compare("example", {(0, 0): left}, {(0, 0): right})
        self.assertEqual(len(differences), 1)
        self.assertIn("status, label, reason", differences[0])


if __name__ == "__main__":
    unittest.main()
