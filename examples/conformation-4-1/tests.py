"""Post-registration controls on synthetic inputs and archived data. No cell search."""

import ast
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import unittest
from zipfile import ZipFile

import run
from isolate import isolate, mul
from model import EulerError, check_euler

ROOT = Path(__file__).resolve().parent
PILOT = ROOT / "evidence" / "pilot.zip"


class Controls(unittest.TestCase):
    def test_registration(self):
        raw = (ROOT / "headers.jsonl").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),
                         "ea6bc039eaec29b521b66abb3ef4218d3ddcbf3cc6b3b1363d2d5e725261c1db")
        for job, line in zip(run.JOBS, raw.splitlines(keepends=True), strict=True):
            self.assertEqual(run.registered(job, run.Calls())[1], line)

    def test_public_only(self):
        for file in ("model.py", "registration.py", "run.py", "isolate.py"):
            tree = ast.parse((ROOT/file).read_text(encoding="utf-8"))
            for n in ast.walk(tree):
                if isinstance(n, ast.ImportFrom) and n.module.startswith("geoenclosure"):
                    self.assertEqual(n.module, "geoenclosure")
                    self.assertFalse(any(a.name.startswith("_") for a in n.names))
                if isinstance(n, ast.Import):
                    self.assertFalse(any("geoenclosure._" in a.name for a in n.names))

    def test_dyadic_roots_once(self):
        f = mul([-1, 2], [-1, 4], [-3, 4], [1, 2])
        positive = sorted(isolate(f, 1, 64, lambda: None))
        self.assertEqual(positive, [(q, q) for q in (Q(1,4), Q(1,2), Q(3,4))])
        self.assertEqual(isolate(f, -1, 64, lambda: None), [(Q(-1,2), Q(-1,2))])

    def test_non_dyadic(self):
        f = mul([-1,3], [-2,3])
        roots = isolate(f, 1, 64, lambda: None)
        self.assertEqual(len(roots), 2)
        for (a, b), x in zip(roots, (Q(1,3), Q(2,3))):
            self.assertTrue(a < x < b and b-a == Q(1,2**64))
        self.assertIsNone(isolate(f, 1, 0, lambda: None))

    def test_stop_euler(self):
        with self.assertRaises(EulerError):
            check_euler((1, 1, 1), "synthetic")

    def test_pilot_bytes(self):
        with ZipFile(PILOT) as z:
            self.assertEqual(len(z.namelist()), 16)
            self.assertIsNone(z.testzip())
            for name in run.KAPPAS:
                self.assertEqual(z.read(f"arb/{name}/cells.csv"), z.read(f"stdlib/{name}/cells.csv"))
                for backend in ("arb", "stdlib"):
                    prefix = f"{backend}/{name}/"
                    record = json.loads(z.read(prefix+"run.json"))
                    self.assertEqual(record["job"], ["pilot", backend, name])
                    self.assertEqual(record["cells"], 24)
                    self.assertEqual(record["beta"], run.BETA)
                    for f, digest in record["files"].items():
                        self.assertEqual(sha256(z.read(prefix+f)).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main(verbosity=2)
