"""Independent angular proof of the leaf proposition and its boundary semantics."""
from fractions import Fraction as F
import sympy as sp
from common import need, coeffs
from angles import point

def derive():
    s, c, A, B, k, g, p, u, v, r = sp.symbols('s c A B k g p u v r')
    a = 1 - g
    b = 1 + g
    d = b - a
    checks = {}

    def same(label, expr, target):
        need(sp.together(expr - target).as_numer_denom()[0].expand() == 0, label)
        checks[label] = [str(expr), str(target)]

    def turn(f):
        return c * sp.diff(f, s) - s * sp.diff(f, c)
    for i in (-1, 1):
        for j in (-1, 1):
            gap = (1 + i * u / c) / a - (1 + j * v / s) / b
            same(f'common_radius_{i}_{j}', a * b * gap, d + i * b * u / c - j * a * v / s)
    same('same_sign_decreasing', turn(B / s - A / c), -B * c / s ** 2 - A * s / c ** 2)
    same('same_sign_increasing', turn(A / c - B / s), A * s / c ** 2 + B * c / s ** 2)
    H = A / c + B / s
    same('minimum_condition', turn(H) * c * c * s * s, A * s ** 3 - B * c ** 3)
    same('strict_convexity', turn(turn(H)), A * (c * c + 2 * s * s) / c ** 3 + B * (s * s + 2 * c * c) / s ** 3)
    same('minimum_value', H.subs({A: k * c ** 3, B: k * s ** 3}), k * (c * c + s * s))
    # With --, a common radius gives 1-|y|² = r times a positive
    # factor throughout r<1/b (including negative r); c²+s²=1.
    yy = (1 - a * r) ** 2 * c ** 2 + (1 - b * r) ** 2 * s ** 2
    same('positive_radius_cut', c * c + s * s - yy, r * (a * (2 - a * r) * c * c + b * (2 - b * r) * s * s))
    Y1sq = k * k * (d / b) ** 2 * (1 - p) ** 3
    Y2sq = k * k * (d / a) ** 2 * p ** 3
    cut = (Y1sq + Y2sq - 1) * (1 - g * g) ** 2
    same('convex_weights', 1 - (1 - p) ** 3 - p ** 3, 3 * p * (1 - p))
    same('long_axis_bound', (d / a) ** 2 - (Y1sq + Y2sq).subs(k, 1), (d / a) ** 2 * (3 * p * (1 - p) + (1 - a * a / b ** 2) * (1 - p) ** 3))
    same('axis_order', b * b - a * a, 2 * d)
    same('below_horizontal_cusp', b - d, 1 - g)
    same('at_vertical_cusp', d - a, 3 * g - 1)
    witness = (1 + d / a) / 2
    same('open_witness_above_circle', witness - 1, (3 * g - 1) / (2 * a))
    same('open_witness_below_cusp', d / a - witness, (3 * g - 1) / (2 * a))
    # Axial direction and the reflected pair when one source component is zero.
    same('axial_horizontal', b * u / d, u / (d / b))
    same('axial_vertical', a * v / d, v / (d / a))
    z = sp.symbols('z')
    co = (1 - z * z) / (1 + z * z)
    si = 2 * z / (1 + z * z)
    same('projective_polynomial', (d * si * co + b * u * si - a * v * co) * (1 + z * z) ** 2, 2 * d * z * (1 - z * z) + 2 * b * u * z * (1 + z * z) - a * v * (1 - z ** 4))
    same('positive_radius_filter', (1 + u * co + v * si) * (1 + z * z), 1 + u + 2 * v * z + (1 - u) * z * z)
    return {'identities': checks, 'masks': {'circle': coeffs(sp.cancel(cut), (g, p, k)), 'star': coeffs(k * (c * c + s * s).subs(c * c, 1 - s * s) - 1, (g, p, k))}}

def bound(l, r):
    # Natural interval of two nonnegative terms, without using the radial square completion.
    return ((1 - r) ** 3 + l ** 3, (1 - l) ** 3 + r ** 3)

def label(stratum, masks):
    l, r = map(F, stratum[:2])
    if l == r:
        need(2 * l == 1 - l, 'expected axial contact')
        phase = 'contact'
    elif 2 * r <= 1 - r:
        phase = 'contained'
    elif 2 * l >= 1 - l:
        phase = 'exposed'
    else:
        raise ValueError('axial cusp changes order inside slab')
    counts = {}
    for inner_star in (True, False):
        for inner_disk in (True, False):
            quadrants = {'++': 1, '--': int(inner_disk), '+-': 0, '-+': 2 if inner_star else 0}
            key = ('in' if inner_star else 'out') + '/' + ('in' if inner_disk else 'out')
            counts[key] = sum(quadrants.values())
    return dict(counts=counts, boundaries=masks, threshold=phase, three_image_open=phase == 'exposed', axes='included', origin=2 + 2, boundary_rule='exclude union')
