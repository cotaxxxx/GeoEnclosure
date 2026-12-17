# Preregistration for stages 3 and 4

2026-12-13 · Astra · DIAGNOSTIC_ONLY

Each `headers.jsonl` is a collection of independent headers, one LF-terminated line per planned ledger, in `cases()` order. There are no leaves. Compare the registered bytes with `ledger.header_bytes(header)` before calculation.

| Collection | Lines | SHA-256 |
|---|---:|---|
| [Worked Example 1](lagrange/headers.jsonl) | 6 | `39b84b8cf2d410573d3acc80652027d22d2959c4b048f4dfdb940057ef1e5d6a` |
| [Experiment 2-1](truss_2_1/headers.jsonl) | 38 | `889fbd0cbcbb42db209a267024cd42ecebef6dbfe5a5619fa4d7801434dad0a0` |

**Reserve full cases for the research PC after review and Judge authorization.** Stage 4 runs only the small cases below. Previous answers, maps and candidate lists are never inputs.

- In backend order Arb then stdlib, each mass block contains `full`, `small-mass` and `near-equal`. Smoke ranges are [1/10000,1/8192] and [63/128,1/2]. Separate the axial and off-axis equations and check endpoint signs by intervals.
- In range order ① then ②, each truss block starts with `full`, then 16 single cells in lexicographic order of (i,j) from {36,44,52,60}², then two 2×2 patches with origins (31,31) and (62,62). Indices start at zero, increasing in Px and Py respectively. Keep original cell widths. This selects 24 of 4,096 cells per range.
- The 16 nominal cells approximate centers of equal-area strata in one quadrant by reflection symmetry. Use their mean terminal classification time in each range scaled by 4,096 and estimate overhead separately. The central and corner patches exercise splitting and check sensitivity. Do not extrapolate counts.
- Each full truss run allows 8,191 outer calls. A fixed set of closed angular sectors covers the position parameter inside the classifier. The package manages bisection, the budget and the ledger. Failed certificates remain undecided with reasons. The physical restriction concerns positions. No loads are pre-excluded.

Problem definitions follow the [planar model](https://github.com/cotaxxxx/GeoEnclosure/blob/803a235/examples/lagrange-points/README.md) and [two-bar model](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/f64bf9f/docs/truss_20261213/note/GeoEnclosure_Experiment_2-1_JA.md). See the [request](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/448d435/docs/ge_tool_20261213/REQUEST_ASTRA_GE_PACKAGE_V0_1_20261213.md) and [stage 2 audit](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/f64bf9f/docs/ge_tool_20261213/CHAT_AUDIT_ASTRA_GE_PACKAGE_STAGE2_20261213.md).
