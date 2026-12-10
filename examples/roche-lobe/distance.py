"""Reader mathematics: elementary interval bounds and distance-polynomial isolation."""
from fractions import Fraction as Q
from protocol import CFG, pack


def lower_bounds(l, h):
    # Positive denominators. The numerator and the two factors may attain
    # their extremes at different endpoints, which is why this test splits.
    return (4*(1-h)/(1+8*(1-l)),
            4*(1-h)/((4-(1-h)**2)*(4-l*l)),
            Q(1, 2))


def equation(branch, m, u):
    w = 1-m
    if branch == 1:
        return (u-w)*u*u*(1-u)**2 + w*u*u - m*(1-u)**2
    a = (1+u)**2
    if branch == 2:
        return (u+w)*u*u*a - w*u*u - m*a
    return (u+m)*u*u*a - w*a - m*u*u


def excess(d):
    return (d-1)**2 * (1+2/d)


def excess_interval(a, b):
    endpoints = (excess(a), excess(b))
    return (Q(0) if a <= 1 <= b else min(endpoints), max(endpoints))


def point(m):
    baseline = 3-m*(1-m)
    values, roots = [], []
    for branch in (1,2,3):
        l, h = Q(0), Q(1 if branch == 1 else 2)
        for _ in range(CFG["steps"]["reader"]):
            u = (l+h)/2
            sign = equation(branch,m,u)
            if sign == 0:
                l = h = u
                break
            if sign > 0:
                h = u
            else:
                l = u
        roots.append(pack((l,h)))
        if branch == 1:
            near, far = (1-h,1-l), (l,h)
        elif branch == 2:
            near, far = (1+l,1+h), (l,h)
        else:
            near, far = (l,h), (1+l,1+h)
        heavy = excess_interval(*near)
        light = excess_interval(*far)
        values.append(pack(tuple(baseline+(1-m)*a+m*b for a,b in zip(heavy,light))))
    tail = pack((baseline,baseline))
    return {"variable":"positive stellar distance","roots":roots,"C":values+[tail,tail]}
