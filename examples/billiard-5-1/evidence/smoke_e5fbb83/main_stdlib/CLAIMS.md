# GeoEnclosure 0.3

    problem = Billiard 5-1 primary: main; c=1/50
    formula = r(phi)=1+a*cos(2*phi)+b*cos(4*phi)+c*cos(3*phi); c=1/50. Count double normals using width W(theta), theta in [0,pi/2]. Endpoints carry weight 1 and interior stationary points weight 2. Fixed probes, in order: N0=u*A, Npi=v*B, L=u+v, H0=u^2/A+v^2/B-L, P0=(1-L/(u^2/A))*(1-L/(v^2/B)); u=1+a+b+c, v=1+a+b-c, A=1+5*a+17*b+10*c, B=1+5*a+17*b-10*c. H0=W''(0); P0=g1*g2 at theta=0. These quantities are used for the mandatory horizontal orbit. All variable support, convexity and root-band observations are recorded with their inputs in certificate-ledger.jsonl, under the preregistered companion schema and verified separately.
    axis 0 = a [0,1/10]
    axis 1 = b [-1/40,1/40]
    claim = On each of the 64 by 64 closed parameter cells, COUNTED means strict convexity and a constant nondegenerate stability tuple (n_e,n_h,n_i) for every parameter, with g1*g2 neither 0 nor 1. DECIDED roots=k has k=n_e+n_h+n_i; cells.csv and the companion certificate ledger bind the tuple to that same cell. Every counted cell must satisfy n_h=n_e+n_i and n_h>=1.
    boundaries = The grid cells are closed: a=[i/640,(i+1)/640], b=[-1/40+j/1280,-1/40+(j+1)/1280]. Shared parameter faces belong to both adjacent uniform claims. Native tiling is binary lower-child-first; zero-measure shared faces do not alter volume accounting. Theta is normal angle modulo pi; reflection gives [0,pi/2] with endpoint weights 1, interior weights 2. Nonoverlapping interior root bands require strict boundary signs; known endpoint roots are handled separately.
    singularities = Opposite support normals exclude coincident endpoints. Every cell must establish r>0 and N=r^2+2*r'^2-r*r''>0 before orbit counting; failure stops the run. No division by a zero-containing interval is accepted as evidence. Unresolved g1*g2=0 or 1 contacts remain UNDECIDED.
    excluded = なし
    evidence_grade = DIAGNOSTIC_ONLY
    calls = 273 / 8191
    limits = Outer binary tiling: six a bisections then six b bisections, 8191 calls; smoke skips maximal subtrees with no preregistered selected cell. Per original cell, strict convexity uses x=cos(phi) in [-1,1], dyadic lower-first bisection, max depth 12 and 8191 calls; failure aborts. Parameter subcells alternate a,b,a, max depth 3 and 15 attempts; an undecided left child leaves the right child explicitly unvisited. Normal-angle t=theta/pi in [0,1/2]: lower-first dyadic tree, max depth 9 and 2047 band calls per parameter attempt; nonzero F excludes a band; a band with strict stable H,B may stop from depth 4; otherwise split. Connected candidate leaves are grouped before counting. Support inversion uses 8 floating-point Newton proposal steps, at most 8 dyadic-radius trials certified exclusively by public interval endpoint signs; then at most 20 interval-Newton steps, and, only if the proposal was not certified, 12 monotone bisections per endpoint. Outward 80-bit dyadic coarsening and API precision 128 apply throughout the proof. No refinement after these registered limits; unresolved boundaries stay UNDECIDED. Record all actual variable observations in the companion ledger.
    backend = stdlib
    ledger_sha256 = 772ceeb2627e63de638d9d2003113ebab824128c5af3571a538f9b2551cb3b8c

| 区分 | 葉数 | 葉数比 | 体積 | 体積比 |
|---|---:|---:|---:|---:|
| 主張 claimed | 18 | 18/137 | 9/409600 | 9/2048 |
| 除外 excluded | 0 | 0 | 0 | 0 |
| 未決 undecided | 119 | 119/137 | 2039/409600 | 2039/2048 |
| 全体 total | 137 | 1 | 1/200 | 1 |

## 内訳

    主張 claimed DECIDED ANSWER 4 1/204800 1/1024 roots=2
    主張 claimed DECIDED ANSWER 11 11/819200 11/4096 roots=4
    主張 claimed DECIDED ANSWER 3 3/819200 3/4096 roots=6
    未決 undecided UNDECIDED BOUNDARY 6 3/409600 3/2048 -
    未決 undecided UNDECIDED INCOMPLETE 113 509/102400 509/512 -
