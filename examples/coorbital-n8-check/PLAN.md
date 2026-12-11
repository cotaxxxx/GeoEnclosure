# PLAN — coorbital N=8 check bundle (candidate-free)

Approval: `COORBITAL_N8_CHECK_PREREG_APPROVAL`. Evidence grade DIAGNOSTIC_ONLY.

## Claim

The number of classes (up to rotation, reflection, relabelling) of
collision-free solutions of sum_{j!=i} f(alpha_j-alpha_i)=0,
f(theta)=sin(theta)(1-1/(8|sin(theta/2)|^3)), for N=8, as counted by
this bundle's two implementations, with undecided boxes reported if a
cap is hit. No candidate table is used anywhere: classes are counted
from certified boxes alone (below). Finishing the whole domain is not
required; where each implementation stops is part of the record.

## Implementations (carried from the N=7 bundle, ledger format changed)

- solver: gap variables g_1..g_7, longest-edge bisection.
- reader: angle variables alpha_2..alpha_8, Jacobian-contribution bisection.
- Both: rotation fixed only, dimension 7, no reflection-symmetry
  theorem, no literature gap bound. Collision neighbourhood excluded
  by the maker's own bound gap >= 2pi/(3N) = 15.0000 degrees
  (DERIVATION.md). Interval arithmetic: float64 endpoints widened
  outward by one ulp plus a fixed width; not rigorous outward rounding.
- Changes from N=7: ledger written gzip-compressed with fields
  id/parent/status/lo/hi only (depth dropped; derivable from the tree);
  undecided boxes streamed to undecided.jsonl.gz and result.json
  carries only their count and volume fraction.

## Candidate-free counting

Certified boxes (Krawczyk existence+uniqueness in each implementation's
interval evaluation) are the only input to counting. identify.py
polishes each certified box centre by Newton's method in gap variables
inside the bundle, checks the residual (<1e-10), and clusters the
polished gap sequences under cyclic shifts and reflection with
tolerance 1e-7 rad. Clusters are the classes; representatives (gap
sequences in degrees), boxes per class, and the minimum distance
between distinct clusters are reported. If that minimum distance is
within 100x the clustering tolerance, the count is flagged ambiguous
rather than asserted. The regular 8-gon is used only at the entrance
(paper-known solution), never as a counting candidate.

## Caps and cap-hit reporting (fixed before code)

- Decisions: 100,000,000 each (solver and reader). Depth max 320.
- On cap hit, report: status, decisions, certified box count and
  classes among them, undecided box count, undecided volume fraction
  of the root box, depth, seconds. Undecided boxes themselves are in
  undecided.jsonl.gz.

## Estimates (honest, from N=6/N=7 actuals)

Reader decisions grew 85,137 (N=6) -> 10,353,213 (N=7), about 122x;
solver 258,505 (N=6) -> cap hit above 18,270,811 (N=7). If a similar
factor applied, N=8 would need far more than the cap and both
implementations would stop at the cap; the growth factor may also
fall. The cap is set by time and disk, not by an expectation of
finishing: at N=7 rates (reader ~17,500 decisions/s, solver
~20,500/s) 100M decisions is roughly 1.4-1.6 hours per implementation
(rates may drop in dimension 7). Ledger: gzip minimal-field
records measured ~18 bytes/record at N=4 (dimension 3); at dimension
7 expect roughly 35-45 bytes/record, so a cap-length run is
roughly 3.5-4.5 GB per ledger. Undecided file similar order if many
boxes remain.

## Artificial tests and entrance (before production, once on research PC)

- artificial_tests.py: N=3 and N=4 end to end through the input file
  (solver -> reader -> identify with --inputs PLAN_INPUTS.json; expect
  3 classes each, unambiguous, residuals ok); removed-class detection;
  duplicate-box invariance; dropped-ledger-record detection;
  centre-bug regression.
- entrance_check.py --n 8: regular 8-gon residual and Jacobian
  determinant; theta_a bracket f'(1.88)>0>f'(1.90) by interval
  arithmetic (signs recomputed, not transcribed).
- Production (solver, reader, identify at N=8) runs once, after
  audit and Judge approval. No reruns.
