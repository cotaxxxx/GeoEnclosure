# Software findings · Experiment 4-1

Astra · 2026-12-14 JST · DIAGNOSTIC_ONLY · GeoEnclosure 0.3.0 beta [b744520](https://github.com/cotaxxxx/GeoEnclosure/commit/b7445206e534aeaeeff3de729df30db742ed0607)
· [Registration 2f3badd](https://github.com/cotaxxxx/GeoEnclosure/commit/2f3badda9b25034796eacaccd508a3f6dbfb2e98)

## Pilot observations

- No package exceptions, differences from the documented behavior or differences in either model's CSV appeared in the registered pilot. Both backends gave the same decisions, type counts and stopping reasons on all 48 model-cell pairs. These backends share a classifier, so their agreement cannot establish its correctness.
- The 94 coupled and 136 independent 2D Krawczyk calls per backend all returned UNIQUE_ROOT. Every completed count satisfied the Euler check. All unresolved cells stopped at BOUNDARY. In the coupled pilot one reached the depth cap on the off-diagonal critical curve. The other stops occurred at the initial whole-cell tests. BOUNDARY means the test could not rule out degeneracy. It does not by itself establish a bifurcation.
- Each backend replayed 192 leaves × 11 observations × 2 models, with 4,224 interval matches, zero state matches and zero unvisited leaves. Even the full-period probes on [−4,4] returned finite intervals. TRIG_RANGE concerns argument endpoints outside [−1024,1024]. A wide interval within the domain is legal.
- The ledger hashes differ across backends as expected. The probed angle values undergo backend-specific rounding and the headers identify the backend. Verification was always on the originating backend.
- All required calls were possible through the public API. No package edit or private import was needed.

## Documentation suggestions

1. Include a torus example explaining why rounding 2π to a rational endpoint can omit or duplicate a root. Here each cosine and sine sign selects an angle, and local boxes are centered after recovering a lift with atan. A neighboring period is never a second candidate.
2. The existing discussion of roots on bisection faces was useful. For persistent fixed points we used analytic Hessians. A free root on an axis was in the strict interior of a centered local box. A dyadic polynomial root belonged to the split itself, with both open children omitting it.
3. A total `roots=k` does not encode the inertia breakdown. We preserved that convention and wrote the three counts in a CSV, hashed separately in `run.json`. The ledger replay checks the declared probes and accounting. Neither that replay nor a matching total checks the breakdown independently.
4. An application collecting function names by reflection will see `_core.precision` for the documented public alias `enclose.precision`. That spelling in the raw telemetry describes the defining module. The application invokes `en.precision` exclusively. A public list of re-exported names would help with instrumentation.

## Calls through the public API

The table counts direct application calls for one job, including construction and comparison of the header and one verification after the search. Both backends gave the same counts. Standard arithmetic on intervals used +, −, ×, ÷, unary negation and abs. Operator dispatch, status comparisons, arithmetic inside the package, and standalone post-run checks are outside the counter. Cache hits add no duplicate function calls. The two models have distinct caches. Values are also available in each archived `run.json`.

| Public call | κ=1/2 per backend | κ=0 per backend |
|---|---:|---:|
| `box.Box` | 95 | 137 |
| `box.Box.midpoint` | 18 | 23 |
| `enclose.precision` | 1 | 1 |
| `enclose.interval` | 614 | 29 |
| `enclose.point` | 44 | 48 |
| `enclose.from_box` | 118 | 160 |
| `enclose.Interval.bounds` | 188 | 272 |
| `enclose.sq` | 3,036 | 1,764 |
| `enclose.sqrtp` | 226 | 156 |
| `enclose.clip` | 2,114 | 0 |
| `enclose.sin` | 564 | 816 |
| `enclose.cos` | 564 | 816 |
| `enclose.atan` | 147 | 99 |
| `read.sign` | 2,539 | 920 |
| `krawczyk.test` | 94 | 136 |
| `ledger.Problem` | 1 | 1 |
| `ledger.Exclusion` | 1 | 1 |
| `ledger.Conventions` | 1 | 1 |
| `ledger.Header` | 1 | 1 |
| `ledger.header_bytes` | 1 | 1 |
| `cover.run` | 1 | 1 |
| `cover.SPLIT` | 191 | 191 |
| `cover.DECIDED` | 18 | 23 |
| `cover.EXCLUDED` | 168 | 168 |
| `cover.UNDECIDED` | 6 | 1 |
| `check.verify` | 1 | 1 |

The four fixed stationary points rule out an empty torus, so `cover.NO_SOLUTION` has no use in this classification. The outer ledger accounts for parameter space alone.
