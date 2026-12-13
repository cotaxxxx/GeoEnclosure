#!/bin/sh
set -eu
export LC_ALL=C
mkdir -p build
for unit in tests primary; do
    g++ -std=c++20 -O2 -fno-fast-math -ffp-contract=off -frounding-math \
        -Wall -Wextra -Wpedantic -Werror "$unit.cpp" -o "build/$unit"
done
