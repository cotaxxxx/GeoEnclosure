"""Source-only checks for the builder, which is absent from the wheel."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import build_backend


class ArchiveTests(unittest.TestCase):
    def test_outputs(self):
        for build in (build_backend.build_zip, build_backend.build_wheel):
            with self.subTest(builder=build.__name__), TemporaryDirectory() as root:
                directory = Path(root) / "dist"
                directory.mkdir()
                output = directory / build(directory)
                first = output.read_bytes()
                self.assertEqual(build(directory), output.name)
                self.assertEqual(output.read_bytes(), first)

                outside = Path(root) / "outside"
                output.unlink()
                try:
                    output.symlink_to(outside)
                except (NotImplementedError, OSError) as exc:
                    self.skipTest(f"symlinks unavailable: {exc}")
                with self.assertRaises(FileExistsError):
                    build(directory)
                self.assertFalse(outside.exists())
                outside.write_bytes(b"keep")
                with self.assertRaises(FileExistsError):
                    build(directory)
                self.assertEqual(outside.read_bytes(), b"keep")
                self.assertTrue(output.is_symlink())

                other = Path(root) / "other"
                other.mkdir()
                alias = Path(root) / "alias"
                alias.symlink_to(other, target_is_directory=True)
                with self.assertRaises(FileExistsError):
                    build(alias)
                self.assertEqual(list(other.iterdir()), [])
