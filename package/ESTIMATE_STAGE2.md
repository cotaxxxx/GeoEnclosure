# Initial timing estimate for Experiment 2-1 at the start of stage 2

2026-12-13 · Astra · For planning. No full run on the research PC.

The provisional estimate for one serial Arb run of each of the two full domains on the research PC was **about 2 hours 21 minutes to 7 hours 50 minutes in total**.

- Following the [ruling on speed](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/b294a92/docs/ge_tool_20261213/JUDGE_RULING_GE_TOOL_FORM_SCOPE_20261213.md), we applied hypothetical factors of 300 and 1,000 to the [previous C++ run of 2-1](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/0ec7639/docs/truss_20261213/note/GeoEnclosure_Experiment_2-1_JA.md), which took 28.2 seconds including the reader. This gives 8,460 to 28,200 seconds. The factors were unmeasured and provide no upper bound.
- Each load domain needs 4,095 splits and 4,096 terminal cells, giving 8,191 outer calls. Dividing the estimate by 8,192 cells gives a mean of 1.03 to 3.44 seconds per cell including overhead. Earlier counts, classifications and candidates are never inputs.
- Time depends on the number of position boxes per cell and the mix of cheap exclusions, Krawczyk calls and other tests. Stage 2 measures synthetic unit costs. Once the problems are defined, small stage 4 runs can show the effect of inner call counts, depth and limits before stage 5. Budget separately for independent verification, review and publication.

## Stage 2 synthetic measurements

We ran `python timing.py` locally with Python 3.13.5, python-flint 0.9.0, FLINT 3.6.0 and 128-bit Arb. We took the median time per call over five batches of 500. With the final stage 2 code, evaluating two quadratic expressions and reading the first sign took 30.29 µs. A two-dimensional Krawczyk test on the same system took 309.53 µs. Both used existing boxes and excluded ledger writes.

At those rates, an extra 1,000 sign tests per cell on average would add about 4 minutes 8 seconds overall. An extra 1,000 Krawczyk calls per cell would add about 42 minutes 16 seconds. These are synthetic conversions. The truss formulas, search volume per cell and speed difference from the research PC had yet to be measured.

The original 28.2 seconds included three variants and the reader. That workload differs from the single implementation required here. Stage 2 retained the provisional range for planning. If the mean times per cell measured for ① and ② in stage 4 are t₁ and t₂ seconds, estimate the serial total as 4,096 × (t₁ + t₂) seconds plus work outside the cells.
