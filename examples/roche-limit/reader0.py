"""Launch the byte-for-byte preregistered reader in its original manifest context."""
import argparse
from contextlib import contextmanager
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

from reader_sources import ORIGINAL_ARCHIVE, ROOT, registered_inputs, sha

@contextmanager
def original_bundle():
    archive = ROOT / "reader0/roche-limit-check-c8ef556.tar.gz"
    if sha(archive.read_bytes()) != ORIGINAL_ARCHIVE:
        raise ValueError("reader0 archive digest")
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        with tarfile.open(archive) as tf:
            for member in tf:
                path = Path(member.name)
                if not member.isfile() or path.parts[0] != "roche-limit-check" or ".." in path.parts:
                    raise ValueError("unexpected archive member")
                dest = directory / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as out, tf.extractfile(member) as src:
                    out.write(src.read())
        base = directory / "roche-limit-check"
        subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS.txt"], cwd=base, check=True)
        yield base

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("report", type=Path)
    args = ap.parse_args()
    run, report = args.run.resolve(), args.report.resolve()
    if report.is_relative_to(run) or report.exists():
        ap.error("use a fresh report outside the registered run")
    registered_inputs(run)
    with original_bundle() as base:
        return subprocess.run([sys.executable, "-B", str(base/"reader.py"), str(run), str(report)],
                              cwd=base).returncode

if __name__ == "__main__":
    sys.exit(main())
