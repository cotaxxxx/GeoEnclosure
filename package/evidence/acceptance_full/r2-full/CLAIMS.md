# GeoEnclosure 0.1

    problem = Experiment 2-1 / range 2 / full / grid (0,0) size 64
    formula = A=(-1,0), B=(1,0), r=|p-A|, s=|p-B|, L=sqrt(26/25). Solve 2p-L*((p-A)/r+(p-B)/s)=P. All finite positions with both lengths positive. Probes: a=|Px|/2, b=|Py|/2, a^2+b^2, L, core F(-1), core F(1).
    axis 0 = Px [-3/2,3/2]
    axis 1 = Py [-3/2,3/2]
    claim = Count distinct equilibria in the stated position domain for every load in each closed cell of the original 64 by 64 grid.
    boundaries = Both incident cells include shared loads. Count coincident positions once. Join projective chart endpoints before counting. All finite positions with both lengths positive.
    singularities = At a support the force is undefined. Neither support is an equilibrium.
    excluded = なし
    evidence_grade = DIAGNOSTIC_ONLY
    calls = 8191 / 8191
    limits = Per terminal load cell, at most 768 fixed angular sector tests (3 charts of 256), at most two endpoint sign tests per sector. No recursive inner search or depth limit (なし).
    backend = arb
    ledger_sha256 = 8582e5397743a95e0453f3f78e8ba55d0d2176dbc3e87339108da6633d4d77c8

| 区分 | 葉数 | 葉数比 | 体積 | 体積比 |
|---|---:|---:|---:|---:|
| 主張 claimed | 3376 | 211/256 | 1899/256 | 211/256 |
| 除外 excluded | 0 | 0 | 0 | 0 |
| 未決 undecided | 720 | 45/256 | 405/256 | 45/256 |
| 全体 total | 4096 | 1 | 9 | 1 |

## 内訳

    主張 claimed DECIDED ANSWER 1420 3195/1024 355/1024 roots=1
    主張 claimed DECIDED ANSWER 1900 4275/1024 475/1024 roots=2
    主張 claimed DECIDED ANSWER 56 63/512 7/512 roots=4
    未決 undecided UNDECIDED SIGN 180 405/1024 45/1024 -
    未決 undecided UNDECIDED SINGULARITY 540 1215/1024 135/1024 -
