# Experiment 5-1 primary bundle — preregistration

Date: 2026-12-16, Asia/Tokyo. Author: Astra / ChatGPT.
Evidence grade: **DIAGNOSTIC_ONLY**.

Parent: `cotaxxxx/GeoEnclosure` at
`10bfc1eb4b60d84594215f904a4f7efd394906e5` (package 0.3.2).
Branch: `astra/billiard-5-1-20261216`.
Only `examples/billiard-5-1/` is changed.

The user's supplied design and request, and the explicitly named ruling,
are the authority. The latest ruling resumes 5-1 on 2026-12-16 and makes
inclusion in GeoEnclosure 1.0 conditional on timely publication. A full
4096-cell run requires a later Judge execution approval and belongs to Dig.

## Scope and provenance

Both c=1/50 (main) and c=0 (check) use the same width solver, the same closed
64 by 64 grid, the same angular search and the same interval budgets.
No sealed cell answer, its generating script, Muse bundle, `chat_checks/`,
`preview_5_1.png`, or `preview_5_1_fast.py` was read.

**Disclosure:** the required ruling document itself unexpectedly included
aggregate counts for the sealed check answer. Those aggregate numbers became
visible when the ruling was read. No sealed file was opened. No cell labels,
boundary locations from that answer, preview, or independent implementation
were used. The smoke cells below were selected from the design's published
grid and boundary equation only. Do not describe this work as blind to every
aggregate statistic. Subagents assisting this positive bundle are members of
the same positive team; they are not Muse or an independent checker.

## The five required choices

