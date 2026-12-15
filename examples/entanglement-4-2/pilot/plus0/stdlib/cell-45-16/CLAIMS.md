# GeoEnclosure 0.3

    problem = 4-2 plus0 pilot (45,16)
    formula = rho=p*Phi+ + (1-p)*(q*|+0>|+0>^dagger + (1-q)*I/4), Phi+ denotes the Bell projector. T is the Pauli correlation matrix. U=T^T*T, W=U-(tr(U)-1)*I. Probes in order are det(rho^TB) and principal minors W[x,y,z,xy,xz,yz,xyz].
    axis 0 = p [45/64,23/32]
    axis 1 = q [1/4,17/64]
    claim = Classify each complete closed 1/64 by 1/64 cell as SEP, ENT or BELL only with one uniform strict certificate across its entire cover.
    boundaries = Both cells include their common edge. Equality at a classification boundary prevents counting. No point counts are added.
    singularities = なし
    excluded = なし
    evidence_grade = DIAGNOSTIC_ONLY
    calls = 1 / 1
    limits = Per cell, at most 511 inner box sign tests including the root at depth 0, maximum depth 14. Bisect the longer side, p on ties, lower first. Stop on a missing or mixed certificate.
    backend = stdlib
    ledger_sha256 = 797a50dae7db69b3d3d6bc6a1c4081e56c6e39dead97c58fa47b81970695e7ed

| 区分 | 葉数 | 葉数比 | 体積 | 体積比 |
|---|---:|---:|---:|---:|
| 主張 claimed | 1 | 1 | 1/4096 | 1 |
| 除外 excluded | 0 | 0 | 0 | 0 |
| 未決 undecided | 0 | 0 | 0 | 0 |
| 全体 total | 1 | 1 | 1/4096 | 1 |

## 内訳

    主張 claimed DECIDED ANSWER 1 1/4096 1 BELL
