# GeoEnclosure 0.1

    problem = Worked Example 1 / planar Lagrange equilibria / full
    formula = t=x+mu, r=norm(t,y), s=norm(t-1,y), U=(1-mu)/r^3, V=mu/s^3. Solve (t*(1-U-V)+V-mu,y*(1-U-V))=(0,0). Probes: masses mu,1-mu, axial Fx at -2,-1/128,1/128,127/128,129/128,3 and the squared height of the unit-circle intersections.
    axis 0 = mu [1/10000,1/2]
    claim = Count all distinct finite planar equilibria for every mass in the closed interval.
    boundaries = Both mass endpoints included. Separate y=0 from y>0 and y<0.
    singularities = The two primaries r=0 and s=0 are outside the equation's domain.
    excluded = なし
    evidence_grade = DIAGNOSTIC_ONLY
    calls = 1 / 1
    limits = Three axial brackets, six endpoint tests and one circle-intersection test per mass box. No recursive inner search or depth limit (なし).
    backend = stdlib
    ledger_sha256 = 3d034400e55ce68bb1add55af10266ec2b7f2b1446837b62f26250659f65241e

| 区分 | 葉数 | 葉数比 | 体積 | 体積比 |
|---|---:|---:|---:|---:|
| 主張 claimed | 1 | 1 | 4999/10000 | 1 |
| 除外 excluded | 0 | 0 | 0 | 0 |
| 未決 undecided | 0 | 0 | 0 | 0 |
| 全体 total | 1 | 1 | 4999/10000 | 1 |

## 内訳

    主張 claimed DECIDED ANSWER 1 4999/10000 1 roots=5
