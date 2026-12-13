# GeoEnclosure 0.3.0 · Angle functions

2026-12-13 · Astra · DIAGNOSTIC_ONLY · [Request](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/ea8217dc8554f6f4a4e2da1ac869b27cbf14ab75/docs/ge_tool_20261213/REQUEST_ASTRA_GE_PACKAGE_TRIG_0_3_0_20261213.md) · [Design](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/ea8217dc8554f6f4a4e2da1ac869b27cbf14ab75/docs/ge_tool_20261213/DESIGN_GE_TOOL_ADDENDUM_TRIG_20261213.md)

The writer emits `geoenclosure/0.3`. The reader checks the original grammar, package version and summary title for each of 0.1, 0.2 and 0.3. The only new probes are `sin`, `cos` and `atan` in radians. Sine and cosine accept [−1024,1024] inclusive and use `TRIG_RANGE` for a probe outside it. Arctangent has no range limit. No dependency changed. See [ledger §7](LEDGER_FORMAT.md) for the full replay rules and [API §2](API.md) for the derivation of the bounds.

## Registration and scope

[Commit 7b09283](https://github.com/cotaxxxx/GeoEnclosure/commit/7b09283d598deba58091fe943005a8cd5ba7bcac) at 2026-12-13 22:39:35 JST registered the following headers before calculation. Each file contains the Arb block followed by the stdlib block. Each line includes LF.

| File | Order within each backend | SHA-256 |
|---|---|---|
| [v03_selftests.jsonl](prereg/v03_selftests.jsonl) | Linear, arithmetic, exp/logp, angles at p = 4 and p = 32 | `e69fa6ba9ff568fd6f29acf2205109283de027e13db2ec50848c41bfce62fcaf` |
| [v03_lagrange.jsonl](prereg/v03_lagrange.jsonl) | Full, small mass, near equal | `b58e93056b250b0593cac967de395bdfb60647c9d0bf5c4f3a95de3672f8ea24` |

Only the two small mass ranges per backend were classified on the AI host. No 0.3 full run was started. The acceptance source, prior registrations and archived results are unchanged. The full run awaits audit and authorization on the research PC.

All changes are under `package/`. Besides the two registrations, the files are as follows.

- `geoenclosure/_trig.py` supplies certified bounds and the shared critical-point test. `geoenclosure/enclose.py` exposes the three calls.
- `geoenclosure/_probes.py`, `geoenclosure/check.py` and `geoenclosure/ledger.py` implement the versioned grammar, evaluation and replay. `geoenclosure/__init__.py` and `pyproject.toml` set version 0.3.0.
- `geoenclosure/selftest.py` checks the registered fixtures, including all three ledger versions.
- `README.md`, `API.md` and `LEDGER_FORMAT.md` describe the new version. The guide retains trial items 5–12 from [b5cd26f](https://github.com/cotaxxxx/GeoEnclosure/commit/b5cd26f003ff464b86fa157fb08c15423c42ef6c) and includes an equation in radians.
- `STAGE_TRIG.md`, `evidence/stage_trig/selftest.txt` and `evidence/stage_trig/ledgers.zip` record the results.

## Self-tests

The [test log](evidence/stage_trig/selftest.txt) records **50 tests per invocation, 16 invocations, all with exit status 0 and FAILURES 0**. These cover the previous 38 cases and 12 additions. Arb used python-flint 0.9.0 with FLINT 3.6.0. The source, ZIP and wheel ran via `PYTHONPATH` and `python -BS` outside the source directory, except for the final isolated example.

| Source | CPython | Backend | Invocations |
|---|---|---|---:|
| Source tree | 3.10.22, 3.11.18, 3.12.16, 3.13.5 | stdlib alone and Arb | 8 |
| ZIP only | Same four | auto selected stdlib | 4 |
| ZIP with flint | 3.13.5 | Arb | 1 |
| Wheel on the import path | 3.13.5 | stdlib alone and Arb | 2 |
| ZIP via README `python -I` example | 3.13.5 | stdlib | 1 |

The tests check exact points, monotonicity, interior extrema of both signs, zero on a boundary, multiple periods, both limits, states and propagation, arity, replay tampering and rejection of new syntax even behind an invalid left operand in older records. Adjacent multiples of 2^−256 bracket ±π/2 and ±π. At 640 bits both immediately adjacent exterior intervals stay strictly inside (−1,1) in the image while the straddling interval reaches the required extremum. A 4-bit Arb check also distinguishes a rounded endpoint above 1 from a true maximum.

## Numerical checks

For `stdlib`, bound each alternating series with outward integer rounding and the first omitted magnitude. Halve and reconstruct sine and cosine by double angles. Use reciprocal and π/4 identities for arctangent. For nonzero rational inputs refine L < 2^w f(q) < H until `L // D == (H-1) // D` with D = 2^(w−p). This fixes both grid endpoints. Zero is exact. On both backends refine Machin bounds for π until the first and last integer multiples of π/2 in the input are determined. Their residues modulo 4 decide the extrema. The test has its own precision and handles 0 exactly.

For each p in {2, 4, 32, 128, 257} and integer i from −128 through 128, take q from 8i, 2048i/257 and (2i+1)/259, skipping zero. For atan also use ±2^4096. At 2,304 bits, form an independent Arb reference `v = arb(fmpq(n,d))` for q = n/d. Require `(getattr(v, name)() * (1 << p)).floor().unique_fmpz()` to return an integer k. Compare both rational endpoints from the public stdlib call with k/2^p and (k+1)/2^p.

| Reference comparison | Agreed | Mismatches |
|---|---:|---:|
| sin | 3,845 | 0 |
| cos | 3,845 | 0 |
| atan | 3,855 | 0 |
| Total grid pairs | 11,545 | 0 |

Independently, for every nonzero integer j from −651 through 651 and m in {32, 256, 1024}, use Arb at 2,304 bits to determine the unique floor of 2^m jπ/2. Test the enclosing grid interval and its two immediate neighbors with the shared rational containment routine for both functions. Only the middle interval can contain the point, and the residue of j selects the function and extremum. All **23,436** comparisons agreed. Neither numerical comparison counts as cross-backend ledger replay.

## Worked Example 1

All six header lines matched the registered bytes before the small runs. Each result covers its entire closed mass interval. Each category shows **leaf count / leaf fraction / volume fraction**. Each run used one call and had nine exact interval matches. Each leaf line was identical to its counterparts from 0.1 and 0.2.

| Backend | Closed μ interval | Result | Claimed | Excluded | Undecided |
|---|---|---|---|---|---|
| Arb | [1/10000, 1/8192] | `roots=5` | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |
| Arb | [63/128, 1/2] | `roots=5` | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |
| stdlib | [1/10000, 1/8192] | `roots=5` | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |
| stdlib | [63/128, 1/2] | `roots=5` | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |

The [archive](evidence/stage_trig/ledgers.zip) includes these four pairs and four one-leaf angle fixtures at p = 4 and p = 32. The latter use a synthetic classifier returning `UNDECIDED / SIGN`. Their claimed, excluded and undecided shares by both count and volume are 0, 0 and 1. Each has 12 interval matches and six state matches. A matching state supplies no mathematical evidence.

To reproduce only the small cases, run from `package/` with the registered FLINT versions and fresh output paths.

```python
from hashlib import sha256
from pathlib import Path
from geoenclosure import check, cover, ledger
from acceptance.lagrange import problem

raw = Path("prereg/v03_lagrange.jsonl").read_bytes()
cases = list(problem.cases())
if sha256(raw).hexdigest() != "b58e93056b250b0593cac967de395bdfb60647c9d0bf5c4f3a95de3672f8ea24":
    raise ValueError("Registration digest mismatch")
if raw != b"".join(ledger.header_bytes(h) for name, h in cases):
    raise ValueError("Header mismatch")
for name, h in cases:
    if name.endswith("-full"):
        continue
    out = Path("stage-trig-smoke") / name
    summary = cover.run(h, problem.classify, out=out)
    report = check.verify(out, leaves=[0], backend=h.backend)
    print(name, summary.breakdown, report.replay, summary.ledger_sha256)
```

## Read-only compatibility checks

The ledger §7 tables reproduced all 16 rows on each backend. The six §8 variants reproduced the specified hashes, summary bytes and replay outcomes. The following archived pairs passed structural verification and replay of **every leaf**. No old classifier was run for these checks.

| Format and archive | Pairs | Leaves | Interval matches | State matches |
|---|---:|---:|---:|---:|
| 0.1 [stage 4](evidence/stage4/ledgers.zip) | 40 | 52 | 324 | 0 |
| 0.1 [full acceptance](https://github.com/cotaxxxx/GeoEnclosure/tree/a1b969a03ced50856a919c8c3d4f207f9f4fecf7/package/evidence/acceptance_full) | 4 | 8,194 | 49,170 | 0 |
| 0.2 [stage E](evidence/stage_e/ledgers.zip) | 6 | 6 | 48 | 12 |
| 0.3 [this stage](evidence/stage_trig/ledgers.zip) | 8 | 8 | 84 | 24 |

## Timing and builds

On the AI host (AMD EPYC 9V74, Linux x86-64, CPython 3.13.5), use preconstructed arguments in `enclose.precision(128, backend="stdlib")`. Each time is the median of seven batch means from `timeit.repeat(lambda: f(x), number=2000, repeat=7)` with the normal π cache. The input, refinement and host load affect the cost.

| Call | Median µs per call |
|---|---:|
| `sin(point(1))` | 20.51 |
| `sin(interval(1, 2))` | 44.23 |
| `sin(point(1024))` | 45.36 |
| `cos(point(1))` | 19.43 |
| `atan(point(1))` | 5.44 |

Running `python -BS build_backend.py` produced identical ZIP and wheel bytes on CPython 3.11.18 and 3.13.5. All distributed source files were compared byte for byte and the wheel's RECORD digests were checked.

| File | SHA-256 |
|---|---|
| `LEDGER_FORMAT.md` | `764f002a7d258c1d248b7874d750a9d3ca20c553a4d7b8b9ac6b1fa204143e24` |
| `API.md` | `b40082e228ef4b0659772aa6fa4faebde8cbad1b2fbd0916c2fb13d5a4e55a43` |
| `README.md` | `8e17a16897cece5e62c776e08e6f8dd716a2b6f211658aa565caba1d12127c81` |
| `geoenclosure-0.3.0-py3-none-any.whl` | `54748eb822f584a6563d96c9c90aa544ad058ad7166d0c4b4b10c45ad6ee6406` |
| `geoenclosure-0.3.0.zip` | `8737db29196411b5364944914350c471026b67bdb3efdba735d6581b6bf8157e` |
| `evidence/stage_trig/ledgers.zip` | `5a76b886e2259a5b654bb24430356f7b58d3a47034d1875e2658accfb2bd413c` |
| `evidence/stage_trig/selftest.txt` | `40c2ec458ae966cc3b57da1cae4198cfcfdac1557d10205bb4c4a08d16f86589` |
