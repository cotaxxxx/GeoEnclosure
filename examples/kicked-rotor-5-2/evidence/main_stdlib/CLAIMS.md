# GeoEnclosure 0.3

    problem = Kicked rotor 5-2 primary main, c=3/2
    formula = f(x)=K sin(x)+L cos(x)+c sin(2x), c=3/2. T(x,p)=(x+p+f(x),p+f(x)) mod 2*pi. y_k=x+f(x)/2+k*pi. S_k=f(x)+f(y_k), P_k=(2+f'(x))(2+f'(y_k)). Native probes in order: pi=4 atan(1), R=sqrt(K^2+L^2), M=R+c, Bmin=4-2c-R, D2=R+4c, f(0), f'(0), S_0(0), P_0(0), S_1(0), P_1(0). They bound the lifts, divided difference and derivatives, and anchor mean-value intervals at the seam. On the adaptive angular cover angles.jsonl records f, S_k-2*pi*m or the continuous 2*S_0/f, and the root orientation/type witnesses f' or P_k (also f for the divided branch).
    axis 0 = K [0,2]
    axis 1 = L [0,2]
    claim = COUNTED certifies one constant tuple (f_e,f_h,f_i,n_e,n_h,n_i) of nondegenerate fixed points and unordered exact period-two orbits on the entire closed parameter cell. The native label roots=k uses the sum of the six counts. cells.csv and angles.jsonl give their breakdown. Require f_h=f_e+f_i and n_h=n_e+n_i-f_i. No claims about quantum dynamics.
    boundaries = Closed K=[i/32,(i+1)/32], L=[j/32,(j+1)/32], i,j=0..63. Shared faces carry both claims. Angular endpoints 0 and 2*pi are identical. Count cyclic sign crossings, never one per band. Both lifts k=0,1 and m=-1,0,1 subject to |m|*pi<=M. Ordered partners have k'=(k+m) mod 2. Divide totals by two.
    singularities = Fixed points f=0 are counted separately. At k=m=0 use 4+integral_0^1 f'(x+t*f(x)/2)dt at and near f=0. No root with a possible diagonal contact, trace +2 or -2, or unresolved branch contributes to a counted cell.
    excluded = なし
    evidence_grade = DIAGNOSTIC_ONLY
    calls = 341 / 8191
    limits = Six K then six L halvings, lower first, 8191 outer calls. In smoke only, maximal subtrees without selected cells are INCOMPLETE. Within each cell bisect K,L,K,L, depth <=4, <=31 attempts. Stop at first undecided child. At most seven circles per attempt. For each circle bisect x/(2*pi) lower first, depth <=13, <=2047 band visits including parents. A signed exclusion can stop at any depth, a simple typed candidate at depth >=6. Test cyclic groups once per complete circle. Terminal signs on outward 2^-48 grid. Partial evidence cannot certify a cell. Save variable sign and stability observations with their bands in angles.jsonl. See METHOD.md.
    backend = stdlib
    ledger_sha256 = cd3d687d4ebeda59cf743df9c81cf1db5bdf652d0e7872162d152de1be4d593f

| 区分 | 葉数 | 葉数比 | 体積 | 体積比 |
|---|---:|---:|---:|---:|
| 主張 claimed | 22 | 22/171 | 11/512 | 11/2048 |
| 除外 excluded | 0 | 0 | 0 | 0 |
| 未決 undecided | 149 | 149/171 | 2037/512 | 2037/2048 |
| 全体 total | 171 | 1 | 4 | 1 |

## 内訳

    主張 claimed DECIDED ANSWER 2 1/512 1/2048 roots=4
    主張 claimed DECIDED ANSWER 7 7/1024 7/4096 roots=5
    主張 claimed DECIDED ANSWER 10 5/512 5/2048 roots=6
    主張 claimed DECIDED ANSWER 2 1/512 1/2048 roots=7
    主張 claimed DECIDED ANSWER 1 1/1024 1/4096 roots=8
    未決 undecided UNDECIDED INCOMPLETE 147 509/128 509/512 -
    未決 undecided UNDECIDED SIGN 2 1/512 1/2048 -
