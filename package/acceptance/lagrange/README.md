# Worked Example 1 · planar circular restricted three-body problem

The input is a closed mass interval inside $0<\mu<1$. In normalized barycentric coordinates the primaries have masses $1-\mu,\mu$ and positions $(-\mu,0),(1-\mu,0)$. The full registered interval is [1/10000,1/2]. The definition and classifier are in [problem.py](problem.py). [Registration](../REGISTRATION.md) fixes the smaller cases separately.

## Equation and domain

Put $t=x+\mu$, $r^2=t^2+y^2$, $s^2=(t-1)^2+y^2$, $U=(1-\mu)/r^3$ and $V=\mu/s^3$. The two collision points are outside the equation's domain. All masses in the mass interval remain in the ledger. The gradient of the effective potential
$(x^2+y^2)/2+(1-\mu)/r+\mu/s$ is

$$
F=(t(1-U-V)+V-\mu,\ y(1-U-V)).
$$

## Exhausting the plane

**Axis.** On $y=0$ the first component is
$$
f(t)=t-\mu-(1-\mu)\operatorname{sgn}(t)/t^2
              -\mu\operatorname{sgn}(t-1)/(t-1)^2 .
$$
On every connected component of the punctured axis, $f'=1+2U+2V>0$. Each bracket in `BRACKETS` lies strictly inside a different component, and they represent all components. The outer endpoints are finite test points beyond the primaries. The inner offsets use a small dyadic distance from the poles. The classifier requires a strict negative enclosure on the left and a strict positive enclosure on the right, uniformly over the mass box. Continuity gives existence and strict monotonicity gives uniqueness on the entire component, including both parts outside the bracket. Each successful bracket contributes one. Failure to separate a sign gives `SIGN`.

**Off the axis.** If $y\ne0$, the second equation forces $U+V=1$. The first then gives $V=\mu$. Since both masses are positive these equalities are equivalent to $r=s=1$. Subtracting squared distances gives $2t=1$, then $y^2=1-t^2$. The classifier checks strict positivity, encloses the square root, separates both signed branches and counts each once. Conversely these intersections satisfy both original equations. The three subsets $y=0$, $y<0$, $y>0$ are disjoint.

The count is accumulated from the tests. No target number, known equilibrium coordinates or solution catalog enters the decision. Replay quantities are the two masses, the six signed bracket values in bracket order and the squared height. Replay verifies these enclosures. The analytic reduction and exhaustiveness require mathematical review. Each mass box uses one outer call on its own backend.
