# GeoEnclosure 0.3

    problem = 4-3 step pilot (21,15)
    formula = Bound states in a unit well, sigma=1/4. Match the two inward solutions at the midpoint. At epsilon=w^2, d=w^2-sigma, u=Rw/2, z=R*sqrt(abs(d))/2, A=cos(u). X is the right solution, F the matching determinant. Use only the pair for sign(d), scaled by sqrt(abs(d)) for nonzero d and unscaled at zero. Probes are pi then lower-left and upper-right R,w,d,u,z,A,Xplus,Fplus,Xminus,Fminus,Xzero,Fzero.
    axis 0 = R [21/4,11/2]
    axis 1 = w [15/64,1/4]
    claim = A single number of bound states for every point of each closed 1/4 by 1/64 cell, by monotonicity and two threshold phase counts.
    boundaries = Shared edges included on both sides. Only 0 < epsilon < w^2 counts. R=0 or w=0 has zero states. Do not add counts across cells.
    singularities = Use the linear propagator at epsilon=sigma. Unresolved signs remain open.
    excluded = なし
    evidence_grade = DIAGNOSTIC_ONLY
    calls = 1 / 1
    limits = Per cell two opposite-corner threshold evaluations, inner depth 0, no parameter or energy bisection. At most 3 period comparisons per oscillatory half per corner. The outer grid has depth 12 in full.
    backend = stdlib
    ledger_sha256 = 9949e74cf0568a2cbf7b84191b44ff4c4df8a23edf60ba8a071f3356b8da538d

| 区分 | 葉数 | 葉数比 | 体積 | 体積比 |
|---|---:|---:|---:|---:|
| 主張 claimed | 1 | 1 | 1/256 | 1 |
| 除外 excluded | 0 | 0 | 0 | 0 |
| 未決 undecided | 0 | 0 | 0 | 0 |
| 全体 total | 1 | 1 | 1/256 | 1 |

## 内訳

    主張 claimed NO_SOLUTION NO_SOLUTION 1 1/256 1 -
