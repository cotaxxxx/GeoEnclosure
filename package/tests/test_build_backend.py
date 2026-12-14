"""Source-only checks for the builder, which is absent from the wheel."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import build_backend


class ArchiveTests(unittest.TestCase):
    def test_parent_after_symlink(self):
        with TemporaryDirectory() as root:
            previous = Path.cwd()
            try:
                os.chdir(root)
                Path("real/sub").mkdir(parents=True)
                actual = Path("real/dist")
                actual.mkdir()
                try:
                    Path("link").symlink_to("real/sub", target_is_directory=True)
                except (NotImplementedError, OSError) as exc:
                    self.skipTest(f"symlinks unavailable: {exc}")
                via_link = Path("link/../dist")
                expected = set()
                for build in (build_backend.build_zip, build_backend.build_wheel):
                    with self.subTest(builder=build.__name__):
                        output = actual / build(via_link)
                        expected.add(output)
                        first = output.read_bytes()
                        self.assertEqual(build(actual), output.name)
                        self.assertEqual(output.read_bytes(), first)
                        self.assertEqual(set(actual.iterdir()), expected)
                        self.assertFalse(Path("dist").exists())
                        with patch.object(Path, "replace", side_effect=OSError("replace failed")):
                            with self.assertRaisesRegex(OSError, "replace failed"):
                                build(via_link)
                        self.assertEqual(set(actual.iterdir()), expected)
                        self.assertEqual(output.read_bytes(), first)
            finally:
                os.chdir(previous)

    def test_cleanup_on_write_failure(self):
        with TemporaryDirectory() as root:
            directory = Path(root)
            for build in (build_backend.build_zip, build_backend.build_wheel):
                with self.subTest(builder=build.__name__):
                    with patch.object(build_backend.ZipFile, "writestr",
                                      side_effect=OSError("write failed")):
                        with self.assertRaisesRegex(OSError, "write failed"):
                            build(directory)
                    self.assertEqual(list(directory.iterdir()), [])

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
