#!/usr/bin/env python3
"""Hash/syntax preflight and artificial checks; no physical computation."""
import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if sys.version_info < (3, 10):
        raise RuntimeError("STOP: Python 3.10+ is required; dependencies are not installed automatically")
    files = {}
    for line in (ROOT/"SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ", 1)
        relative = Path(name)
        if (relative.is_absolute() or ".." in relative.parts or name in files
                or (ROOT/relative).is_symlink() or len(expected) != 64):
            raise RuntimeError("invalid bundle checksum entry")
        actual = digest(ROOT/relative)
        if actual != expected:
            raise RuntimeError("SHA-256 mismatch: "+name)
        files[name] = actual
    required = {"PLAN_INPUTS.json", "MANIFEST.json", "run_case.py", "run_comparison.py",
                "verify_certificate.py", "synthetic_checks.py", "src/intervals.py",
                "src/problem.py", "src/certificates.py", "src/ledger.py"}
    if not required <= files.keys():
        raise RuntimeError("required registered source missing from checksum list")
    for name in files:
        if name.endswith(".py"):
            ast.parse((ROOT/name).read_text(encoding="utf-8"), filename=name)
    # Synthetic-only executable. It cannot select a production mode.
    child = subprocess.run([sys.executable, "-I", "-B", str(ROOT/"synthetic_checks.py")],
                           cwd=ROOT, text=True, capture_output=True, timeout=30, check=False)
    (ROOT/"build/SYNTHETIC_STDOUT.json").write_text(child.stdout, encoding="utf-8")
    (ROOT/"build/SYNTHETIC_STDERR.log").write_text(child.stderr, encoding="utf-8")
    if child.returncode != 0:
        raise RuntimeError("artificial check failed: "+child.stderr[-3000:])
    report = json.loads(child.stdout)
    if (report.get("status") != "PASS" or report.get("scope") != "ARTIFICIAL_ONLY"
            or report.get("production_evaluations") != 0):
        raise RuntimeError("unexpected artificial-check receipt")
    cpu = platform.processor()
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        for line in cpuinfo.read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    receipt = {
        "schema": 1, "status": "PASS", "role": "INDEPENDENT_CHECK",
        "evidence_grade": "DIAGNOSTIC_ONLY", "local_validation": "ARTIFICIAL_ONLY",
        "production_evaluations": 0, "research_pc_used": False,
        "input_sha256": files["PLAN_INPUTS.json"],
        "manifest_sha256": digest(ROOT/"SHA256SUMS.txt"),
        "manifest_json_sha256": files["MANIFEST.json"],
        "source_sha256": {name: value for name, value in files.items() if name.endswith((".py", ".sh"))},
        "synthetic_report_sha256": digest(ROOT/"build/SYNTHETIC_STDOUT.json"),
        "python_version": platform.python_version(), "python_implementation": platform.python_implementation(),
        "os": platform.platform(), "cpu": cpu, "logical_cpus": os.cpu_count(),
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "runtime_dependencies": "Python 3.10+ standard library only",
    }
    (ROOT/"build/BUILD.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True)+"\n")
    print(json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
