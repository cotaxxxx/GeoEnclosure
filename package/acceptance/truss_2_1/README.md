# Experiment 2-1 · equilibria of two elastic bars

[problem.py](problem.py) defines the load domains and the classifier. The [registration](../REGISTRATION.md) lists the two full domains and the small test patches. Only the outer load box contributes to the ledger area.

## Model and grid

Let $A=(-1,0), B=(1,0), p=(x,y), r=|p-A|, s=|p-B|$ and $L=\sqrt{26/25}$. For a prescribed load $P$, count distinct positions satisfying
$$
2p-L\left((p-A)/r+(p-B)/s\right)=P .
$$
The force is undefined at either support.

| Range | Closed load domain | Position condition |
|---|---|---|
| ① | $\lvert P_x\rvert\le 3/10,\ \lvert P_y\rvert\le 3/400$ | Both lengths in $[4L/5,6L/5]$, including equality |
| ② | $\lvert P_x\rvert,\lvert P_y\rvert\le 3/2$ | All finite positions with $r,s>0$ |

Every load in a closed cell must have the reported count. Neighboring claims both cover their common edge. No load is pre-excluded. A restriction on physical lengths belongs to the equation being counted. The classifier requests bisection of the larger remaining number of grid steps, breaking ties in favor of axis 0. Each full axis therefore receives six bisections. The package visits the full binary tree, writes the ledger and accounts for the budget. In a smoke patch the target grid step stays unchanged.

## A one-dimensional parameter for every equilibrium

Reflection in each coordinate axis maps solutions bijectively to solutions for the reflected load, interchanging the two supports when necessary. Thus use $a=|P_x|/2,\ b=|P_y|/2$, both at most 3/4. This preserves the count for each individual load, including axis loads.

Define $m=(r+s)/2,\ n=(r-s)/2,\ D=m^2-n^2=rs>0$. Geometry gives
$$
 m\ge1,\quad |n|\le1,\quad x=mn,\quad y^2=(m^2-1)(1-n^2).
$$
Choose a unit pair $(c,d)$ up to simultaneous sign, with
$$
 d^2=(m^2-1)/D,\quad c^2=(1-n^2)/D,\quad cd=-y/D.
$$
These equations define a unique point of the real projective line, including horizontal positions inside and outside the supports. In particular $m^2c^2+n^2d^2=1$. Put $T=m-Ld^2$. Taking components in the balance equation gives
$$
 a=nT,\qquad b=cd(Lm-D),\qquad c-bd=cmT .
$$
Squaring the last identity and adding $a^2 d^2$ yields
$$
 T^2=(c-bd)^2+a^2d^2.
$$
The remaining scalar equation is
$$
 G=(c-bd)(d+bc)-cd(a^2+LT)=0.
$$
Indeed, using the formula for $T^2$, $dG=(c-bd)-cT(T+Ld^2)$. For $d=0$ the equilibrium condition gives $b=0$ directly.

**Inverse and exceptional cases.** Fix the load and a branch (the sign of $T$). At a root of $G$ with $T\ne0$, set $m=T+Ld^2$ and $n=a/T$. Require $m>|n|$.

- If $d\ne0$, the identity for $dG$ gives $c-bd=cmT$.
- If $d=0$, then $G=b$, so $b=0$. Now $T^2=c^2=1$ and $m=T=\pm1$. The condition $m>|n|$ selects $m=1$, giving $c-bd=c=cmT$.

In both cases, substituting $c-bd=cmT$ and $a=nT$ into the equation for $T^2$ gives $m^2c^2+n^2d^2=1$. With $D=m^2-n^2$, this implies $m^2-1=d^2D$ and $1-n^2=c^2D$. Thus $p=(mn,-cdD)$ has distances $m+n,m-n$ and recovers the original load. In particular, $bd=c(1-mT)=cd^2(Lm-D)$, and the case $d=0$ already gives $b=0$. After applying the position conditions for the chosen range, the correspondence is one-to-one between admissible roots with $T\ne0$ on the fixed branch and equilibria on that branch.

**Why the branch matters.** In range ② a single projective point can represent two distinct equilibria.

- At zero load, the positions $(L,0)$ and $(-L,0)$ both give $m=L$, $[c:d]=[0:1]$ and $T=0$, with $n=1$ and $n=-1$, respectively. Division by $T$ cannot recover $n$ here.
- For $b=0$ and $0<a<L-1$, the same point $[0:1]$ gives $T=\pm a$. The positive branch gives $m=L+a$, $n=1$ and $p=(a+L,0)$. The negative branch gives $m=L-a$, $n=-1$ and $p=(a-L,0)$. Both satisfy $m>1$.

