"""Dependency-free PEP 517 wheel builder and reproducible offline ZIP."""

import base64
import csv
from hashlib import sha256
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

from geoenclosure import __version__
from geoenclosure._core import PIN

ROOT = Path(__file__).resolve().parent
BASE = f"geoenclosure-{__version__}"
INFO = BASE + ".dist-info"


def _files():
    return {f"geoenclosure/{src.name}": src.read_bytes()
            for src in sorted((ROOT / "geoenclosure").glob("*.py"))}


def _license_bytes():
    # The offline ZIP places the repository's LICENSE beside this builder.
    path = ROOT / "LICENSE"
    if not path.is_file():
        path = ROOT.parent / "LICENSE"
    return path.read_bytes()


def _archive(path, files):
    if path.parent.is_symlink() or path.is_symlink():
        raise FileExistsError(f"refusing symbolic link in build output: {path}")
    # Resolve symlink/.. on the filesystem before tempfile can collapse it lexically.
    directory = path.parent.resolve(strict=True)
    path = directory / path.name
    # Never open the destination for writing. Replace its directory entry only
    # after closing the new archive, even on a repeat build.
    with TemporaryDirectory(dir=directory) as staging:
        new = Path(staging) / path.name
        with ZipFile(new, "x") as archive:
            for name, data in files.items():
                info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, data)
        new.replace(path)
    return path.name


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    files = _files()
    files[INFO + "/METADATA"] = (
        "Metadata-Version: 2.4\nName: geoenclosure\n"
        f"Version: {__version__}\n"
        "Summary: Diagnostic interval covers with exact rational ledgers\n"
        "License-Expression: MIT\nLicense-File: LICENSE\n"
        "Requires-Python: >=3.10\nProvides-Extra: arb\n"
        f'Requires-Dist: python-flint=={PIN}; extra == "arb"\n\n'
    ).encode("ascii")
    files[INFO + "/WHEEL"] = (
        b"Wheel-Version: 1.0\nGenerator: geoenclosure\n"
        b"Root-Is-Purelib: true\nTag: py3-none-any\n"
    )
    files[INFO + "/licenses/LICENSE"] = _license_bytes()
    record = io.StringIO(newline="")
    rows = csv.writer(record, lineterminator="\n")
    for name, data in files.items():
        digest = base64.urlsafe_b64encode(sha256(data).digest()).rstrip(b"=").decode("ascii")
        rows.writerow([name, "sha256=" + digest, len(data)])
    rows.writerow([INFO + "/RECORD", "", ""])
    files[INFO + "/RECORD"] = record.getvalue().encode("ascii")
    return _archive(Path(wheel_directory) / (BASE + "-py3-none-any.whl"), files)


def build_zip(directory):
    files = _files()
    files["LICENSE"] = _license_bytes()
    for name in ("README.md", "API.md", "LEDGER_FORMAT.md", "CHANGELOG.md", "pyproject.toml",
                 "build_backend.py", "timing.py", "ESTIMATE_STAGE2.md"):
        files[name] = (ROOT / name).read_bytes()
    for src in sorted((ROOT / "prereg").glob("*.jsonl")):
        files["prereg/" + src.name] = src.read_bytes()
    return _archive(directory / (BASE + ".zip"), files)


if __name__ == "__main__":
    output = ROOT / "dist"
    output.mkdir(exist_ok=True)
    for build in (build_zip, build_wheel):
        name = build(output)
        print(sha256((output / name).read_bytes()).hexdigest(), name)
