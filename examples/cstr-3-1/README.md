# Experiment 3-1 · Primary CSTR bundle

**The small run is complete. The full run awaits review and Judge authorization.** Evidence grade `DIAGNOSTIC_ONLY`. [Design and derivation](DESIGN.md) · [Small-run results and estimate](SMOKE.md) · [Preregistration](https://github.com/cotaxxxx/GeoEnclosure/commit/bbe40d312768beb7cabe24eb7d09bc6f6a8b9ba1).

The two models are `series` (A → B → C, the main problem) and `single` (A → B, the comparison problem). Run them sequentially. The inputs are the registered definitions and the package pinned below. Each count applies to **every** parameter pair in its closed cell. Adjacent cells include the common faces. A count is local to one parameter pair throughout a cell. Never sum the counts as if they were different solutions of one system.

## Contents

- [problem.py](problem.py) declares the rational grid, probes, limits and headers. The first line of each registration is the full window. All other lines are for smoke only.
- [classify.py](classify.py) implements the temperature reduction, zero exclusion, directed crossings and outer grid split policy. [DESIGN.md](DESIGN.md) gives the mathematical argument.
- [records.py](records.py) reads the ledger, checks the grid and crossing records, and exports the CSV. [run.py](run.py) checks the registered inputs, invokes the unmodified GeoEnclosure driver, measures durations and verifies the outputs.
- [BUNDLE.sha256](BUNDLE.sha256) fixes the input files and executable sources. Its SHA-256 is `efd2f29d8fc7885a650d7347a13b7ca79da875bb17b58b5abfb8e3dad109929a`. The nested [package manifest](registered/package.sha256) fixes the 13 package sources at [GeoEnclosure b245c56](https://github.com/cotaxxxx/GeoEnclosure/tree/b245c56e4f7412e685147155ce5f130f4c136337/package).
- Neither smoke results nor archived counts are read by the classifier. No result files are required for preflight, smoke or full execution.

## Dig · research PC procedure

Use a clean checkout of the reviewed bundle commit on `astra/cstr-3-1-20261213`. Keep the repository layout intact. Run from `examples/cstr-3-1/`. Use the research Python with python-flint 0.9.0 and FLINT 3.6.0. The code loads GeoEnclosure 0.2.0 from `../../package/`. No installation of GeoEnclosure or new third-party package is required. The shell examples assume that `python` selects this interpreter.

### 1. Check the inputs without running a classifier

```sh
git rev-parse HEAD
sha256sum BUNDLE.sha256
sha256sum -c BUNDLE.sha256
(cd ../../package && sha256sum -c ../examples/cstr-3-1/registered/package.sha256)
python -B run.py preflight
```

Compare HEAD to the authorized bundle and the manifest hash to the value above. Preflight requires the original version pair, the source hashes and byte equality of all 44 headers, including the final LF. Stop on any mismatch.

### 2. Execute only after approval

Use the 40 lowercase hexadecimal digits of the **Judge execution approval** in `JUDGE_EXECUTION`. Set `OUT` to a new absolute directory path outside the checkout. The program creates the directory. Keep console logs outside it. The argument records the approval identifier and checks its shape. Dig must confirm the actual authorization and scope before execution.

```sh
python -B run.py full --out "${OUT:?set a fresh output path}" --judge-execution "${JUDGE_EXECUTION:?set the approval commit}"
```

Invoke once for the approved bundle, with no other research bundle running. This one command runs series then single, one full ledger each. No restart or automatic retry. On error retain the output tree and report the stop to the Judge. A missing `run.json` means completion was not recorded. The program refuses to reuse an existing output directory.

### 3. Check and preserve the result

```sh
python -B run.py verify --out "$OUT"
(cd "$OUT" && sha256sum run.json */ledger.jsonl */CLAIMS.md */cells.csv */strips.jsonl)
```

Verification does not call the classifier. Keep both model directories and `run.json` together. Record the bundle and approval commits, versions, CPU and elapsed times, terminal status, all three categories, reason breakdown, file digests and verification result. The timing of this separate verification command is outside the execution time.

## Output semantics

Each full model directory holds the following files.

| File | Meaning |
|---|---|
| `ledger.jsonl`, `CLAIMS.md` | One GE 0.2 pair, 4,096 leaves and 8,191 outer calls. Structural checks and all six probes on every leaf must pass. |
| `cells.csv` | One header and 4,096 rows in ascending (i,j) order. Columns are `i,j,t_lo,t_hi,beta_lo,beta_hi,status,count,reason`. The origin is (−12,0) and widths are (5/32,5/128). The denominator is positive and reduced for every rational endpoint. |
| `strips.jsonl` | One diagnostic line per cell in ledger order. The pair `[depth,tag]` describes a terminal temperature strip in lower-first order. Its width is T/2^depth. Tags `E`, `U`, `D` mean zero-free, all possible zeros upward, all possible zeros downward. `signs` gives endpoint signs after merging identical adjacent tags. `visits` includes split nodes, `corner_evals` counts uncached interpolation endpoints. `blocked` records an unresolved interval or join, or null on success. An interrupted search retains the accepted prefix only. |

`COUNTED` has a positive integer count and empty reason. `UNDECIDED` has an empty count and one of these reasons.

| Code | Immediate stopping condition |
|---|---|
| `DEPTH` | A strip at depth 26 remained unresolved. A multiple zero could not be ruled out. |
| `INNER_LIMIT` | 512 strip visits were already used. The next strip was left untested. |
| `SIGN` | A strict sign at a required run join could not be obtained. |

An undecided cell does not certify a multiple zero or a change of count. There are no exclusions. Any unexpected outer budget stop, malformed output or contradiction is a failed run. The root `run.json` records versions, registration, authorization for a full run, elapsed and CPU times in nanoseconds, per-model totals and the SHA-256 of each output file other than itself. Keys consisting of digits in `totals` are counts of cells grouped by their steady-state count. The remaining keys are undecided reasons.

Verification compares original file digests, all ledger probes, the CSV, the strip traversal, and the count implied by the recorded orientations and signs. It does not independently re-establish those orientations, the sign enclosures at joins or the mathematical derivation. The separate audit remains necessary.

## Small runs and archived evidence

To examine the supplied smoke evidence without running a classifier, extract [smoke.zip](evidence/smoke.zip) into an empty directory and use `python -B run.py verify --out /path/to/extracted-directory`. For a new smoke test only, use `python -B run.py smoke --out /path/to/new-directory`. Each model then has 20 one-cell directories, a central 2 by 2 patch and a combined 24-row CSV. These are disjoint subsets of the original grid. The full headers are checked and skipped.