The classifier tests the two signs of $T$ separately on the reciprocal chart. A solution with $T=0$ requires $a=0$, $c=bd$ and $m=Ld^2$. If $m<1$, no such solution is possible. If a sector cannot rule out an admissible solution with $T=0$, the classifier leaves the load cell undecided with reason `SINGULARITY`.

## Charts and admissibility

Use the following closed charts. Their formulas are G multiplied by the positive factor $1+u^2$. Set $C=1-a^2-b^2$.

- On the core $z=d/c\in[-1,1]$, set $h=1-bz$. Here $T\ge 1-L/2>0$ at any solution. Use
$$
 T=\sqrt{(h^2+a^2z^2)/(1+z^2)},\qquad F=b(1-z^2)+z(C-LT).
$$
At a zero $m=h/T,\ n=a/T$. Positive lengths require $h>a$. In ① test $(h-a)/T\ge4L/5$ and $(h+a)/T\le6L/5$. Use strict separation for a certificate and return `BOUNDARY` if equality cannot be separated. In ①, $m\le6L/5,\ |n|\le L/5$, so $z^2=(m^2-1)/(1-n^2)\le ((6L/5)^2-1)/(1-(L/5)^2)<1$. The core therefore covers the entire physical domain.
- In ② also take $t=c/d\in[-1,1]$, separately for each sign of T. Use
$$
 T=\pm\sqrt{((t-b)^2+a^2)/(1+t^2)},\qquad F=t(C-LT)-b(1-t^2).
$$
At a zero with $T\ne0$, $m=T+L/(1+t^2)$. Since $d\ne0$, $m>1$ is necessary and sufficient for $m>|n|$. Reject sectors with upper bound $m<1$. If admissibility or separation from $T=0$ remains uncertain, report `SINGULARITY`. For negative T, even the bound $m\le L/(1+t^2)$ often suffices.

The positive charts meet at $z=t=\pm1$. The negative branch cannot reach their seams since there $m\le L/2<1$. Horizontal outer positions correspond to $t=0$. No infinite spatial cutoff is needed.

## Certifying a whole cell and counting at one load

Partition each chart into 256 fixed closed sectors. All interval tests except the final crossing count use **the entire load cell**. Discard a sector when F excludes zero or every possible zero fails the position constraints strictly. In other sectors establish strict admissibility, nonvanishing T and a strict sign for the derivative **at all possible zeros**. This qualifier matters. The following formulas need not bound derivatives away from the zero set.

At a zero, differentiating $T^2$ and substituting $F=0$ gives $T'=-Lz/(1+z^2)^2$ in the core and $T'=Lt/(1+t^2)^2$ in the reciprocal chart. Write $K(u)=L^2u^2/(1+u^2)^2$. Then at a zero
$$
 F'_z=C-LT-2bz+K(z),\qquad
 F'_t=C-LT+2bt-K(t).
$$
Away from coordinate zero, $F=0$ also gives $F'_z=K(z)-b(z+1/z)$ and $F'_t=b(t+1/t)-K(t)$. Either strict interval sign suffices. An unresolved sign gives `SIGN`.

The admissible simple zeros continue locally with load by the implicit function theorem. The projective parameter is compact. A sequence of admissible zeros tending to a singularity, a support or a physical length boundary would have a limiting sector where strict separation failed. Such a cell receives no count. With these failures excluded, every limiting admissible zero is simple, and compactness rules out additional roots appearing elsewhere. At the seams the coordinates are reciprocal with nonzero transition derivative, so continuation can cross the seam. The count is locally constant and hence constant on the connected load cell.

At the midpoint load, require strict endpoint signs on every active sector. If a root could sit on a shared endpoint, including a seam, return `BOUNDARY`. In one active sector all possible roots are simple crossings in the same direction. Two consecutive simple crossings would have opposite directions. Thus opposite endpoint signs count exactly one root, equal signs count none. The strict endpoint checks avoid counting any crossing twice. This count applies throughout the cell by continuation. A count of zero is `NO_SOLUTION`.

The six replay quantities are a, b, their squared norm, L and the two positive-branch seam values in core order. Replay checks these measurements. The reduction, derivative identities and continuation argument require separate mathematical review. No published solution count or position enters this construction.
