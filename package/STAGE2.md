# Stage 2 implementation and self-tests

2026-12-13 · Astra · `GE_PACKAGE_V0_1_DESIGN_APPROVAL` · **DIAGNOSTIC_ONLY**

This record describes [stage 2 at 67f7aaf](https://github.com/cotaxxxx/GeoEnclosure/tree/67f7aaf83bff15125273f61981a484d632bb732e/package). The two specifications at that commit were unchanged from [6c650c6](https://github.com/cotaxxxx/GeoEnclosure/tree/6c650c6e595e4ff9d3312ade595e7ad9abc7626c/package). Their digests and the ZIP digest below refer to that historical Japanese snapshot. The subsequent English translation changes documentation bytes and the ZIP containing them.

| Specification | SHA-256 |
|---|---|
| LEDGER_FORMAT.md | `5e9178feed618335e26bcf72e4e03f50664ec06b2be9459543381111ae8fdfeb` |
| API.md | `e7ddb58cb31714f3bae1b05e118ff8aec0fe8e801befb1b19cb73782d83f89a1` |

## Registration before calculation

Each file contains one header line. The digest includes the final LF. Both backends were registered for the linear example in [5acbd9a](https://github.com/cotaxxxx/GeoEnclosure/commit/5acbd9a717698e8b54673fc27cdfecebb9f02eb2) at 17:41:49 JST and for the operation tests in [9683c82](https://github.com/cotaxxxx/GeoEnclosure/commit/9683c8285399b3e7e18df40fc55af920dc431d6d) at 17:47:50 JST.

| Header | SHA-256 |
|---|---|
| [Linear Arb](prereg/selftest_arb.jsonl) | `a89a9fc3d47783855c775569a8207e611ba106a3b7e663c3486f8738e676df2f` |
| [Linear stdlib](prereg/selftest_stdlib.jsonl) | `f746777f2323aa20b89429f567b0588fbb2058074a6b72dd62e2b6191ba5dd94` |
| [Operations Arb](prereg/probes_arb.jsonl) | `cba944e7679bbc5e8aca29751a00acf9ef8124cca0dccd4d883679cf5b2a801d` |
| [Operations stdlib](prereg/probes_stdlib.jsonl) | `14516506fe2ad25c880f452f8f2e11793ef2e60299d83694c4ce210978fec332` |

We added the public helper `ledger.header_bytes(header)` to return the line to register. The [README](README.md) explains registration and comparison so the caller can manage the history. Acceptance headers require separate registration after each problem is defined and before calculation.

## Results

Linux x86_64, python-flint 0.9.0, FLINT 3.6.0. Arb used the same CPython 3.10+ abi3 wheel throughout. The `stdlib` search path had no flint. Each table entry represents an independent run of 30 tests. The [complete output](evidence/stage2/selftest.txt) lists their names.

| CPython | Source Arb | Source stdlib | zip Arb | zip stdlib | zip auto without flint |
|---|---|---|---|---|---|
| 3.10.22 | FAILURES 0 | FAILURES 0 | FAILURES 0 | FAILURES 0 | stdlib, FAILURES 0 |
| 3.11.18 | FAILURES 0 | FAILURES 0 | FAILURES 0 | FAILURES 0 | stdlib, FAILURES 0 |
| 3.13.5 | FAILURES 0 | FAILURES 0 | FAILURES 0 | FAILURES 0 | stdlib, FAILURES 0 |

- Ran `python -B -S -m geoenclosure.selftest --backend arb` and the corresponding `--backend stdlib` command. For Arb, added the extracted python-flint directory to PYTHONPATH. ZIP tests ran outside the source directory with the ZIP on PYTHONPATH. Auto selection omitted the backend argument.
- Checked scalar uniqueness and absence of roots, inconclusive contact and singular matrices, signs, prior declarations, a split on the last call, omission and duplication, states, endpoints, backend and version mismatches. Fixed unintended rounding of negation and absolute value after switching to lower precision and added a regression test.
- Tested duplicate keys including escapes, `-0`, exponent notation, nonfinite numbers and unpaired surrogates separately. After modifying the ledger, also updated its SHA-256 in the summary. Each input was rejected for its specific parsing error.
- Verified Arb ledger structure and accounting without Arb and confirmed that selected numerical replay stopped in that environment. Tested local installation with no mandatory dependencies and with the `[arb]` extra without using an external index.

### Comparison with the canonical §8

On each backend the ledger and summary matched the corresponding §8 files byte for byte. Calls used were 6 of 6. Of four leaves, numbers 0–2 matched on intervals and number 3 was unvisited. These checks cover structure and reproduction of the individual observation expressions.

| 区分 | 葉数 | 葉数比 | 体積 | 体積比 |
|---|---:|---:|---:|---:|
| 主張 claimed | 2 | 1/2 | 3/4 | 3/4 |
| 除外 excluded | 1 | 1/4 | 1/8 | 1/8 |
| 未決 undecided | 1 | 1/4 | 1/8 | 1/8 |
| 全体 total | 4 | 1 | 1 | 1 |

The one undecided leaf had reason `BUDGET`. Claimed includes one leaf with no solution.

| Item | SHA-256 |
|---|---|
| Arb ledger | `15dbf4e79d18ab7188799d258e6d4a3eb10ba6e5adf6b4d20ecf4d0d6c5140e5` |
| stdlib ledger | `8f22229c256e72475b633cbb6113fac52807f2ba7dab40526b7eb8a13dca1461` |
| Complete self-test output | `77ea07d3edbd1c28a4fbd8764c6b1ef5431e4c6e7c9b8d65b5a5665a4b40a0db` |

## Stage 2 distribution

At the stage 2 commit, running `python -B build_backend.py` in `package/` reproduces the ZIP and wheel below. Both digests matched across CPython 3.11 and 3.13. The ZIP contains the package, self-tests, specifications, usage instructions, test headers, build instructions and synthetic timing code. The build also uses only the standard library.

| File | SHA-256 |
|---|---|
| geoenclosure-0.1.0.zip | `af3485ca0bcc771ee7244ca90074de805c431e0aee8b4b517ea51be43084352c` |
| geoenclosure-0.1.0-py3-none-any.whl | `28f3a9c6a92aec45b64b615cb2fc21ab8063bf51409c7dac97b98cbfbff2e4e9` |

The [initial estimate for 2-1](ESTIMATE_STAGE2.md) incorporates assumptions. This record excludes acceptance problem construction, smoke tests and full runs on the research PC.
