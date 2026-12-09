"""Count distinct positive radii with a rational Sturm polynomial; handle poles directly."""
from fractions import Fraction as F
import sympy as sp
from common import need

def point(g, u, v):
    g, u, v = (F(g), abs(F(u)), abs(F(v)))
    need(0 < g < 1, 'shear domain')
    a, b, d = (1 - g, 1 + g, 2 * g)
    P, Q = ((b * u / d) ** 2, (a * v / d) ** 2)
    discriminant = (1 - P - Q) ** 3 - 27 * P * Q
    unit = u * u + v * v - 1

    def side(q):
        return 'in' if q < 0 else 'out' if q > 0 else 'on'
    star, circle = (side(-discriminant), side(unit))
    stats = {'astroid_polynomial': str(discriminant), 'cut_residual': str(unit)}
    if 'on' in (star, circle):
        n = None
    elif u == v == 0:
        n = 4
        stats['route'] = 'origin'
    elif v == 0 or u == 0:
        coord, cusp = (u, d / b) if v == 0 else (v, d / a)
        n = 1 + int(coord < 1) + 2 * int(coord < cusp)
        stats['route'] = 'axis plus degenerate denominator'
    else:
        r = sp.Symbol('r')
        h = sp.Poly(u * u * (b * r - 1) ** 2 + v * v * (a * r - 1) ** 2 - (a * r - 1) ** 2 * (b * r - 1) ** 2, r, domain='QQ')
        need(h.eval(1 / a) != 0 and h.eval(1 / b) != 0 and (h.eval(0) != 0), 'pole or endpoint')
        n = int(h.sqf_part().count_roots(0, sp.oo))
        stats.update(route='positive Sturm roots', coefficients=[str(c) for c in h.all_coeffs()])
    return dict(star=star, circle=circle, count=n, detail=stats)
