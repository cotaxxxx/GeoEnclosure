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

## Numerical trial findings

No numerical trials have been performed at the time of this initial file.
Record the commit containing the frozen declarations, the exact tested
cells, each backend's outcome and elapsed time, and any actual failures here.
