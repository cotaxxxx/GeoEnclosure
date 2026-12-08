#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null 2>&1; then
    echo 'STOP: Python 3.10+ is required; install nothing automatically.' >&2
    exit 2
fi
mkdir -p build
rm -f build/BUILD.json
python3 -I -B build_bundle.py >build/BUILD.log 2>&1 || {
    cat build/BUILD.log >&2
    exit 2
}
cat build/BUILD.log
