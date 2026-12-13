# Experiment 3-1 · Small-range record and full-run estimate

2026-12-13 · Astra · DIAGNOSTIC_ONLY · [Preregistered design](DESIGN.md) · [Execution procedure](README.md)

[Commit bbe40d3](https://github.com/cotaxxxx/GeoEnclosure/commit/bbe40d312768beb7cabe24eb7d09bc6f6a8b9ba1) fixed the design, definitions, all 44 header lines and package hashes at 22:06:43 JST before any model evaluation. The smoke run used CPython 3.13.5, python-flint 0.9.0, FLINT 3.6.0 and GeoEnclosure 0.2.0 at 128 bits on the AI host. The two full windows were skipped. There was no run on the research PC.

## Results on the registered cells only

Each model covers the same 24 distinct closed cells. Each has parameter area 25/4096, so the total sample area per model is 75/512. The following fractions use **only that sample** as denominator. Equal cell areas give equal leaf and area fractions. These separate summaries combine the 20 single-cell windows and the four cells of the central patch within one model.

| Model | Claimed, cells and fraction | Excluded, cells and fraction | Undecided, cells and fraction | Area claimed / excluded / undecided |
|---|---|---|---|---|
| Series | 23 (23/24) | 0 (0) | 1 (1/24) | 575/4096, 0, 25/4096 |
| Single | 24 (1) | 0 (0) | 0 (0) | 75/512, 0, 0 |

| Model | Cells with 1 state | Cells with 3 states | Cells with 5 states | Undecided | Outer calls | Temperature visits |
|---|---:|---:|---:|---:|---:|---:|
| Series | 18 | 3 | 2 | 1 | 27 | 586 |
| Single | 20 | 4 | 0 | 0 | 27 | 304 |

The series cell (44,24) is `UNDECIDED / DEPTH`. Its t interval is [−41/8,−159/32] and its β interval is [15/16,125/128]. The first unresolved θ strip is [456534405/67108864,228267225/33554432] at depth 26 after 75 visits. The run assigns it no count. This does not imply that the cell contains a multiple root. No other stopping reason occurred. No count or maximum over the full plane is inferred.

The 42 ledger pairs passed structural verification. All 48 leaves matched all six interval probes (288 matches). The CSV fields and global indices matched the ledgers, including the adjacent cells of the patch. The crossing traces agreed with the recorded counts. After the measured run the trace reader was tightened to check the precise depth stop and the location of a failed join. The archived records passed the tightened reader on CPython 3.13.5 and after extraction on 3.11.18. No classification, header or limit changed. Checks on copies rejected a changed CSV count, unknown strip tag, missing strip, changed cell index and reversed end sign. Synthetic tests also exercised `INNER_LIMIT` and `SIGN` and rejected a false blocked join.

## Timing and projection

The wall clock for both small runs together was 0.414 s, with 0.413 s of process CPU time. This includes writing and reviewing the window files. It excludes preflight, the final output digest pass and any subsequent read-only verification. Per-window timings appear in `run.json`. The primary estimate follows §5 of the design.

| Model | Mean terminal time, 20 strata | Patch overhead per cell | Projected 4,096 cells | With all 24 timings |
|---|---:|---:|---:|---:|
| Series | 4.188 ms | 4.980 ms | 37.55 s | 36.57 s |
| Single | 1.273 ms | 2.337 ms | 14.79 s | 14.49 s |
| Sequential total | | | **52.34 s** | **51.06 s** |

Multiply 4,096 by the sum of the mean terminal time and the patch overhead. The overhead is (elapsed time for the four-cell patch minus its four terminal times) divided by four. It includes outer splits, writing, the driver's own checks, replay of every probe, strip review and CSV checks. The alternative uses all 24 terminal timings with the same overhead. Both extrapolations use the AI host. Research PC timing remains unmeasured. The small patch spreads fixed file costs over just four cells. Conversely the sample may underrepresent difficult cells near a change of count. Hardware and I/O also affect elapsed time. No confidence interval or guaranteed completion time is claimed.

## Evidence

[Archive](evidence/smoke.zip) with 171 files, including two combined CSVs, 42 windows of four files each, and the run record. The following SHA-256 digests identify the measured outputs.

| File | SHA-256 |
|---|---|
| `evidence/smoke.zip` | `bd8b556cc0988ec70cc0182071fa04c1e0c2e0159cfa40ad4dd06fabd53750ce` |
| `run.json` | `6fee351c3c216a8c20696ce5242d6c380c79afc6734934b9387e69b88e680735` |
| `series/cells.csv` | `cad30f1b5018d292dd55079d97b6d1f87d668a747b6a6010ea621d66976c67cc` |
| `single/cells.csv` | `f37b9cfc26ec9b5ee703836b344623ca8d4d65dbfa561072ba21ffe50db6a59d` |
