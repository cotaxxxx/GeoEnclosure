#!/usr/bin/env bash
# Build the interval kernel and record how it was built.  No external libraries.
set -euo pipefail
cd "$(dirname "$0")"
sha256sum -c SHA256SUMS.txt
mkdir -p build
rm -f build/BUILD.json
python3 -c 'import sys; assert sys.version_info >= (3, 10)'
compiler=${CC:-cc}
flags=(-O2 -std=c11 -D_POSIX_C_SOURCE=200809L -D_DEFAULT_SOURCE -Wall -Wextra -Werror
       -fno-fast-math -ffp-contract=off)
(
    "$compiler" --version || exit 1
    set -x
    "$compiler" "${flags[@]}" -fPIC -shared src/shadow_kernel.c -o build/libshadow_kernel.so -lm || exit 1
    set +x
    ldd build/libshadow_kernel.so || exit 1
) >build/compile.log 2>&1 || { cat build/compile.log >&2; exit 2; }
python3 -B - "$compiler" "${flags[@]}" <<'PY'
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

lib = ctypes.CDLL(str(Path("build/libshadow_kernel.so").resolve()))
lib.sk_env.restype = ctypes.c_int
env = lib.sk_env()
cpu = platform.processor()
if Path("/proc/cpuinfo").is_file():
    for entry in Path("/proc/cpuinfo").read_text().splitlines():
        if entry.startswith("model name"):
            cpu = entry.split(":", 1)[1].strip()
            break
data = dict(compiler=subprocess.check_output([sys.argv[1], "--version"], text=True).splitlines()[0],
            switches=sys.argv[2:] + ["-fPIC", "-shared", "-lm"],
            sk_env=env,
            sk_env_meaning="bit0 FLT_EVAL_METHOD==0, bit1 round-to-nearest, bit2 53-bit double, bit3 radix 2; need 15",
            library_sha256=sha("build/libshadow_kernel.so"),
            source_sha256=sha("src/shadow_kernel.c"),
            sha256sums_sha256=sha("SHA256SUMS.txt"),
            compile_log_sha256=sha("build/compile.log"),
            os=platform.platform(), machine=platform.machine(), cpu=cpu, logical_cpus=os.cpu_count(),
            python=platform.python_version())
Path("build/BUILD.json").write_text(json.dumps(data, indent=2) + "\n")
if env != 15:
    sys.exit(f"floating-point environment check failed: sk_env = {env}, need 15")
PY
cat build/BUILD.json
