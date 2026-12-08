"""Fixed Lagrange definitions and sign rules for the independent-check bundle.

There are no numerical model evaluations at import time.  The runner calls
common geometry, then root-tube containment, then the selected measurement.
"""

from fractions import Fraction as F

from .intervals import I, IntervalError, UndefinedInterval, as_fraction

MU_MIN, MU_MAX = F(1, 10000), F(1, 2)
DELTA = F(1, 256)
FAR_SQUARED = F(4)
NEAR_WITNESS = F(2221, 625)
ROLE = "INDEPENDENT_CHECK"
GRADE = "DIAGNOSTIC_ONLY"


def parse_box(raw):
    if len(raw) != 3 or any(len(pair) != 2 for pair in raw):
        raise ValueError("a physical box has three pairs: x,y,mu")
    box = tuple(tuple(as_fraction(value) for value in pair) for pair in raw)
    if any(lo > hi for lo, hi in box):
        raise IntervalError("reversed physical box")
    if not MU_MIN <= box[2][0] <= box[2][1] <= MU_MAX:
        raise ValueError("mu is outside the preregistered closed interval")
    return box


def box_json(box):
    return [[str(lo), str(hi)] for lo, hi in box]


def variables(box):
    x, y, mu = (I(lo, hi) for lo, hi in box)
    u = x + mu
    return x, y, mu, u, u - 1


def radial_squares(box):
    x, y, mu, u, v = variables(box)
    yy = y.square()
    return x.square() + yy, u.square() + yy, v.square() + yy


def axis_value(x, mu):
    """f on a primary-free collinear interval; no absolute-value differentiation."""
    x, mu = I.coerce(x), I.coerce(mu)
    u, v = x + mu, x + mu - 1
    su, sv = u.strict_sign(), v.strict_sign()
    if not su or not sv:
        raise UndefinedInterval("axis expression crosses a primary")
    return x - (1 - mu) * su / u.square() - mu * sv / v.square()


def axis_derivative(x, mu):
    x, mu = I.coerce(x), I.coerce(mu)
    u, v = x + mu, x + mu - 1
    if u.contains_zero() or v.contains_zero():
        raise UndefinedInterval("axis derivative crosses a primary")
    return 1 + 2 * (1 - mu) / (u.abs() ** 3) + 2 * mu / (v.abs() ** 3)


def natural_gradient(box):
    x, y, mu, u, v = variables(box)
    r1_squared, r2_squared = u.square() + y.square(), v.square() + y.square()
    if r1_squared.lo <= 0 or r2_squared.lo <= 0:
        raise UndefinedInterval("natural gradient box contains a primary")
    r1_cubed, r2_cubed = r1_squared.sqrt() ** 3, r2_squared.sqrt() ** 3
    fx = x - (1 - mu) * u / r1_cubed - mu * v / r2_cubed
    fy = y - (1 - mu) * y / r1_cubed - mu * y / r2_cubed
    return (fx, fy), {"r1_squared": r1_squared.to_json(), "r2_squared": r2_squared.to_json()}


def _signed(interval, method, component, reflected, guards):
    sign = interval.strict_sign()
    if not sign:
        return None
    positive = interval if sign > 0 else -interval
    return {
        "kind": "SIGN",
        "evidence": {
            "method": method, "component": component, "orientation": sign,
            "interval": interval.to_json(), "positive_lower": str(positive.lo),
            "reflected_y": reflected, "guard_intervals": guards,
        },
    }


def classify_box(box, variant):
    """Classify common geometry or one variant's sign measurement.

    Call with 'common' before root containment. Call with 'naive' or 'geo'
    afterwards; those calls do not repeat the common computations. None means
    unresolved. Undefined enclosures raise UndefinedInterval and must be logged.
    """
    box = parse_box(box)
    if variant == "common":
        origin, r1, r2 = radial_squares(box)
        if origin.lo >= FAR_SQUARED:
            return {"kind": "FAR", "evidence": {
                "method": "far_norm", "radius_squared": origin.to_json(),
                "threshold_squared": "4", "positive_lower": "2",
            }}
        for primary, radius in enumerate((r1, r2), 1):
            if radius.hi <= DELTA * DELTA:
                return {"kind": f"NEAR_{primary}", "evidence": {
                    "method": "near_primary", "primary": primary,
                    "radius_squared": radius.to_json(), "delta": str(DELTA),
                    "positive_lower": str(NEAR_WITNESS), "domain_puncture_removed": True,
                }}
        return None
    if variant not in ("naive", "geo"):
        raise ValueError("unknown fixed measurement variant")

    reflected = variant == "geo" and box[1][1] < 0
    work = (box[0], (-box[1][1], -box[1][0]), box[2]) if reflected else box
    x, y, mu, u, v = variables(work)
    if variant == "geo":
        if not y.contains_zero():
            a = 2 * u - 1
            result = _signed(a, "geo_offaxis_A", "A", reflected,
                             {"y": y.to_json(), "u": u.to_json(), "A": a.to_json()})
            if result is not None:
                return result
            b = u.square() + y.square() - 1
            result = _signed(b, "geo_offaxis_B", "B", reflected,
                             {"y": y.to_json(), "u": u.to_json(), "B": b.to_json()})
            if result is not None:
                return result
        elif y.square().hi < F(3, 4) and u.strict_sign() and v.strict_sign():
            axis = axis_value(x, mu)
            result = _signed(axis, "geo_axis_strip", "f", reflected,
                             {"y_squared": y.square().to_json(), "u": u.to_json(), "v": v.to_json()})
            if result is not None:
                return result

    (fx, fy), guards = natural_gradient(work)
    if reflected:
        fy = -fy
    for component, interval in (("Fx", fx), ("Fy", fy)):
        result = _signed(interval, "direct_gradient", component, reflected, guards)
        if result is not None:
            return result
    return None
