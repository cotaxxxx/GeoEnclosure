# GeoEnclosure 0.2.0 · Stage E

2026-12-13 · Astra · DIAGNOSTIC_ONLY · [Design addendum](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/af81e18ae1bfbd555ccd5fe82140c812dd443e69/docs/ge_tool_20261213/DESIGN_GE_TOOL_ADDENDUM_EXP_LOG_20261213.md)

The writer emits `geoenclosure/0.2`. The reader validates the recorded version pair before replay, including the version in the summary title. Format 0.1 retains its original grammar and title. [Ledger §7](LEDGER_FORMAT.md) specifies the two unary probes, state propagation and exact replay examples. [API §2](API.md) gives the integer bounds, series tails and grid-floor test used by `stdlib`. No dependency changed.

## Registration and scope

[Commit 5398d95](https://github.com/cotaxxxx/GeoEnclosure/commit/5398d953e03b2ce00398bef46d33e48497412928) at 2026-12-13 21:31:57 JST registered the following headers before calculation. Both collections put Arb first and stdlib second, with three lines per backend. Each line includes LF.

| File | Order within each backend | SHA-256 |
|---|---|---|
| [v02_selftests.jsonl](prereg/v02_selftests.jsonl) | Linear example, operations, exp/logp | `d7b89be6c79787a3a4c2c6364b2b68acabd94723d7506b51090737b38010dabb` |
| [v02_lagrange.jsonl](prereg/v02_lagrange.jsonl) | Full, small mass, near equal | `3381ac644561862505c7ca26c85eaaa5ccc71642497c91faaf7fca1fcaf6ed58` |

Only the two small mass ranges were classified on the AI host. No full run was started. The original acceptance definitions, classifiers, registrations and evidence remain unchanged. The full-range rerun belongs on the research PC after authorization. Stage E stops for audit.

## Self-tests and additional checks

The [test log](evidence/stage_e/selftest.txt) records 38 tests per invocation, including all 30 previous cases and eight additions. All 15 invocations ended with `FAILURES 0` and exit status 0. Arb used python-flint 0.9.0 and FLINT 3.6.0. The ZIP and wheel were tested from outside the source directory via `PYTHONPATH` and `python -BS`.

| Source | CPython | Backends | Invocations |
|---|---|---|---:|
| Source tree | 3.10.22, 3.11.18, 3.12.16, 3.13.5 | stdlib alone and Arb | 8 |
| ZIP only, no flint | Same four | auto selected stdlib | 4 |
| ZIP plus flint | 3.13.5 | Arb | 1 |
| Wheel on the import path | 3.13.5 | stdlib alone and Arb | 2 |

The added cases cover exact points, monotonicity, both limits, invalid inputs, expressions near a grid boundary, nested state propagation, replay tampering, arity, legacy replay and legacy rejection. The boundary probes straddle ln(2) and exp(1) with adjacent multiples of 2^−256. The tests also check inputs within 2^−500 of 0 or 1 on stdlib.

A separate numerical check used a 2,304-bit Arb enclosure of each exact rational input via `arb(fmpq(...))`. For each p in {2, 4, 32, 128, 257}, require a unique floor of the scaled reference interval and compare **both** rational endpoints to the stdlib result. For integer i from −128 through 128, the exp inputs were 8i, 8i·256/257 and (2i+1)/259. The logp inputs were 2^(32i), 2^(32i)·256/257 and (257+i)/257. Exclude the exact values exp(0) and ln(1) checked separately. All 3,845 comparisons per operation agreed. This check uses Arb only as an external reference. It gives no cross-backend ledger replay credit.

## Worked Example 1

All registered bytes were matched before the small runs. Each row represents one independent domain. The three columns show **leaf count / leaf fraction / volume fraction**. Each row took one outer call. All nine observations per leaf replayed exactly. Each leaf line matched its 0.1 counterpart byte for byte.

| Backend | Closed μ interval | Answer | Claimed | Excluded | Undecided |
|---|---|---|---|---|---|
| Arb | [1/10000, 1/8192] | `roots=5` | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |
| Arb | [63/128, 1/2] | `roots=5` | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |
| stdlib | [1/10000, 1/8192] | `roots=5` | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |
| stdlib | [63/128, 1/2] | `roots=5` | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 |

The [ledger archive](evidence/stage_e/ledgers.zip) includes these four pairs and two synthetic `exp-log-*` pairs. The synthetic classifier returns `UNDECIDED / SIGN` for its single leaf on each backend. Its claimed, excluded and undecided fractions by both count and volume are 0, 0 and 1. Each replay has six interval matches and six state matches. A matching state supplies no evidence.

To reproduce just the small mass cases, run from `package/` with the recorded FLINT versions and a fresh output directory. The code explicitly skips both full cases.

```python
from hashlib import sha256
from pathlib import Path
from geoenclosure import check, cover, ledger
from acceptance.lagrange import problem

raw = Path("prereg/v02_lagrange.jsonl").read_bytes()
cases = list(problem.cases())
if sha256(raw).hexdigest() != "3381ac644561862505c7ca26c85eaaa5ccc71642497c91faaf7fca1fcaf6ed58":
    raise ValueError("Registration digest mismatch")
if raw != b"".join(ledger.header_bytes(h) for name, h in cases):
    raise ValueError("Header mismatch")
for name, h in cases:
    if name.endswith("-full"):
        continue
    out = Path("stage-e-smoke") / name
    summary = cover.run(h, problem.classify, out=out)
    report = check.verify(out, leaves=[0], backend=h.backend)
    print(name, summary.breakdown, report.replay, summary.ledger_sha256)
```

## Read-only compatibility checks

- Both 0.1 and 0.2 examples in ledger §8 matched their ledger hashes and summaries on both backends. The four pairs of nested and direct observations in §7 matched the 32-bit fixtures.
- All 40 [stage 4 ledgers](evidence/stage4/ledgers.zip) passed verification with all 52 leaves replayed.
- The four [archived full ledgers](https://github.com/cotaxxxx/GeoEnclosure/tree/a1b969a03ced50856a919c8c3d4f207f9f4fecf7/package/evidence/acceptance_full) passed structural verification including exact accounting, original SHA-256 and summary bytes without FLINT. In each of `r1-full` and `r2-full`, the six probes at each of leaves 0, 2048 and 4095 also matched with Arb. No full ledger was regenerated. These checks do not rerun classification.

## Timing on the AI host

CPython 3.13.5, Linux x86-64, AMD EPYC 9V74, `stdlib`, p = 128. Each value is the median of seven batch means from `timeit.repeat(lambda: f(x), repeat=7, number=n)` inside `enclose.precision(128, backend="stdlib")`. Construct x before starting the timer. Each call includes the returned interval. Costs vary with the argument, bit sizes, refinement and host load.

| Public call | n per batch | Median µs per call |
|---|---:|---:|
| `exp(point(1))` | 3,000 | 17.11 |
| `exp(interval(1, 2))` | 2,000 | 37.56 |
| `exp(point(-1024))` | 2,000 | 27.23 |
| `exp(point(1024))` | 200 | 337.92 |
| `logp(point(2))` | 2,000 | 29.48 |

## Reproducible files

`python -BS build_backend.py` produced identical bytes on CPython 3.11.18 and 3.13.5.

| File | SHA-256 |
|---|---|
| `LEDGER_FORMAT.md` | `ed5360b15d7054eee53184f3c6ddf9c4ddcdbd7897f3afc5d3eb1e05ccb7d00f` |
| `API.md` | `28637eed954f6fee80faaf2d54eb60e233edeb5da5104869aa1d40edc81e850f` |
| `README.md` | `d0ffddbb3369113f1de9900cf31803f0acf69f4657f6cea3127954d4c238fe47` |
| `geoenclosure-0.2.0.zip` | `4bdef9129c0fe54de135a174dd990d179dc9140a6422cd34c335a701778a7c7f` |
| `geoenclosure-0.2.0-py3-none-any.whl` | `6ecbc05ddc1d0be48da9862fcfe6f4fd01f5a9d4107b1af6304072630a66db35` |
| `evidence/stage_e/ledgers.zip` | `83d2e05639a108583ea1d793569878230dcfb18e26b7b507e94320ef3c462694` |
| `evidence/stage_e/selftest.txt` | `bc7c837e8923568262a782edebff920738353c2d16f1fa0402fb170fb50e9c95` |
