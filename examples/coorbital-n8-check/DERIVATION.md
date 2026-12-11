# DERIVATION — N=8

## Gap bound

Claim: every gap g of a collision-free solution satisfies
g >= 2pi/(3N); for N=8, 15.0000 degrees.

Proof (short form, as in Experiment 1 section 2.3, rechecked for
N=8): let theta be the smallest gap and t=N*theta/2. From
N*theta<=2pi, t<=pi. Comparing f' itself with the two end sets
B=[theta,t] union [2pi-t,2pi-theta] (disjoint since t<=pi) gives
f(t)>=0, hence t>=pi/3, i.e. theta>=2pi/(3N). No theta_a case split
is needed in this form. The bound is used only to exclude a
neighbourhood of collisions from the search domain; it assumes no
symmetry and no classification.

## Domain

Rotation fixed (alpha_1=0). Solver: gaps g_1..g_7 each in
[delta, 2pi-(N-1)delta], delta=2pi/(3N), with the sum constraint
g_1+...+g_7<=2pi-delta enforced by constraint tightening.
Reader: angles alpha_2..alpha_8 with alpha_{k+1}-alpha_k>=delta
and alpha_8<=2pi-delta enforced likewise. Every collision-free
solution with all gaps >=delta lies in both domains; by the bound,
every solution does.

## Counting without candidates

A certified box contains exactly one root in the implementation's
interval evaluation (Krawczyk strict containment). Distinct roots of
the same class appear as rotations/reflections of one gap sequence;
identify.py polishes box centres (Newton, residual checked) and
clusters gap sequences under cyclic shift and reflection. Two
different classes could in principle have gap sequences closer than
the clustering tolerance 1e-7 rad; that is why the minimum
inter-cluster distance is reported and the count is flagged ambiguous
if it is within 100x tolerance. Certified boxes of one root under
different rotations are separate boxes but one cluster.
