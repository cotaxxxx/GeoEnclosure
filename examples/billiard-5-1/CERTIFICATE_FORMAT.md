# Companion certificate ledger 1.0

This JSONL file is a problem-specific companion to the unmodified
GeoEnclosure 0.3 native ledger. It does not pretend to be a new native
GeoEnclosure format. JSON numbers are used only for indices, counters,
elapsed times and integers. Every mathematical endpoint is a canonical
fraction string; pairs represent finite closed outward intervals.

The first record has type `header`: model, backend, precision, source commit,
native preregistration header hash, execution mode and selected cells. Each
subsequent record has type `cell`, i, j, elapsed_seconds, and `certificate`.
No inferred or sampled answer is accepted as a certificate.

## Cell certificate

`box` is the exact closed design cell. `convexity` contains calls, eta and
ordered leaves: `path` is a binary string from [-1,1], `x` its exact domain,
`r` the polynomial P enclosure and `N` its curvature numerator enclosure.
These leaves must form a full binary tree with no omission or duplication;
each r and N lower endpoint is strictly positive. eta is the exact minimum
of the recorded N lower endpoints. The original cell is proved convex
before any root calculation, including cells that ultimately stay undecided.

`tree` is a parameter certificate. `attempt` nodes have box, horizontal
observations, angle_calls, angular leaves, supports, roots, discarded blocks,
counts (three integers or null) and reason. A `split` has the original attempt,
axis, both children, counts and reason. Children split the parent at its
rational midpoint; axes follow a,b,a with depth <=3. An `unvisited` child
is permitted only after an unresolved left child and implies an unresolved
parent. A counted split requires equal non-null child tuples, not their sum.

## Observations and mathematical roles

At each angular leaf `t=[lo,hi]`, theta=pi*t. `path` gives its binary position
in [0,1/2]. `plus` and `minus` describe the two opposite supports using c and
-c, respectively. The minus support's stored phi is its relative polar angle
(the actual polar angle adds pi). Fields are phi,r,rp,rpp,S,N,R,h,hp, where

    S = r^2 + rp^2; N = r^2 + 2*rp^2 - r*rpp
    R = S*sqrtp(S)/N; h = r^2/sqrtp(S); hp = r*rp/sqrtp(S).

`observed` records W=h_plus+h_minus, F=hp_plus+hp_minus,
H=R_plus+R_minus-W, B=(R_plus-W)(R_minus-W). The recorded F is intersected
with the registered mean-value bounds using midpoint_F and, where applicable,
the exact endpoint zero. All interval operations are public API operations;
their rational coarsening schedule is the committed kernel. The support list
records each distinct (t,c) inverse, its exact rational certified proposal
`seed` (or null for the analytic fallback), and its phi enclosure, including supports
used at internal angular nodes. Each can be replayed from the original
parameter box and the independently rechecked eta using the fixed inverse
procedure. Replay first certifies the seed's endpoint signs using interval
arithmetic, then runs the fixed interval contraction. It does not recompute
floating-point proposals or run the adaptive root search.

The angular leaves cover [0,1/2] as a full binary tree, lower child first.
A strict F sign excludes all roots on its closed leaf. Maximal connected
groups of remaining leaves are processed in order. Strict H of one common
sign proves monotonicity throughout a group. Adjacent excluded leaves supply
the strict endpoint signs, or symmetry supplies F(0)=F(1/2)=0. Equal strict
end signs prove an empty block. Correct opposite signs prove one root for
every parameter. Root records contain first,last leaf indices, H_sign,
left_sign,right_sign, weight, endpoint and kind (e,h,i). The weight is one
at either symmetry endpoint and two otherwise.

Type h requires H<0; type e requires H>0 and B>0; type i requires H>0 and
B<0 on every candidate leaf of the root block. Thus g1g2=1 and g1g2=0 are
excluded for every counted orbit. The native horizontal observations must
agree with the theta=0 root type. If either mandatory root is lost, any
enclosure intersection is empty, or n_h=n_e+n_i with n_h>=1 fails, abort.

## Verification and completion

verify.py reconstructs all covers and subboxes, reevaluates every recorded
geometric leaf and support, derives root blocks and the tuple again, checks
CSV/native correspondence, and calls public check.verify on every native
leaf. No changed label can be excused by unchanged category totals. The
published SHA-256 manifest protects the exact saved files, including timings.
This replay uses the same source implementation and is explicitly not an
independent implementation. The independent Muse reader remains a separate
future check. No completed report is returned if any check raises an error.
