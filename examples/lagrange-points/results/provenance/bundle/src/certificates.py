"""Common parametric root certificates for the INDEPENDENT_CHECK bundle.

The certified maps are G=(f,y) on the collinear guides and
H=(2(x+mu)-1,(x+mu)^2+y^2-1) on the off-axis guides. Their restricted
equivalence to the original stationary equations is proved in DERIVATION.md.
No actual model function is called while importing this module.
"""

from fractions import Fraction as F

from .intervals import I, IntervalError, UndefinedInterval, as_fraction, round_binary
from .problem import (GRADE, ROLE, MU_MIN, MU_MAX, axis_derivative, axis_value,
                      box_json, parse_box)

ROOT_ORDER = ("L1", "L2", "L3", "L4", "L5")
NEWTON_ROUNDS = 24
EPSILON, HALF_HEIGHT = F(1, 128), F(1, 256)
MINIMUM_INFLATION = F(1, 2**32)


def _pair_json(pair):
    return [str(pair[0]), str(pair[1])]


def guides(parameter):
    a, b = map(as_fraction, parameter)
    if not MU_MIN <= a < b <= MU_MAX or b - a > F(1, 128):
        raise ValueError("root preparation requires a fixed admissible parameter slab")
    strip = (-HALF_HEIGHT, HALF_HEIGHT)
    triangular_x = (F(1, 2) - b - EPSILON, F(1, 2) - a + EPSILON)
    return {
        "L1": ((F(1, 2) - b - EPSILON, F(31, 32) - a + EPSILON), strip),
        "L2": ((1 + F(1, 256), F(3, 2)), strip),
        "L3": ((F(-3, 2), F(-1)), strip),
        "L4": (triangular_x, (F(27, 32), F(29, 32))),
        "L5": (triangular_x, (F(-29, 32), F(-27, 32))),
    }


def _matrix_json(matrix):
    return [[value.to_json() for value in row] for row in matrix]


def _rational_matrix_json(matrix):
    return [[str(value) for value in row] for row in matrix]


def invert_matrix_2(matrix):
    a, b = (as_fraction(x) for x in matrix[0])
    c, d = (as_fraction(x) for x in matrix[1])
    determinant = a * d - b * c
    if not determinant:
        raise UndefinedInterval("singular rational preconditioner source")
    return ((d / determinant, -b / determinant), (-c / determinant, a / determinant))


def krawczyk_record(xy, center, preconditioner, value_at_center, jacobian):
    """Pure interval algebra; also usable with artificial polynomial inputs.

    For every fixed parameter, K strict inclusion proves existence by Brouwer,
    and q<1 proves uniqueness by the contraction estimate. The parameter has
    already been included in the supplied value and Jacobian enclosures.
    """
    xy = tuple(tuple(map(as_fraction, pair)) for pair in xy)
    center = tuple(map(as_fraction, center))
    preconditioner = tuple(tuple(map(as_fraction, row)) for row in preconditioner)
    if len(xy) != 2 or len(center) != 2 or any(not lo <= c <= hi for (lo, hi), c in zip(xy, center)):
        raise ValueError("Krawczyk center must be in its two-dimensional box")
    if len(value_at_center) != 2 or len(jacobian) != 2 or any(len(row) != 2 for row in jacobian):
        raise ValueError("Krawczyk requires a two-component map and 2x2 Jacobian")
    if len(preconditioner) != 2 or any(len(row) != 2 for row in preconditioner):
        raise ValueError("Krawczyk requires a 2x2 rational preconditioner")
    values = tuple(I.coerce(value) for value in value_at_center)
    jacobian = tuple(tuple(I.coerce(value) for value in row) for row in jacobian)
    residual = []
    for i in range(2):
        row = []
        for j in range(2):
            total = I(0)
            for k in range(2):
                total = total + preconditioner[i][k] * jacobian[k][j]
            row.append(I(int(i == j)) - total)
        residual.append(tuple(row))
    displacement = tuple(I(lo, hi) - c for (lo, hi), c in zip(xy, center))
    image = []
    for i in range(2):
        current = I(center[i])
        for j in range(2):
            current = current - preconditioner[i][j] * values[j]
        for j in range(2):
            current = current + residual[i][j] * displacement[j]
        image.append(current)
    row_norms = [round_binary(sum((entry.magnitude() for entry in row), F(0)), True)
                 for row in residual]
    q = max(row_norms)
    det_c = preconditioner[0][0] * preconditioner[1][1] - preconditioner[0][1] * preconditioner[1][0]
    checks = {
        "strict_interior": all(lo < interval.lo <= interval.hi < hi
                               for (lo, hi), interval in zip(xy, image)),
        "contraction": q < 1,
        "invertible": det_c != 0,
    }
    return {
        "center": list(map(str, center)), "C": _rational_matrix_json(preconditioner),
        "value_at_center": [entry.to_json() for entry in values],
        "jacobian": _matrix_json(jacobian), "residual_matrix": _matrix_json(residual),
        "K": [entry.to_json() for entry in image], "q": str(q), "det_C": str(det_c),
        "checks": checks,
    }


