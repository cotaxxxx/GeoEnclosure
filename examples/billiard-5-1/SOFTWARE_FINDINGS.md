# Software findings — billiard 5-1 primary bundle

Dependency: GeoEnclosure 0.3.2, commit
`10bfc1eb4b60d84594215f904a4f7efd394906e5`.
This file records public API limitations and observed trial findings.
The dependency is not modified.

## Findings established from the public contract before trials

### 1. Variable inner certificates require a companion record

`ledger.Problem.probes` is fixed in the header. Its expression language can
use only registered box axes, rational point/interval literals, and the
documented arithmetic and elementary operations. It cannot reference a
dynamically tightened support interval, a varying list of root bands, or
the classifier's local variables.

`cover.run` generates `observed` from those fixed expressions. The public
API has no facility to attach an additional observed interval to a decision
or inject a handwritten native leaf. Using a private evaluator or editing
native output would not solve this limitation within the requested API.

The bundle therefore preregisters two complementary records. Native probes
contain the actual horizontal-orbit quantities `N0`, `Npi`, `L`, `H0`, `P0`
and are used in that orbit's decision. The companion certificate ledger
records every variable convexity, support and root-band witness together
with its input intervals and observation formulas. A separate public-API
verifier checks those witnesses and their coverage.

This is a reporting limitation, not evidence that native numerical
operations are incorrect. `check.verify` can replay the native probes and
check native accounting; it cannot, by itself, verify the full orbit count.

### 2. No public sinc operation is needed by this formulation

The documented API provides `sin`, `cos` and `atan`, but no analytic
continuation of `sin(x)/x` at zero. Direct division by an interval containing
zero raises `ZeroDivisionError` even if a mathematical cancellation exists.

The chosen normal-angle width formulation excludes the coincidence
diagonal geometrically by using opposite support normals. It does not
divide by an angular separation approaching zero. Therefore this bundle
does not exercise, fix, or claim to validate a removable-singularity sinc
operation. Its angle tests exercise the public `sin`, `cos` and `atan`
calls in the support geometry and normal inversion.

### 3. Fixed backend and exact rational interchange

The production backend is explicitly registered as `stdlib` at 128 bits.
Both `stdlib` and `arb` are requested for the 24-cell trials. Each run and
replay must keep its recorded backend and precision. The Arb run also
requires the versions prescribed by the package; unavailable or mismatched
Arb is an environment failure, never a successful trial or silent fallback.

All inputs and recorded endpoints use canonical rational strings. The
bundle uses public `Interval.bounds()` for exact outward endpoints rather
than private storage or binary64 conversion. Trial timing and availability
are to be appended only after the preregistered runs.

## Numerical trial findings — 2026-12-16

The trial source and all four headers were frozen in
`e5fbb8311ec403e3458096c4c41e6ae48ba61e1a`, before evaluating any cell.
The same registered 24 cells were evaluated on both models and both backends,
sequentially on research PC `daybreak-works`, CPython 3.13.14; Arb used the
already installed python-flint 0.9.0 / FLINT 3.6.0. No dependency was installed.

| Model | Backend | Counted | Undecided | Compute wall seconds | Replay wall seconds |
|---|---|---:|---:|---:|---:|
| c=1/50 | stdlib | 18 | 6 | 79.183299 | 66.562657 |
| c=0 | stdlib | 6 | 18 | 32.477931 | 24.863874 |
| c=1/50 | arb | 18 | 6 | 47.451259 | 40.874028 |
| c=0 | arb | 6 | 18 | 19.607044 | 15.242131 |

All four computations and their full self replays passed on the first run.
There were no convexity failures, count-identity failures, exceptions or
retries, and no calculation-source modifications after preregistration.
Both models' CSVs are byte-for-byte identical across backends, including
status, counts and undecided reason. This does not mean that interval
endpoints or ledger bytes from different backends must coincide.

The trial exercises inverse-hyperbolic classification: main cell (0,0)
has the uniform tuple (1,2,1) in both backends. It is one of the 24 selected
cells, not an extra exploratory computation. The other counted main tuples
were (1,1,0), (2,2,0) and (3,3,0). Check-model counted tuples were (1,1,0)
and (2,2,0), with no inverse-hyperbolic orbit.

Native replay checked 548 leaves and 2,740 finite observations in total.
The problem-specific self replay additionally checked 424 convexity leaves,
11,666 angular leaves and 38,012 support inputs. This is not the independent
Muse check. No claim about the sealed full-grid answer is made.

No numerical correctness defect in the public API was exposed by this
limited test. The fixed-probe reporting limitation in finding 1 remains;
the full count evidence requires the companion ledger and its replay.
The removable-singularity sinc issue in finding 2 was not tested. The
registered production backend remains stdlib; the measured Arb times do
not trigger an unregistered backend change.

Full output is in `evidence/smoke_e5fbb83_full_output.zip` (9,349,839 bytes,
SHA-256 `62c071c0cb97f3a8a218e01c0ac86ae2452e11d6655d884d4520ae3e45cba3ab`).
The archive preserves all 37 original output/log files byte-for-byte and
adds manifests. Exact metrics and hashes are in
`evidence/smoke_e5fbb83/SMOKE_SUMMARY.json` and `evidence/SHA256SUMS.txt`.
No full-grid run was performed. See `TRIAL_REPORT.md` for the handoff and
the aggregate-information exposure already disclosed in the registration.
