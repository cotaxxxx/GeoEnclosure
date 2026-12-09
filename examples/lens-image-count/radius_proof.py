"""Radial universal reduction. Symbolic checks run only in the production campaign."""
from fractions import Fraction as F
import sympy as sp
from common import coeffs, need
from radial import point

def derive():
    g, p, k, t, r, u, v = sp.symbols('g p k t r u v')
    a, b, d = (1 - g, 1 + g, 2 * g)
    checks = {}

    def eq(name, lhs, rhs):
        need(sp.cancel(lhs - rhs) == 0, name)
        checks[name] = [str(lhs), str(rhs)]
    rr = 1 / b + (1 / a - 1 / b) * t
    eq('inner_pole', a * rr - 1, -d * (1 - t) / b)
    eq('outer_pole', b * rr - 1, d * t / a)
    xr = r * u / (a * r - 1)
    yr = r * v / (b * r - 1)
    eq('first_image_component', (a - 1 / r) * xr, u)
    eq('second_image_component', (b - 1 / r) * yr, v)
    radial = u ** 2 / (a * r - 1) ** 2 + v ** 2 / (b * r - 1) ** 2
    eq('norm_condition', (xr * xr + yr * yr) / r ** 2, radial)
    eq('end_derivative', sp.diff(radial, r), -2 * a * u * u / (a * r - 1) ** 3 - 2 * b * v * v / (b * r - 1) ** 3)
    eq('zero_radius', radial.subs(r, 0), u * u + v * v)
    f = k * k * ((1 - p) ** 3 / (1 - t) ** 2 + p ** 3 / t ** 2)
    chart_radial = k ** 2 * d ** 2 * ((1 - p) ** 3 / (b * (a * rr - 1)) ** 2 + p ** 3 / (a * (b * rr - 1)) ** 2)
    eq('middle_chart', chart_radial, f)
    U = (1 - p) * t
    V = p * (1 - t)
    eq('middle_derivative', sp.diff(f, t) * t ** 3 * (1 - t) ** 3, 2 * k * k * (t - p) * (U * U + U * V + V * V))
    eq('minimum', f.subs(t, p), k * k)
    W = (1 - p) ** 3 + p ** 3
    D = d * d * ((1 - p) ** 3 / b ** 2 + p ** 3 / a ** 2)
    eq('weight', W, sp.Rational(1, 4) + 3 * (p - sp.Rational(1, 2)) ** 2)
    eq('upper_radial_bound', d * d / a ** 2 - D, 3 * (d / a) ** 2 * p * (1 - p) + d * d * (1 / a ** 2 - 1 / b ** 2) * (1 - p) ** 3)
    eq('order_of_cusps', 1 / a ** 2 - 1 / b ** 2, d * (a + b) / (a * b) ** 2)
    eq('horizontal_cusp', 1 - d / b, a / b)
    eq('transition', d / a - 1, (3 * g - 1) / a)
    eq('horizontal_axis_pair', (a - b) * (-u / d), u)
    eq('vertical_axis_pair', (b - a) * (v / d), v)
    eq('horizontal_positive', a * (u + 1) / a - 1, u)
    eq('vertical_positive', b * (v + 1) / b - 1, v)
    eq('horizontal_negative', 1 - a * (1 - u) / a, u)
    eq('vertical_negative', 1 - b * (1 - v) / b, v)
    x, y = sp.symbols('x y')
    eq('cube_sign', 1 - x ** 3 - y ** 3 - 3 * x * y, (1 - x - y) * (1 + x + y + x * x - x * y + y * y))
    cut = sp.cancel((k * k * D - 1) * (a * b) ** 2)
    masks = {'star': coeffs(k - 1, (g, p, k)), 'circle': coeffs(cut, (g, p, k))}
    return {'identities': checks, 'masks': masks}

def bound(l, r):
    half = F(1, 2)
    near = 0 if l <= half <= r else min(abs(l - half), abs(r - half))
    far = max(abs(l - half), abs(r - half))
    return (F(1, 4) + 3 * near ** 2, F(1, 4) + 3 * far ** 2)

def label(stratum, masks):
    l, r = map(F, stratum[:2])
    L, R = (3 * l - 1, 3 * r - 1)
    if l == r:
        need(L == 0, 'threshold point')
        phase = 'contact'
    elif R <= 0:
        phase = 'contained'
    elif L >= 0:
        phase = 'exposed'
    else:
        raise ValueError('stratum crosses transition')
    counts = {}
    for star in ('in', 'out'):
        for circle in ('in', 'out'):
            branches = [int(circle == 'in'), 2 * int(star == 'in'), 1]
            counts[star + '/' + circle] = sum(branches)
    return {'counts': counts, 'boundaries': masks, 'threshold': phase, 'three_image_open': phase == 'exposed', 'axes': 'included', 'origin': 4, 'boundary_rule': 'exclude union'}