def contract_scalar(initial, parameter, value, derivative, poll=lambda: None, history=None):
    """Exactly 24 fixed interval-Newton contractions; no numerical model on import.

    Artificial functions may be supplied by the synthetic tests. Physical root
    preparation supplies axis_value/axis_derivative only after execution approval.
    """
    current = tuple(map(as_fraction, initial))
    mu = I(*parameter)
    records = [] if history is None else history
    for step in range(1, NEWTON_ROUNDS + 1):
        poll()
        midpoint = sum(current) / 2
        row = {"step": step, "x_before": _pair_json(current), "center": str(midpoint)}
        try:
            fv = I.coerce(value(I(midpoint), mu))
            row["value"] = fv.to_json()
            df = I.coerce(derivative(I(*current), mu))
            row["derivative"] = df.to_json()
            newton = I(midpoint) - fv / df
            row["newton"] = newton.to_json()
            updated = (max(current[0], newton.lo), min(current[1], newton.hi))
            if updated[0] > updated[1]:
                raise IntervalError("empty scalar interval-Newton intersection")
            row["x_after"] = _pair_json(updated)
            row["status"] = "ENCLOSED"
            records.append(row)
            current = updated
        except (IntervalError, UndefinedInterval) as exc:
            row.update(status="FAILED", reason=str(exc))
            records.append(row)
            raise
    return current


def _g_data(xy, parameter, center):
    x, y, mu = I(*xy[0]), I(*xy[1]), I(*parameter)
    derivative = axis_derivative(x, mu)
    if derivative.lo <= 0:
        raise IntervalError("axis derivative positivity was lost")
    u, v = x + mu, x + mu - 1
    if not u.strict_sign() or not v.strict_sign() or y.square().hi >= F(3, 4):
        raise UndefinedInterval("G-to-gradient equivalence guard failed")
    c = ((1 / derivative.midpoint(), F(0)), (F(0), F(1)))
    fc = (axis_value(I(center[0]), mu), I(center[1]))
    jac = ((derivative, I(0)), (I(0), I(1)))
    source = {"rule": "reciprocal_midpoint_axis_derivative", "derivative": derivative.to_json()}
    guards = {"u": u.to_json(), "v": v.to_json(), "y_squared": y.square().to_json()}
    return c, fc, jac, source, guards


def _h_data(xy, parameter, center):
    x, y, mu = I(*xy[0]), I(*xy[1]), I(*parameter)
    if y.contains_zero():
        raise UndefinedInterval("H-to-gradient equivalence requires y!=0")
    u = x + mu
    cu = I(center[0]) + mu
    cy = I(center[1])
    fc = (2 * cu - 1, cu.square() + cy.square() - 1)
    jac = ((I(2), I(0)), (2 * u, 2 * y))
    midpoint_mu = sum(parameter) / 2
    point_jacobian = ((F(2), F(0)), (2 * (center[0] + midpoint_mu), 2 * center[1]))
    c = invert_matrix_2(point_jacobian)
    source = {"rule": "inverse_point_jacobian_at_midpoints", "mu": str(midpoint_mu),
              "matrix": _rational_matrix_json(point_jacobian)}
    return c, fc, jac, source, {"y": y.to_json(), "u": u.to_json()}


def prepare_roots(slab_index, parameter, deadline_callback=lambda: None, emit=None):
    """Attempt the five frozen certificates without tuning or retrying.

    Budget/interrupt exceptions propagate. Every completed root record is
    emitted immediately, and an interrupted current root retains its partial
    Newton history before the exception is re-raised.
    """
    if type(slab_index) is not int or slab_index < 0:
        raise ValueError("nonnegative integer slab index required")
    parameter = tuple(map(as_fraction, parameter))
    initial_guides = guides(parameter)
    records = []
    for root in ROOT_ORDER:
        deadline_callback()
        guide = initial_guides[root]
        system = "G" if root in ROOT_ORDER[:3] else "H"
        record = {
            "id": f"slab{slab_index:04d}/{root}", "slab": slab_index, "root": root,
            "system": system, "status": "UNRESOLVED", "bundle_role": ROLE,
            "evidence_grade": GRADE, "guide": [_pair_json(pair) for pair in guide],
            "box": box_json((*guide, parameter)), "newton": [],
        }
        try:
            xy = guide
            if system == "G":
                contracted = contract_scalar(guide[0], parameter, axis_value, axis_derivative,
                                             deadline_callback, record["newton"])
                amount = max((contracted[1] - contracted[0]) / 8, MINIMUM_INFLATION)
                expanded = (max(guide[0][0], contracted[0] - amount),
                            min(guide[0][1], contracted[1] + amount))
                xy = (expanded, guide[1])
                record["inflation"] = {"amount": str(amount), "contracted_x": _pair_json(contracted),
                                       "expanded_x": _pair_json(expanded)}
            deadline_callback()
            center = tuple(sum(pair) / 2 for pair in xy)
            data = _g_data(xy, parameter, center) if system == "G" else _h_data(xy, parameter, center)
            preconditioner, values, jacobian, source, guards = data
            deadline_callback()
            record.update(krawczyk_record(xy, center, preconditioner, values, jacobian))
            record.update(box=box_json((*xy, parameter)), preconditioner_source=source,
                          equivalence_guards=guards)
            deadline_callback()
            if all(record["checks"].values()):
                record["status"] = "CERTIFIED"
            else:
                record["reason"] = "fixed Krawczyk inclusion/contraction conditions did not all hold"
        except UndefinedInterval as exc:
            record.update(reason=str(exc), undefined=True)
        except BaseException as exc:
            record.update(reason=str(exc), interrupted=True, exception_type=type(exc).__name__)
            if emit is not None:
                emit(record)
            raise
        records.append(record)
        if emit is not None:
            emit(record)
    return records


def root_tube_match(box, certificates):
    """Return a certified carrier id only on full physical-box containment."""
    box = parse_box(box)
    matches = []
    for record in certificates:
        if record.get("status") != "CERTIFIED":
            continue
        carrier = parse_box(record["box"])
        if all(a <= c <= d <= b for (a, b), (c, d) in zip(carrier, box)):
            matches.append(record["id"])
    if len(matches) > 1:
        raise IntervalError("physical box lies in two purportedly disjoint root tubes")
    return matches[0] if matches else None
