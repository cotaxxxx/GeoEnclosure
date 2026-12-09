"""Independent projective angular root count in Q[t]; ascending coefficient order."""
from fractions import Fraction as F
from common import need, Unresolved, CFG

def trim(p):
    p = list(map(F, p))
    while p and p[-1] == 0:
        p.pop()
    return p

def deriv(p):
    return trim([j * p[j] for j in range(1, len(p))])

def times(p, q):
    if not p or not q:
        return []
    c = [F(0)] * (len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            c[i + j] += a * b
    return trim(c)

def divide(p, q):
    p = trim(p)
    q = trim(q)
    if not q:
        raise ValueError('zero polynomial divisor')
    s = [F(0)] * max(0, len(p) - len(q) + 1)
    while p and len(p) >= len(q):
        n = len(p) - len(q)
        a = p[-1] / q[-1]
        s[n] = a
        for i, v in enumerate(q):
            p[i + n] -= a * v
        p = trim(p)
    return (trim(s), p)

def squarefree(p):
    a, b = (trim(p), deriv(p))
    while b:
        a, b = (b, divide(a, b)[1])
    q, rem = divide(p, a)
    need(not rem, 'gcd division')
    return q

def variations(signs):
    return sum((a != b for a, b in zip(signs, signs[1:])))

def query(p, h):
    n = divide(times(deriv(p), h), p)[1]
    if not n:
        return 0
    seq = [p, n]
    while True:
        rem = divide(seq[-2], seq[-1])[1]
        if not rem:
            break
        seq.append([-a for a in rem])
    plus = [1 if c[-1] > 0 else -1 for c in seq]
    minus = [s * (-1) ** (len(c) - 1) for c, s in zip(seq, plus)]
    return variations(minus) - variations(plus)

def positive_angle_roots(p, h):
    f = squarefree(p)
    linear = query(f, h)
    quadratic = query(f, times(h, h))
    need(0 <= linear + quadratic <= 2 * (len(f) - 1) and (not (linear + quadratic) % 2), 'Tarski parity/range')
    return ((linear + quadratic) // 2, linear, quadratic)

def cube_interval(q):
    if q == 0:
        return (F(0), F(0))
    lo, hi = (F(0), max(F(1), q))
    for _ in range(CFG['cube_steps']):
        mid = (lo + hi) / 2
        if mid ** 3 == q:
            return (mid, mid)
        if mid ** 3 < q:
            lo = mid
        else:
            hi = mid
    return (lo, hi)

def point(g, u, v):
    g, u, v = map(F, (g, u, v))
    need(0 < g < 1, 'shear domain')
    a, b, d = (1 - g, 1 + g, 2 * g)
    aa = (b * u / d) ** 2
    bb = (a * v / d) ** 2
    al, ah = cube_interval(aa)
    bl, bh = cube_interval(bb)
    lo, hi = (al + bl, ah + bh)
    if 1 - aa - bb >= 0 and (1 - aa - bb) ** 3 == 27 * aa * bb:
        star = 'on'
    elif hi < 1:
        star = 'in'
    elif lo > 1:
        star = 'out'
    else:
        raise Unresolved('algebraic star sign')
    if hi - lo > F(CFG['cube_width']):
        raise Unresolved('cube-root sum width')
    s = 1 - u * u - v * v
    circle = 'in' if s > 0 else 'out' if s < 0 else 'on'
    info = {'cube_sum': [str(lo), str(hi)], 'cut_margin': str(s)}
    if 'on' in (star, circle):
        n = None
    else:
        pol = trim([-a * v, 2 * (d + b * u), 0, 2 * (b * u - d), a * v])
        sign = trim([1 + u, 2 * v, 1 - u])
        n, t1, t2 = positive_angle_roots(pol, sign)
        inf = int(v == 0 and 1 - u > 0)
        n += inf
        info.update(angle_coefficients=list(map(str, pol)), radius_coefficients=list(map(str, sign)), tarski_K=t1, tarski_K2=t2, projective_infinity=inf)
    return dict(star=star, circle=circle, count=n, detail=info)
