# Stage 4 · Small-range checks and revised time estimate

2026-12-13 · Astra · **DIAGNOSTIC_ONLY**

The scope is the preregistered small ranges. The stage 3 code ran once on these inputs on the AI host. **No full acceptance domain was run.** No comparison with published classifications or independent checker results was performed. The research-PC run requires separate review and authorization from the Judge.

## Reproduction and scope

- [English documentation](https://github.com/cotaxxxx/GeoEnclosure/commit/6354c139757e5ea1ebac42cef40cd32d6d769940) follows [ruling 6ae32d8](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/commit/6ae32d81e264ea56de1b3f107299932b53de64d6). The source specification remains in Git at 6c650c6. All four fenced blocks of the English ledger specification match the original bytes, including the examples, bilingual summary and hashes. The historical stage 2 hashes in [STAGE2.md](STAGE2.md) apply to the earlier snapshot.
- [Registration 51bfcc7](https://github.com/cotaxxxx/GeoEnclosure/commit/51bfcc7847edf69f90b0f7bc811ecc060ef33e16) fixed 44 header lines at 18:44:29 JST, including the four reserved full cases. The [stage 3 implementation](https://github.com/cotaxxxx/GeoEnclosure/commit/27a1f6371c717bb0a621b0d553453b58cd287954) adds the classifiers without changing any header line. [Reproduction instructions](acceptance/README.md) check both header file hashes and all planned header bytes, then skip the four full cases.
- The environment was CPython 3.13.5 on Linux x86_64, 128 bits, python-flint 0.9.0 with FLINT 3.6.0 for Arb. The mass problem also ran on stdlib. The installed package code and wheel are unchanged from stage 2. The English ZIP passed all 30 self-tests with Arb installed by uv into a local target and all 30 with no flint on the import path.
- The package verified every output pair. All 40 first lines matched their registrations. All 52 leaves were visited and all 324 finite observations matched exactly on replay (36 for the mass problem and 288 for the truss). Structural and replay checks cover record consistency and the declared probes. They do not independently establish the correctness of the mathematical reductions.

## Small-range results

Each mass range is one closed leaf. Each load range below is the union of 24 distinct, equal-area cells. In each row the fraction of leaves equals the fraction of the corresponding tested interval or area. The denominators here refer only to the tested subsets. Retain all three categories when quoting the results.

| Problem and backend | Outer calls | Tested volume | 主張 claimed · count (fraction) | 除外 excluded · count (fraction) | 未決 undecided · count (fraction) |
|---|---:|---:|---:|---:|---:|
| [1/10000,1/8192] Arb | 1 | 113/5120000 | 1 (1) | 0 (0) | 0 (0) |
| [1/10000,1/8192] stdlib | 1 | 113/5120000 | 1 (1) | 0 (0) | 0 (0) |
| [63/128,1/2] Arb | 1 | 1/128 | 1 (1) | 0 (0) | 0 (0) |
| [63/128,1/2] stdlib | 1 | 1/128 | 1 (1) | 0 (0) | 0 (0) |
| 2-1 ① Arb | 30 | 27/512000 | 23 (23/24) | 0 (0) | 1 (1/24) |
| 2-1 ② Arb | 30 | 27/512 | 16 (2/3) | 0 (0) | 8 (1/3) |

- **Planar equilibria.** Each of the four ledgers reports `roots=5`. The two masses in a given model sum to one. Counts across mass intervals or backends must never be added.
- **Truss ①.** Five cells have one equilibrium each and 18 have three each. One cell, (36,44), is undecided with `SIGN`.
- **Truss ②.** Nine cells have one equilibrium each and seven have two each. Five are undecided with `SIGN` at (52,36) and the central 2×2 patch. Three have `SINGULARITY` at (44,52), (52,52) and (60,52). A failed sign or singularity-separation test is inconclusive. It does not establish that a count changes or a singular position is reached.
- For both grids, an additional rational check of lower endpoints and widths recovered exactly the preregistered set of addresses without duplicates. The two 2×2 patches used seven calls apiece, including the three internal splits. All 16 isolated cells used one call apiece. This exercise did not traverse a whole 64×64 tree.

## Revised serial time for the two full truss ranges

The planning estimate is **about six minutes combined at the measured host speed**, including the same-backend replay of all leaves. Research-PC relative speed has not been measured on these classifiers. If its time per operation is 0.5 to 2 times the observed time, the corresponding planning scenarios are roughly 3 to 12 minutes. These are scenarios, with no guarantee or statistical confidence level. Independent verification, review, transfers and publication are outside the estimate.

The [earlier 2 h 21 min to 7 h 50 min estimate](ESTIMATE_STAGE2.md) applied assumed multipliers to a different C++ workload. The new classifiers use a scalar reduction and a fixed number of angular sectors, with early exits on inconclusive tests. No iterative position-box solver is needed. Timings below use the actual Python classifier on the original cell widths.

| Measurement or projection | ① | ② |
|---|---:|---:|
| Mean classifier time over the 16 nominal cells | 27.406 ms | 55.509 ms |
| Min to max on those 16 cells | 16.275–35.259 ms | 25.531–68.752 ms |
| Central patch, classifier time per cell including split requests | 29.238 ms | 24.915 ms |
| Corner patch, same measure | 29.253 ms | 55.707 ms |
| Nominal mean × 4,096 | 112.254 s | 227.364 s |
| Projected package overhead | 4.953 s | 4.565 s |
| Projected selected-leaf verification with all leaves selected | 3.168 s | 3.504 s |
| Total | 120.376 s | 235.433 s |

The nominal cases sample one quadrant using reflection symmetry. The two boundary patches were kept separate as planned. For each range the overhead proxy is the sum of `run_ns - classify_ns` on the eight patch leaves times 4,096/8. The replay proxy uses `replay_ns` on the same patches at that scale. Together the projections give 349.14 seconds through ledger completion and 355.81 seconds with replay. The patch proxy includes extra file starts and short paths. A full tree instead has 4,095 splits and deeper paths. The small deterministic sample, early exits, disk behavior and CPU differences all affect extrapolation. No full-domain count or coverage fraction is inferred.

## Evidence and digests

The [cell table](evidence/stage4/cells.csv) gives every tested leaf and its exact volume. The [measurements](evidence/stage4/measurements.csv) include the digest of each original ledger, the calls, categories, times in nanoseconds and replay counts. The [archive](evidence/stage4/ledgers.zip) contains 40 complete pairs under their case names, with no full-domain results. Extract it and use `check.verify(case_dir, leaves=range(number_of_leaves))` with the matching environment. Timings will vary.

| Item | SHA-256 |
|---|---|
| English LEDGER_FORMAT.md | `57493b5929dd76e52e3c0c863ab57bc74a35a8084df88b7b291f20faadb1e4f2` |
| English API.md | `d6b6fa45c025a986650e2f7b96fc60cd7c2b4ed927d128a9b981b23a26f31d63` |
| English README.md | `9aa3135cf7a72ebd4c2f3572f55e2ba9b2583f396f6d3144323645379dab4a14` |
| English STAGE2.md | `b933ac1765593cbbc70b54fc9abdedbd158985317575f3bd07e9a37e2e3b2e2b` |
| English portable package ZIP, built with `python -B build_backend.py` | `62d63160bee7f9eeb57005f27085543e4d8d1bfcae136bb76d4bb009558765f4` |
| Wheel | `28f3a9c6a92aec45b64b615cb2fc21ab8063bf51409c7dac97b98cbfbff2e4e9` |
| cells.csv | `70f9daa78b66506e5dc6e6c54ab8f977bc5f452f6f681b9176069f8ef9e4c6bb` |
| measurements.csv | `7a4f13293ad6e3af39e586fbaa58c50d9e748c95528c883251184ccb300de5e4` |
| ledgers.zip | `14001f5e0651f8f953ce4f1f0944cefe5473a04b2fc514efa069c1b5e8455a0c` |

The portable package ZIP contains the reusable package and its English documentation. The two application definitions, preregistration and smoke evidence are separate files under `package/acceptance/` and `package/evidence/stage4/` in Git.
