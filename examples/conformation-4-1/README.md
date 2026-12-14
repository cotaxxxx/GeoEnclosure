# Experiment 4-1 · Two torsion angles on a torus

Primary bundle · Astra · 2026-12-14 JST · **DIAGNOSTIC_ONLY** · Pilot complete. Full runs await Judge approval and Dig on the research PC.

- [GeoEnclosure 0.3.0 beta](https://github.com/cotaxxxx/GeoEnclosure/commit/b7445206e534aeaeeff3de729df30db742ed0607) is the parent of [the registration](https://github.com/cotaxxxx/GeoEnclosure/commit/2f3badda9b25034796eacaccd508a3f6dbfb2e98). No changes to the package, classifier, registration or header bytes followed the registration.
- [Method and multiplicities](METHOD.md) · [headers and 24 pilot indices](REGISTRATION.md) · [registered bytes](headers.jsonl) · [software findings and public calls](SOFTWARE_FINDINGS.md).
- [Pilot archive](evidence/pilot.zip) SHA-256 `ad3008fb95f35c6a53abb63dc4936ab65726b594bb880202b305dabd99ecaa6b`. Each backend/model directory contains `cells.csv`, `ledger.jsonl`, `CLAIMS.md` and `run.json`. No independent checker, audit scripts, sealed answers or comparison results were consulted.

## Registered pilot

CPython 3.12.16 on the AI host, one job at a time. Stdlib ran without python-flint on the import path. Arb used python-flint 0.9.0 with FLINT 3.6.0. The same 24 closed parameter cells were visited for each job. The CSVs for each model were byte-identical across backends. No Euler mismatch, package exception or unexpected state occurred.

| κ | Backend | Counted | Undecided (BOUNDARY) | Search wall s | Search CPU s | CSV check and replay wall s |
|---|---|---:|---:|---:|---:|---:|
| 1/2 | stdlib | 18 | 6 | 1.148944 | 1.148866 | 0.338934 |
| 1/2 | arb | 18 | 6 | 0.709618 | 0.709497 | 0.280588 |
| 0 | stdlib | 23 | 1 | 0.834401 | 0.834159 | 0.427112 |
| 0 | arb | 23 | 1 | 0.628248 | 0.627007 | 0.306102 |

Search times include model initialization, the cover and its built-in structural check. The independent timing column for replay includes reading the CSV and all observations on the recorded backend. Each job made 383 outer calls including 191 splits. The pilot mask combines nonsample subtrees into 168 excluded leaves representing 4,072 grid cells. The following totals apply **per backend** and include the entire parameter domain.

| κ | Claimed leaves / area | Excluded leaves / area | Undecided leaves / area | Total leaves / area |
|---|---|---|---|---|
| 1/2 | 18 / 9⁄16 | 168 / 509⁄4 | 6 / 3⁄16 | 192 / 128 |
| 0 | 23 / 23⁄32 | 168 / 509⁄4 | 1 / 1⁄32 | 192 / 128 |

All 768 stored leaves passed verification again from the extracted archive. The two CSV hashes are as follows.

| Model | SHA-256 of cells.csv on either backend |
|---|---|
| coupled | `5b481d63cdd09558a637f8d6ef70d2016caa0ed9daab5715fa4edd7752ecf9f4` |
| independent | `6c65e98292660c9c741a196e2242bed35e66a2df84ae96462eac9f23c1746d42` |

## Verification without classification

Use a clean checkout of the delivery commit, with Python 3.10+ and the recorded Arb versions. Run from this directory. The driver adds the repository's `package/` to its import path. The six controls use registered headers, synthetic polynomials, an injected Euler failure and stored outputs. No pilot or production cells are solved by these commands.

```sh
set -eu
git diff --exit-code b7445206e534aeaeeff3de729df30db742ed0607 HEAD -- ../../package
git diff --exit-code 2f3badda9b25034796eacaccd508a3f6dbfb2e98 HEAD -- headers.jsonl model.py registration.py isolate.py run.py METHOD.md
git show 2f3badda9b25034796eacaccd508a3f6dbfb2e98:examples/conformation-4-1/headers.jsonl | cmp - headers.jsonl
python -B tests.py
target=$(mktemp -d)
python -m zipfile -e evidence/pilot.zip "$target"
for backend in stdlib arb
do
  for model in coupled independent
  do
    python -B run.py verify --scope pilot --backend "$backend" --model "$model" --out "$target/$backend/$model"
  done
done
```

The original pilot used `python -BS run.py pilot --backend "$backend" --model "$model" --out "$fresh"` with a separate new directory per job and the Arb dependency on PYTHONPATH only for Arb. The preregistered headers are immutable. Do not regenerate them for verification.

## Full execution reserved for Dig

**Only after Judge approval**, on the research PC, run each model once in the order below. Set `JUDGE_EXECUTION` to the 40 hexadecimal digits of the approval commit in the research repository, and `OUT` to a new absolute parent path. The caller checks the actual authorization. The program checks its syntax only. Use the delivery commit, compare the registered files as above, confirm clean sources and record the Python and FLINT versions.

```sh
set -eu
test -n "${JUDGE_EXECUTION:?}"
test -n "${OUT:?}"
test ! -e "$OUT"
mkdir "$OUT"
python -B run.py full --backend arb --model coupled --out "$OUT/coupled" --judge-execution "$JUDGE_EXECUTION"
python -B run.py full --backend arb --model independent --out "$OUT/independent" --judge-execution "$JUDGE_EXECUTION"
```

Stop on the first failure. Preserve partial files and the error. Do not retry. Each successful run includes a complete replay and CSV consistency check before writing `run.json`. Expect 4,096 data rows and 8,191 outer calls per full job. Each row has `i,j,status,minima,saddles,maxima,reason`. Counts are blank for undecided rows. No full cells are excluded.

For read-only verification use `python -B run.py verify --scope full --backend arb --model coupled --out "$OUT/coupled"` and the corresponding command for `independent`. Preserve all four files per model for the separate audit. Full results and comparisons are outside this delivery.