1. Measure the width derivative F=W' in **normal angle** theta. Supports are
   the inverse Gauss map A(phi)=phi-atan(r'/r), A'=N/(r^2+r'^2)>0.
2. Opposite outward normals select distinct support points, so the diagonal
   of the two-point distance formulation is absent. No small-angle division
   or removable singularity is silently evaluated.
3. Normal directions are modulo pi. Reflection reduces the circle to
   theta in [0,pi/2]; each endpoint root counts once and each interior root
   counts twice. Adjacent unresolved angular leaves are merged before roots
   are counted. Shared faces never create duplicate roots.
4. Use the public sqrtp API for R=S*sqrtp(S)/N, S=r^2+r'^2. At roots, W=L;
   H=R1+R2-W and B=(R1-W)(R2-W) determine the strict stability type.
   H<0 is hyperbolic; H>0 and B>0 is elliptic; H>0 and B<0 is inverse
   hyperbolic. The algebra and the trace 4g1g2-2 are derived in METHOD.md.
5. Every closed parameter cell must have one common type tuple for all of
   its points. Any unresolved g1g2=0 or 1, loss of uniform root brackets,
   or numerical budget exhaustion remains UNDECIDED. No sampled count is
   promoted to a cell claim.

## Convexity before counting

For each original cell, put x=cos(phi), r=P(x), and enclose
N=P^2+2(1-x^2)P_x^2-P((1-x^2)P_xx-xP_x) on a binary cover of [-1,1].
Every leaf must prove both P>0 and N>0. Bisect at the rational midpoint,
lower child first; depth at most 12 and at most 8191 calls. Failure raises
ConvexityError and stops the bundle. It is not converted to an undecided
cell. The minimum positive N lower bound eta is reused by all parameter
children. For the opposite support, replacing c by -c is the exact polar
shift phi->phi+pi, so the same whole-angle lower bound applies.

## Fixed numerical rules

- Public interval precision: 128 bits, on both backends. Intermediate
  geometric stages are explicitly enlarged to a dyadic grid of 80 fractional
  bits. This coarsening uses exact integer floors and ceilings of public
  Interval.bounds(); no binary float controls a proof decision.
- Production backend: **stdlib**. Small trials: **stdlib and arb**. Arb must
  have python-flint 0.9.0 and the exact FLINT version recorded in its header.
- pi is enclosed as 4*atan(1). The search variable is t=theta/pi.
- Support angles start in theta+[-1/2,1/2], justified analytically by
  r>=171/200 and |r'|<=9/25. For speed, eight ordinary floating-point Newton
  steps at parameter midpoints propose a rational center. Try radii
  2^k/256, k=0,...,7; accept a proposed interval **only** if public interval
  evaluations prove strict opposite endpoint signs for the entire parameter
  box and target angle. Failure retains the analytic initial enclosure.
  Next take at most 20 interval-Newton steps; stop early at width <=2^-60 or
  if improvement is under 2%. When no proposal was certified, follow with
  12 monotone lower endpoint and 12 monotone upper endpoint bisections.
  Floating point supplies no evidence; geometry uses only a certified
  interval. This changes speed, not the mathematical acceptance condition.
- Normal support bounds for a whole t interval are the hull of the two
  endpoint inverses, by monotonicity. For c=0 the two identical shifted
  support problems share cached values; no answer formula is used.
- Angular search starts on [0,1/2], bisects lower first, max depth 9 and
  max 2047 band calls per parameter attempt. Exclude on a strict sign of F.
  A candidate band with strict H and a strict stability type may stop at
  depth 4 or later. Otherwise split until depth 9.
- Tighten F on an angular band using the mean-value enclosure
  F(mid)+H(band)*pi*(t-mid). On a band touching a symmetry endpoint, also
  intersect with the corresponding enclosure from that exact endpoint zero.
- Merge adjacent nonexcluded leaves. Uniform strict H proves monotonicity
  on the connected block; signs on adjacent excluded leaves prove its end
  signs. A block with equal nonzero end signs has no root. Opposite signs
  with the correct orientation prove one interior root per parameter.
  Endpoint blocks use the exact symmetry zero. Types must agree over all
  candidate leaves in a root block.
- If the parameter attempt is unresolved, subdivide a,b,a at exact
  midpoints, depth at most 3, at most 15 attempts. A counted parent requires
  both children counted with the same tuple. If the first child is unresolved,
  retain the second as explicitly unvisited and stop that parent search.
- Every counted parameter subbox and original cell must satisfy
  n_h=n_e+n_i and n_h>=1. A violation raises InvariantError and stops.
- The native outer tree makes six a splits, then six b splits, with budget
  8191. No parameter cell is removed from the denominator.

## Twenty-four smoke cells, fixed for both models and backends

The exact machine-readable selection is prereg/smoke_cells.json. The same
selection is used for main/stdlib, main/arb, check/stdlib, check/arb. (The
backend name in commands is `stdlib`.)

| Purpose | (i,j) |
|---|---|
| Origin neighborhood | (0,31), (0,32), (1,31), (1,32) |
| Both signs of the absolute-b=a/4 boundary near i=8 | (8,27), (8,28), (8,35), (8,36) |
| Boundary near i=24 | (24,19), (24,20), (24,43), (24,44) |
| Boundary near i=48 | (48,7), (48,8), (48,55), (48,56) |
| Interior and high-a center | (16,32), (32,32), (63,31), (63,32) |
| Plane corners | (0,0), (0,63), (63,0), (63,63) |

In smoke mode, the native cover groups unselected regions as INCOMPLETE
without invoking the cell solver. Its fixed horizontal probes may still be
evaluated by the native writer on those coarse unselected leaves. Only the
24 registered cells receive convexity and orbit computations and CSV rows.
This is not a full-grid execution. No additional exploratory cells are used.

## Records and replay

The exact native headers are the four prereg/*_*.header.jsonl files; their
SHA-256 values are registered before any model evaluation. Production uses
the two *_stdlib.header.jsonl files. The native observed expressions are
N0,Npi,L,H0,P0 of the mandatory horizontal orbit, and the kernel actually
uses those expressions. COUNTED becomes DECIDED roots=k where
k=n_e+n_h+n_i; UNDECIDED remains native UNDECIDED.

The variable geometric proof is stored in certificate-ledger.jsonl, with
the schema in CERTIFICATE_FORMAT.md. It records the original convexity
cover, every attempted parameter subbox, angular leaves, support enclosures,
all W,F,H,B and radius observations, and root blocks. check.verify replays
all native leaves; verify.py checks and re-evaluates the companion proof.
This is self replay, not the independent Muse validation.

## Authorized execution boundary

Method, implementation, exact headers, smoke selection and schema are
committed before the first trial. Compile/static review and header generation
do not count as parameter computations. Four smoke runs execute sequentially
in fresh output directories. All exceptions and any implementation repairs
are recorded. No full run is authorized by this registration. Dig must obtain
a later Judge execution commit, verify it, and supply --judge-execution with
that 40-character SHA. Full mode also requires the research-PC hostname and
the registered production backend. No force push and no package changes.
