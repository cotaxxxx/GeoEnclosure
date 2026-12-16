"""Post-trial checks limited to the 24 registered cells. No classifier calls."""
import csv
import json
from pathlib import Path
from shutil import copytree
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "package")]
from declarations import GRID, smoke_cells
from records import line
from rules import InvariantError, classify_band, crossings, invariant, pair
from verify import verify

DATA = HERE / "evidence"


class Checks(unittest.TestCase):
    def test_seam(self):
        up, down = (1, 1), (-1, 0)
        # One root at the common end, another in the interior.
        self.assertEqual(crossings([up, 1, down, down, -1, up]), [1, 1, 0])
        self.assertEqual(crossings([down, 1, down]), [0, 0, 0])
        self.assertIsNone(crossings([up, down, 1]))
        with self.assertRaises(InvariantError):
            crossings([1, -1])

    def test_strict_signs(self):
        for d in (-4*GRID, 0):
            self.assertIsNone(classify_band("f", [0, 0, d, d]))
        for p in (0, 4*GRID):
            self.assertIsNone(classify_band("1:0", [0, 0, p, p]))
        self.assertIsNone(classify_band("B", [0, 0, GRID, GRID, -1, 0]))
        self.assertEqual(classify_band("B", [0, 0, GRID, GRID, -7, -1]), (1, 0))

    def test_abort(self):
        for counts in ([1, 0, 0, 1, 1, 0], [1, 1, 0, 0, 1, 0]):
            with self.assertRaises(InvariantError):
                invariant(counts)
        plain = {"f": [1, 1, 0], "B": [0, 0, 0], "1:0": [2, 2, 0]}
        with self.assertRaises(InvariantError):
            pair({**plain, "B": [1, 0, 0]})
        with self.assertRaises(InvariantError):
            pair({**plain, "0:1": [1, 0, 0], "1:1": [0, 1, 0]})

    def test_backends(self):
        for model in ("main", "check"):
            a, b = (DATA/(model+"_"+k) for k in ("arb", "stdlib"))
            self.assertEqual((a/"cells.csv").read_bytes(), (b/"cells.csv").read_bytes())
            self.assertEqual((a/"angles.jsonl").read_bytes().splitlines()[1:],
                             (b/"angles.jsonl").read_bytes().splitlines()[1:])

    def test_control_only_on_smoke(self):
        with (DATA/"check_stdlib"/"cells.csv").open(newline="") as inp:
            rows = list(csv.reader(inp))[1:]
        self.assertEqual(tuple((int(r[0]), int(r[1])) for r in rows), smoke_cells())
        for i, j, status, *data in rows:
            lo = int(i)**2 + int(j)**2
            hi = (int(i)+1)**2 + (int(j)+1)**2
            if lo == 0 or lo <= 64**2 <= hi:
                self.assertEqual(status, "UNDECIDED")
                self.assertEqual(data[:-1], [""]*6)
            else:
                self.assertEqual(status, "COUNTED")
                orbit = [1, 1, 0] if hi < 64**2 else [0, 1, 1]
                self.assertEqual(list(map(int, data[:-1])), [1, 1, 0]+orbit)

    def test_changed_terminal_witness(self):
        # Bypass the outer digest check to exercise numerical replay itself.
        with TemporaryDirectory() as tmp:
            dest = Path(tmp)/"case"
            copytree(DATA/"main_stdlib", dest)
            path = dest/"angles.jsonl"
            rows = path.read_bytes().splitlines(keepends=True)
            first = json.loads(rows[1])
            first["attempts"][0]["circles"][0]["bands"][0][2] -= 1
            rows[1] = line(first)
            path.write_bytes(b"".join(rows))
            with self.assertRaisesRegex(InvariantError, "angular witness mismatch"):
                verify(dest)


if __name__ == "__main__":
    unittest.main()
