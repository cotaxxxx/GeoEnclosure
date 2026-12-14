# Experiment 4-1 · Primary method registered before calculation

DIAGNOSTIC_ONLY · Astra · 2026-12-14 JST · GeoEnclosure beta 0.3.0 at
[b744520](https://github.com/cotaxxxx/GeoEnclosure/commit/b7445206e534aeaeeff3de729df30db742ed0607).

[Design](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/d4cf9cf/docs/conformation_4_20261214/DESIGN_EXPERIMENT_4_1_20261214.md)
and [request](https://github.com/cotaxxxx/experimental-mathematics-ai-collaboration/blob/6c22c4d/docs/conformation_4_20261214/REQUEST_ASTRA_EXPERIMENT_4_1_PRIMARY_20261214.md).
This study concerns an idealized energy. It makes no prediction about a real molecule.

## Claim and order of work

For each closed parameter rectangle, first exclude **every degenerate stationary point throughout the rectangle**. Only then enumerate the stationary points for its exact rational midpoint. The same procedure applies to k = 1/2 and k = 0, with the zero-coupling cases of the equations given below. Neither an answer key nor a previous count is an input.

Why a single fiber suffices after exclusion: at each parameter the stationary points are isolated by the implicit function theorem and form a closed subset of the compact torus, hence are finite. They continue uniquely in disjoint neighborhoods and their Hessian inertia persists. On the compact complement of those neighborhoods the gradient norm has a positive minimum, so no other roots appear locally. The counts are locally constant, hence constant on the connected closed cell. This argument includes parameters on shared edges. The calculation never sums roots across parameter cells.

Write x,y for angles, c,d for their cosines, s,t for their sines, and k for κ. Put

    D = (3-u)/2
    V(x) = [u(1+cos x) + v(1-cos 2x) + 1+cos 3x]/2
    E = V(x) + V(y) - k s t
    g(c) = -6c² + 2vc + D
    F = (s g(c) - k c t, t g(d) - k d s)
    H11 = c g(c) + s²(12c-2v) + k s t
    H22 = d g(d) + t²(12d-2v) + k s t
    H12 = H21 = -k c d.

These are the gradient and Hessian in radians. A negative determinant gives a saddle. For a positive determinant, H11 positive gives a minimum and H11 negative a maximum. All required signs must be strict.

## Torus and ownership

Use the pair (cosine, sign of sine) for each angle. Each interior cosine has one lift of each sign modulo 2π. Cosines 1 and -1 have only the representatives 0 and π. There is no rounded period, cut through an angular search box, or identification by numerical proximity. Swapping the two angles and reversing both preserve E and Hessian inertia. Count their distinct images as follows.

| Disjoint class | Representatives | Multiplicity per representative |
|---|---|---:|
| Both sines zero | (0,0), (π,π), (0,π) | 1, 1, 2 respectively |
| Exactly one sine zero | (0,x) or (π,x) with x in (0,π), k=0 only | 4 |
| Nonzero sines and c=d | (x,σx), 0<x<π, σ=±1 | 2 |
| Nonzero sines and c>d | positive first lift, second sign given by sign(st) | 4 including the swapped order |

**Fixed points.** Use the exact formulas on the whole parameter cell. Write a=g(1), b=−g(−1). Equal fixed angles have eigenvalues a±k or b±k. Mixed fixed angles have diagonal (a,b) up to exchange and off-diagonal +k, hence determinant ab−k². Require strict separation from zero and classify by the Hessian. This handles all four persistent points without numerical location.

**One fixed angle.** If s=0 and t≠0 then F1 forces k=0. For k=0 the free angle solves g(d)=0 and the Hessian is diagonal. The fixed and diagonal tests also rule out degeneracy here. Use the σ=+1 list of interior cosines only once to generate this class. Both angle orders and both signs are included even when an angle is exactly on a dyadic cut.

## Equal cosines with nonzero sines

For t=σs the stationary equation reduces to

    -6c² + (2v-σk)c + D = 0.

The two eigenvalues along (1,σ) and (1,−σ) are respectively

    (1-c²)(12c-2v+σk)
    (1-c²)(12c-2v) + σk(1+c²).

The first can vanish only if (2v−σk)²+24D=0. Test that discriminant on the closed cell. At k=0 this covers the second eigenvalue too. For k>0, a zero of the second requires

    2v = 12c + σk(1+c²)/(1-c²)
    D  = -6c² - 2σk c³/(1-c²).

Enclose this curve for −1<c<1 separately for both signs. Before division one can discard a segment when 12c(1−c²)+σk(1+c²) misses [−8,8](1−c²).

At the cell midpoint use the two quadratic roots (2v−σk ± √discriminant)/12 when the discriminant is positive. Retain only strict interior cosines.

## Unequal cosines with nonzero sines

Set T=c+d, P=cd, L=1+P and R=st. Then R²=L²−T², 0<L<2. The signed square root is smooth on each sign patch. The change from (x,y) to (T,P) is locally invertible since st(c−d)≠0. Up to a constant the energy becomes

    W = 2T³ - 6PT - v(T²-2P) - DT - kR.

Using R_T=−T/R and R_P=L/R, W_P=0 followed by W_T=0 gives the equivalent system

    2v = 6T + kL/R
    D  = -P(6+kT/R).

At stationary points congruence by the invertible coordinate derivative preserves degeneracy. The second derivatives of W are 12T−2v+kL²/R³, −6−kLT/R³ and kT²/R³. Thus

    det W'' = -36 + kT [(12T-2v)T - 12L]/R³.

At k=0 this never vanishes. Otherwise write z=T/L, w=R/L, so z²+w²=1 and |w|≥k/20 by the first stationary equation. Substitution into the determinant shows that degeneracy requires

    M L = N
    M = 6k z³ w - 36 w⁴
    N = k² z² + 12k z w.

Cover the circle by two charts h=±1 with rational coordinate r in [−1,1],

    J=1+r², Z=h(1−r²), W0=2r, z=Z/J, w=W0/J.

Use both closed charts for degeneracy exclusion. Discard only if |w| is too small, ML=N is impossible for L in [0,2], the real-cosine condition T²−4P≥0 fails, or a parameter interval misses the cell. Where division is safe, intersect N/M with [0,2] and map back using 2v=6zL+k/w and D=(1−L)(6+kz/w). Else subdivide or retain uncertainty. No divisions by intervals containing zero.

### Enumerating the midpoint fiber

At the chosen midpoint, z=0 would force 2v=±k, impossible since 2v is an odd multiple of 1/8. Also w≠0. Thus use the four **open** chart halves (h, sign r). Each pair (z,w) has one such representation, with h=sign z and r=w/(1+|z|). The two equations linear in L are

    6zwL = 2vw-k
    (6w+kz)L = (6-D)w+kz.

Eliminating L gives the following polynomial after clearing the positive denominator J³.

    (2vW0-kJ)(6W0+kZ)J - 6ZW0((6-D)W0+kZ).

For k=0 cancel the nonzero 6w² factor in the rational equation and clear J to get 2vJ−(6−D)Z. In particular there is no division by 6w+kz. For each isolated root use L=(2vw−k)/(6zw), T=zL and P=L−1. Require L>0, T²−4P>0 and c,d=(T±√(T²−4P))/2 strictly in (−1,1), with c>d. Reject strictly infeasible intervals. Unresolved contacts are never discarded. Then (1−c²)(1−d²)=L²w² and the chosen signs give st=Lw. Thus the reconstructed pair solves both equations. Conversely every solution yields one of these roots. Multiplicities in the table follow from the unique unordered pair and the two possible simultaneous signs.

### Exact isolation

On each half put r=±q, 0<q<1. For a power polynomial of degree at most n use Bernstein coefficients b_j = sum over i≤j of a_i binom(j,i)/binom(n,i), with the sign of the chart half included in a_i. Multiply by the common positive 4096 n! after checking rational denominators. Subdivide at 1/2 by integer de Casteljau steps with common positive scaling. Ignoring zero coefficients, zero sign changes exclude all interior roots and one sign change gives exactly one by Descartes' rule after q=x/(1+x). At a split, record an exact midpoint root once and recurse on open children. Endpoints never contribute twice. At depth 64 accept only zero or one variation. A remaining ambiguity or a vanishing initial endpoint returns undecided.

## Angle verification and stopping rules

For each nonfixed representative enclose the positive lift by 2 atan(√((1−c)/(1+c))) and π by 4 atan(1). Apply the sign before constructing the rational box. Each angle interval must have width less than 2^−24. Put its rational midpoint at the center of a lift with radius 2^−24 radians per coordinate. The true lift is strictly inside this box, even for an exact zero. Require a public 2D Krawczyk UNIQUE_ROOT for the **original** F and H at the fixed midpoint parameters, then read Hessian signs on the entire lift. These local tests check the representatives. Completeness and ownership come from the disjoint classes and exact isolation above, independent of overlaps between lift boxes. A NO_ROOT contradiction aborts.

Every curve test uses closed interval arithmetic at 128 bits with a cache local to each model and backend. Search lower half first from [−1,1], normal before unequal, positive orientation first. A cell has at most 4,096 curve nodes in all (depth 20) and independently 4,096 Bernstein nodes (depth 64). A curve still touching at the limit or an inseparable parameter boundary gives BOUNDARY. Node exhaustion gives INNER_LIMIT. Other mathematical stops are DEPTH, OVERLAP, SIGN or KRAWCZYK. No partial counts are published. Software exceptions propagate. **If minima − saddles + maxima differs from zero for a completed cell, stop with an error.** Euler is never used to assign a count.

## Ledger contract

Use one header per job, with full bounds [−8,8] × [−4,4]. Bisect u six times, then v six times. The full grid costs 8,191 outer calls, with no exclusions. In a pilot, stop a subtree as X_PILOT as soon as it contains no chosen index. Its region is a union of predeclared closed nonsample cells. Shared faces have zero area and all sampled cells include their own boundaries. Pilot CSVs contain only the 24 selected indices. No classification of other cells is performed.

The 11 observations per leaf are listed in the header. The last two enclose a full period with margin. The replay checks the ledger and these probes. It cannot validate the elimination, certify the type breakdown or rerun the inner classification. The driver separately checks CSV identities, statuses, totals, reasons and Euler against the ledger. The registered model names are **coupled** (k=1/2) and **independent** (k=0).
