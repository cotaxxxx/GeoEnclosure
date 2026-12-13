# GeoEnclosure 0.1

    problem = Experiment 2-1 / range 1 / full / grid (0,0) size 64
    formula = A=(-1,0), B=(1,0), r=|p-A|, s=|p-B|, L=sqrt(26/25). Solve 2p-L*((p-A)/r+(p-B)/s)=P. Both lengths in [4L/5,6L/5], endpoints included. Probes: a=|Px|/2, b=|Py|/2, a^2+b^2, L, core F(-1), core F(1).
    axis 0 = Px [-3/10,3/10]
    axis 1 = Py [-3/400,3/400]
    claim = Count distinct equilibria in the stated position domain for every load in each closed cell of the original 64 by 64 grid.
    boundaries = Both incident cells include shared loads. Count coincident positions once. Join projective chart endpoints before counting. Both lengths in [4L/5,6L/5], endpoints included.
    singularities = At a support the force is undefined. Neither support is an equilibrium.
    excluded = なし
    evidence_grade = DIAGNOSTIC_ONLY
    calls = 8191 / 8191
    limits = Per terminal load cell, at most 256 fixed angular sector tests (1 charts of 256), at most two endpoint sign tests per sector. No recursive inner search or depth limit (なし).
    backend = arb
    ledger_sha256 = 278b84792512dd5d325b1fdfea00dfaf375d5776fbb64d71802f52cd2582172c

| 区分 | 葉数 | 葉数比 | 体積 | 体積比 |
|---|---:|---:|---:|---:|
| 主張 claimed | 3704 | 463/512 | 4167/512000 | 463/512 |
| 除外 excluded | 0 | 0 | 0 | 0 |
| 未決 undecided | 392 | 49/512 | 441/512000 | 49/512 |
| 全体 total | 4096 | 1 | 9/1000 | 1 |

## 内訳

    主張 claimed DECIDED ANSWER 1240 279/102400 155/512 roots=1
    主張 claimed DECIDED ANSWER 2464 693/128000 77/128 roots=3
    未決 undecided UNDECIDED SIGN 392 441/512000 49/512 -
