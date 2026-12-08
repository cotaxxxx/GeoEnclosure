#!/usr/bin/env python3
"""Independent exact-rational reader. No producer modules or executable imports.

The only non-rational primitive uses a fixed 192-bit absolute dyadic grid
and integer square roots. This file intentionally repeats the mathematics,
not the producer implementation. Running this on production data is a
separate, later, approved research-PC operation.
"""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import re
import signal
import sys
import time


class InvalidCertificate(Exception):
    pass


class IncompleteCertificate(Exception):
    pass


class VerificationBudget(Exception):
    pass


def require(condition, message):
    if not condition:
        raise InvalidCertificate(message)


def rational(value):
    require(isinstance(value, str), "proof number must be a rational string")
    try:
        q = F(value)
    except (ValueError, ZeroDivisionError) as exc:
        raise InvalidCertificate("invalid rational") from exc
    require(str(q) == value, "noncanonical rational: " + value)
    return q


class R:
    """Exact rational interval; only sqrt() introduces an enclosure."""
    __slots__ = ("a", "b")

    def __init__(self, a, b=None):
        if isinstance(a, R) and b is None:
            self.a, self.b = a.a, a.b
            return
        require(not isinstance(a, float) and not isinstance(b, float), "float in proof arithmetic")
        self.a, self.b = F(a), F(a if b is None else b)
        require(self.a <= self.b, "reversed interval")

    @classmethod
    def read(cls, pair):
        require(isinstance(pair, list) and len(pair) == 2, "bad interval encoding")
        return cls(rational(pair[0]), rational(pair[1]))

    def json(self):
        return [str(self.a), str(self.b)]

    def __add__(self, other):
        z = R(other)
        return R(self.a + z.a, self.b + z.b)

    __radd__ = __add__

    def __neg__(self):
        return R(-self.b, -self.a)

    def __sub__(self, other):
        return self + (-R(other))

    def __rsub__(self, other):
        return R(other) + (-self)

    def __mul__(self, other):
        z = R(other)
        p = (self.a*z.a, self.a*z.b, self.b*z.a, self.b*z.b)
        return R(min(p), max(p))

    __rmul__ = __mul__

    def __truediv__(self, other):
        z = R(other)
        require(not z.zero(), "division across zero")
        return self * R(1/z.b, 1/z.a)

    def __rtruediv__(self, other):
        return R(other) / self

    def zero(self):
        return self.a <= 0 <= self.b

    def squared(self):
        if self.zero():
            return R(0, max(self.a*self.a, self.b*self.b))
        p, q = self.a*self.a, self.b*self.b
        return R(min(p, q), max(p, q))

    def sqrt(self):
        require(self.a >= 0, "negative square root")
        scale = 1 << 192
        lower = math.isqrt((self.a.numerator << 384) // self.a.denominator)
        upper = math.isqrt((self.b.numerator << 384) // self.b.denominator)
        if F(upper, scale)**2 < self.b:
            upper += 1
        result = R(F(lower, scale), F(upper, scale))
        require(result.a*result.a <= self.a and result.b*result.b >= self.b,
                "integer sqrt enclosure failure")
        return result

    def abs_upper(self):
        return max(abs(self.a), abs(self.b))

    def inside(self, other):
        return other.a <= self.a and self.b <= other.b

    def overlaps(self, other):
        return max(self.a, other.a) <= min(self.b, other.b)


def directed128(number, up):
    """Independent protocol replay; integer quotient with a binary quantum.

    The proof reader R remains exact (sqrt on its separate 192-bit grid).
    This supplemental arithmetic checks the producer's frozen Newton trace.
    """
    q = F(number)
    if q == 0:
        return q
    n, d = abs(q.numerator), q.denominator
    e = n.bit_length()-d.bit_length()
    if (n < (d << e)) if e >= 0 else ((n << -e) < d):
        e -= 1
    grid = 127-e
    numerator = q.numerator << grid if grid >= 0 else q.numerator
    denominator = d if grid >= 0 else d << -grid
    integer = -((-numerator)//denominator) if up else numerator//denominator
    return F(integer, 1 << grid) if grid >= 0 else F(integer*(1 << -grid))


class D:
    """Binary-128 replay endpoints, independently coded without producer imports."""
    def __init__(self, lo, hi=None):
        if isinstance(lo, D) and hi is None:
            self.lo, self.hi = lo.lo, lo.hi
        else:
            require(not isinstance(lo, float) and not isinstance(hi, float), "float in protocol replay")
            a, b = F(lo), F(lo if hi is None else hi)
            require(a <= b, "replay interval reversed")
            self.lo, self.hi = directed128(a, False), directed128(b, True)

    def __add__(self, other):
        z = D(other)
        return D(self.lo+z.lo, self.hi+z.hi)

    __radd__ = __add__

    def __neg__(self):
        return D(-self.hi, -self.lo)

    def __sub__(self, other):
        return self + (-D(other))

    def __rsub__(self, other):
        return D(other) + (-self)

    def __mul__(self, other):
        z = D(other)
        values = (self.lo*z.lo, self.lo*z.hi, self.hi*z.lo, self.hi*z.hi)
        return D(min(values), max(values))

    __rmul__ = __mul__

    def __truediv__(self, other):
        z = D(other)
        require(z.lo > 0 or z.hi < 0, "replay division crosses zero")
        return self*D(1/z.hi, 1/z.lo)

    def __rtruediv__(self, other):
        return D(other)/self

    def square(self):
        a, b = self.lo*self.lo, self.hi*self.hi
        return D(0 if self.lo <= 0 <= self.hi else min(a, b), max(a, b))

    def abs_cube(self):
        require(self.lo > 0 or self.hi < 0, "replay primary guard")
        positive = self if self.lo > 0 else -self
        return positive*positive.square()

    def json(self):
        return [str(self.lo), str(self.hi)]


def replay_axis(x, m):
    u, v = x+m, x+m-1
    require((u.lo > 0 or u.hi < 0) and (v.lo > 0 or v.hi < 0), "replay axis crosses primary")
    su, sv = (1 if u.lo > 0 else -1), (1 if v.lo > 0 else -1)
    value = x-(1-m)*su/u.square()-m*sv/v.square()
    slope = 1+2*(1-m)/u.abs_cube()+2*m/v.abs_cube()
    return value, slope


def verify_newton_protocol(rec, guide, m, evaluator=replay_axis):
    current = (guide[0].a, guide[0].b)
    parameter = D(m.a, m.b)
    require(isinstance(rec["newton"], list) and len(rec["newton"]) == 24, "changed Newton schedule")
    for index, row in enumerate(rec["newton"], 1):
        midpoint = (current[0]+current[1])/2
        require(row["step"] == index and row["status"] == "ENCLOSED", "Newton step/order mismatch")
        require(row["x_before"] == list(map(str, current)), "broken Newton trace chain")
        require(row["center"] == str(midpoint), "Newton point is not midpoint")
        value, _ = evaluator(D(midpoint), parameter)
        _, slope = evaluator(D(*current), parameter)
        image = D(midpoint)-value/slope
        require(row["value"] == value.json() and row["derivative"] == slope.json()
                and row["newton"] == image.json(), "frozen Newton enclosure replay mismatch")
        current = max(current[0], image.lo), min(current[1], image.hi)
        require(current[0] <= current[1], "empty replay Newton intersection")
        require(row["x_after"] == list(map(str, current)), "Newton intersection changed")
    amount = max((current[1]-current[0])/8, F(1, 1 << 32))
    expanded = max(guide[0].a, current[0]-amount), min(guide[0].b, current[1]+amount)
    require(rec["inflation"] == {"amount": str(amount), "contracted_x": list(map(str, current)),
                                  "expanded_x": list(map(str, expanded))}, "fixed inflation changed")
    require(rec["box"][0] == list(map(str, expanded)), "final root box is not the frozen construction")


def parse_box(raw):
    require(isinstance(raw, list) and len(raw) == 3, "box must have x,y,mu directions")
    box = tuple(R.read(pair) for pair in raw)
    require(all(t.a < t.b for t in box), "zero or negative box volume")
    return box


def box_json(box):
    return [x.json() for x in box]


def volume(box):
    return math.prod(x.b - x.a for x in box)


def initial_slabs(inputs):
    p = inputs["initial_partition"]
    breaks = list(map(rational, p["mu_band_breaks"]))
    require(breaks[0] == F(1, 10000) and breaks[-1] == F(1, 2), "wrong parameter range")
    require(len(breaks) == 14 and p["equal_slabs_per_band"] == 64, "changed initial partition")
    for a, b in zip(breaks, breaks[1:]):
        require(b == min(2*a, F(1, 2)), "changed geometric bands")
    result = []
    for a, b in zip(breaks, breaks[1:]):
        for k in range(64):
            result.append(R(a + (b-a)*F(k, 64), a + (b-a)*F(k+1, 64)))
    require(len(result) == 832, "wrong slab count")
    return result


def validate_inputs(inputs):
    require(inputs["role"] == "INDEPENDENT_CHECK", "wrong bundle role")
    require(inputs["evidence_grade"] == "DIAGNOSTIC_ONLY", "wrong evidence grade")
    require(inputs["compact"] == [["-2", "2"], ["-2", "2"], ["1/10000", "1/2"]], "changed compact domain")
    require(inputs["far_radius"] == "2" and inputs["near_radius"] == "1/256", "changed endpoint boundaries")
    require(inputs["arithmetic"]["significand_bits"] == 128, "changed producer precision")
    require(inputs["verification"]["sqrt_grid_bits"] == 192, "changed checker precision")
    require(inputs["budget"] == {"cpu_seconds": 7200, "wall_seconds": 7200,
            "max_evaluated_boxes": 2000000, "max_depth": 72, "drain_seconds": 60}, "changed shared budget")
    require(inputs["split"]["axis_cycle"] == [0, 1, 2], "changed split axes")
    require(inputs["root_certificates"]["newton_rounds"] == 24, "changed root refinement schedule")
    roots = inputs["root_certificates"]
    require(roots["epsilon"] == "1/128" and roots["collinear_y_half_width"] == "1/256"
            and roots["triangular_y_positive"] == ["27/32", "29/32"]
            and roots["inflate_width_fraction"] == "1/8"
            and roots["inflate_absolute_floor"] == "1/4294967296", "changed root constants")
    require(inputs["variants"] == ["naive", "geo"] and inputs["variant_order"] == "serial_naive_then_geo",
            "changed comparison order")
    return initial_slabs(inputs)


def direct_gradient(box):
    x, y, m = box
    u, v = x+m, x+m-1
    d1, d2 = u.squared()+y.squared(), v.squared()+y.squared()
    require(d1.a > 0 and d2.a > 0, "direct-gradient singular box")
    r13, r23 = d1*d1.sqrt(), d2*d2.sqrt()
    return [x - (1-m)*u/r13 - m*v/r23,
            y - (1-m)*y/r13 - m*y/r23]


def axis_data(x, m):
    u, v = x+m, x+m-1
    require(not u.zero() and not v.zero(), "axis system crosses primary")
    su, sv = (1 if u.a > 0 else -1), (1 if v.a > 0 else -1)
    au, av = su*u, sv*v
    f = x - (1-m)*su/u.squared() - m*sv/v.squared()
    derivative = 1 + 2*(1-m)/(au.squared()*au) + 2*m/(av.squared()*av)
    return f, derivative


def expected_guide(label, m):
    h, eps = F(1, 256), F(1, 128)
    if label == "L1":
        return [R(F(1, 2)-m.b-eps, F(31, 32)-m.a+eps), R(-h, h)]
    if label == "L2":
        return [R(1+h, F(3, 2)), R(-h, h)]
    if label == "L3":
        return [R(F(-3, 2), -1), R(-h, h)]
    if label in ("L4", "L5"):
        y = R(F(27, 32), F(29, 32))
        if label == "L5":
            y = -y
        return [R(F(1, 2)-m.b-eps, F(1, 2)-m.a+eps), y]
    raise InvalidCertificate("unknown root label")


def krawczyk(box, system, center, matrix):
    x, y, m = box
    cx, cy = center
    if system == "G":
        val, _ = axis_data(R(cx), m)
        _, slope = axis_data(x, m)
        values = [val, R(cy)]
        jacobian = [[slope, R(0)], [R(0), R(1)]]
    elif system == "H":
        uc = R(cx)+m
        values = [2*uc-1, uc.squared()+cy*cy-1]
        jacobian = [[R(2), R(0)], [2*(x+m), 2*y]]
    else:
        raise InvalidCertificate("unknown root system")
    images, q = assemble_krawczyk(box[:2], center, matrix, values, jacobian)
    return values, jacobian, images, q


def assemble_krawczyk(xy, center, matrix, values, jacobian):
    """Algebraic operation also exercised with artificial polynomial data."""
    residual = [[R(int(i == j)) - sum((matrix[i][k]*jacobian[k][j] for k in range(2)), R(0))
                 for j in range(2)] for i in range(2)]
    delta = [xy[i]-center[i] for i in range(2)]
    images = [R(center[i]) - sum((matrix[i][j]*values[j] for j in range(2)), R(0))
              + sum((residual[i][j]*delta[j] for j in range(2)), R(0)) for i in range(2)]
    q = max(sum(v.abs_upper() for v in row) for row in residual)
    return images, q


def compare_stored_interval(actual, raw, context):
    stored = R.read(raw)
    require(actual.inside(stored), context + ": stored enclosure does not contain independent bounds")
    return stored


def verify_root_record(rec, slabs):
    require(rec["bundle_role"] == "INDEPENDENT_CHECK" and rec["evidence_grade"] == "DIAGNOSTIC_ONLY",
            "root record role/grade changed")
    slab, label = rec["slab"], rec["root"]
    require(type(slab) is int and 0 <= slab < len(slabs), "invalid root slab")
    require(rec["id"] == "slab%04d/%s" % (slab, label), "wrong root id")
    require(label in ("L1", "L2", "L3", "L4", "L5"), "invalid root label")
    require(rec["status"] in ("CERTIFIED", "UNRESOLVED"), "invalid root status")
    certified = rec["status"] == "CERTIFIED"
    if not certified:
        require(bool(rec.get("reason")), "failed root record without reason")
    m = slabs[slab]
    guide = expected_guide(label, m)
    require(rec["guide"] == [z.json() for z in guide], "altered root guide")
    box = parse_box(rec["box"])
    require(box[2].json() == m.json(), "root slab changed")
    require(all(box[i].inside(guide[i]) for i in range(2)), "root outside fixed guide")
    require(box[1].json() == guide[1].json(), "root y-guide changed")
    system = "G" if label in ("L1", "L2", "L3") else "H"
    require(rec["system"] == system, "wrong equivalent system")
    if not certified and "K" not in rec:
        require(rec.get("interrupted") is True or rec.get("undefined") is True,
                "unfinished root has neither interruption nor undefined-evaluation flag")
        # This row is preserved, not promoted to a root certificate or to a
        # claim that its interrupted arithmetic has been fully replayed.
        return None
    # These guard conditions make the mathematical equivalence valid.
    if system == "G":
        require(box[1].squared().b < F(3, 4), "G equivalence strip guard")
        require(not (box[0]+m).zero() and not (box[0]+m-1).zero(), "G primary guard")
        verify_newton_protocol(rec, guide, m)
    else:
        require(not box[1].zero(), "H equivalence requires y != 0")
        require([z.json() for z in box[:2]] == [z.json() for z in guide], "triangular guide changed")
    center = list(map(rational, rec["center"]))
    require(center == [(z.a+z.b)/2 for z in box[:2]], "root center not rational midpoint")
    C = [[rational(v) for v in row] for row in rec["C"]]
    require(len(C) == 2 and all(len(row) == 2 for row in C), "bad preconditioner size")
    determinant = C[0][0]*C[1][1]-C[0][1]*C[1][0]
    require(determinant != 0 and determinant == rational(rec["det_C"]), "singular or wrong preconditioner")
    if system == "G":
        _, replay_slope = replay_axis(D(box[0].a, box[0].b), D(m.a, m.b))
        require(rec["jacobian"][0][0] == replay_slope.json(), "final derivative replay mismatch")
        wanted_C = [[2/(replay_slope.lo+replay_slope.hi), F(0)], [F(0), F(1)]]
        require(C == wanted_C, "G preconditioner was not selected by the frozen rule")
        require(rec["preconditioner_source"] == {"rule": "reciprocal_midpoint_axis_derivative",
                "derivative": replay_slope.json()}, "G preconditioner source mismatch")
    else:
        um = center[0]+(m.a+m.b)/2
        wanted_C = [[F(1, 2), F(0)], [-um/(2*center[1]), 1/(2*center[1])]]
        require(C == wanted_C, "H preconditioner was not the rational midpoint Jacobian inverse")
        expected_source = {"rule": "inverse_point_jacobian_at_midpoints", "mu": str((m.a+m.b)/2),
                           "matrix": [["2", "0"], [str(2*um), str(2*center[1])]]}
        require(rec["preconditioner_source"] == expected_source, "H preconditioner source mismatch")
        require(rec["newton"] == [], "unexpected triangular refinement")
    guards = {"u": box[0]+m, "v": box[0]+m-1, "y_squared": box[1].squared()} if system == "G" else {
              "u": box[0]+m, "y": box[1]}
    require(set(rec["equivalence_guards"]) == set(guards), "root equivalence guard fields changed")
    for key, interval in guards.items():
        compare_stored_interval(interval, rec["equivalence_guards"][key], "root guard "+key)
    values, jacobian, images, q = krawczyk(box, system, center, C)
    recorded_q = rational(rec["q"])
    require(0 <= q <= recorded_q, "stored Krawczyk norm understated")
    if certified:
        require(q < 1, "independent Krawczyk contraction failed")
        require(all(box[i].a < images[i].a and images[i].b < box[i].b for i in range(2)),
                "independent Krawczyk strict inclusion failed")
    stored_interior = True
    for i in range(2):
        compare_stored_interval(values[i], rec["value_at_center"][i], "center residual")
        stored_k = compare_stored_interval(images[i], rec["K"][i], "Krawczyk image")
        stored_interior = stored_interior and box[i].a < stored_k.a and stored_k.b < box[i].b
        for j in range(2):
            compare_stored_interval(jacobian[i][j], rec["jacobian"][i][j], "Jacobian")
            residual = R(int(i == j))-sum((C[i][k]*jacobian[k][j] for k in range(2)), R(0))
            compare_stored_interval(residual, rec["residual_matrix"][i][j], "residual matrix")
    expected_checks = {"strict_interior": stored_interior, "contraction": recorded_q < 1,
                       "invertible": determinant != 0}
    require(rec["checks"] == expected_checks, "root check flags disagree")
    require(certified is all(expected_checks.values()), "root status disagrees with fixed acceptance rules")
    return box if certified else None


def verify_positive(actual, evidence):
    orientation = evidence["orientation"]
    require(type(orientation) is int and orientation in (-1, 1), "bad sign orientation")
    positive = orientation*actual
    lower = rational(evidence["positive_lower"])
    require(lower > 0 and positive.a > 0, "independent strict sign failed")
    require(lower <= positive.a, "claimed positive lower bound is not independently enclosed")
    stored = compare_stored_interval(actual, evidence["interval"], "sign enclosure")
    require((orientation*stored).a == lower, "lower-bound field does not match stored interval")


def verify_sign(box, variant, evidence):
    x, y, m = box
    u, v = x+m, x+m-1
    method = evidence["method"]
    require(variant in ("naive", "geo"), "unknown variant")
    reflected = evidence.get("reflected_y", False)
    require(type(reflected) is bool, "bad reflection flag")
    if variant == "naive":
        require(method == "direct_gradient" and not reflected, "naive variant changed measurement")
    if reflected:
        require(variant == "geo" and y.b < 0, "invalid symmetry reflection")
    work_y = -y if reflected else y
    if method == "direct_gradient":
        index = {"Fx": 0, "Fy": 1}.get(evidence["component"])
        require(index is not None, "invalid gradient component")
        actual = direct_gradient(box)[index]
        guards = {"r1_squared": u.squared()+y.squared(), "r2_squared": v.squared()+y.squared()}
    elif method in ("geo_offaxis_A", "geo_offaxis_B"):
        require(variant == "geo" and not y.zero(), "off-axis equivalence guard failed")
        actual = 2*u-1 if method.endswith("_A") else u.squared()+y.squared()-1
        require(evidence["component"] == ("A" if method.endswith("_A") else "B"), "wrong off-axis component")
        guards = {"y": work_y, "u": u, "A" if method.endswith("_A") else "B": actual}
    elif method == "geo_axis_strip":
        require(variant == "geo" and y.zero(), "axis-strip branch guard failed")
        require(y.squared().b < F(3, 4), "axis strip reaches triangular roots")
        actual, _ = axis_data(x, m)
        require(evidence["component"] == "f", "wrong axis component")
        guards = {"y_squared": y.squared(), "u": u, "v": v}
    else:
        raise InvalidCertificate("unknown sign measurement")
    require(set(evidence["guard_intervals"]) == set(guards), "sign guard fields changed")
    for key, interval in guards.items():
        compare_stored_interval(interval, evidence["guard_intervals"][key], "sign guard "+key)
    verify_positive(actual, evidence)


def verify_leaf(kind, box, evidence, variant, root_boxes):
    x, y, m = box
    if kind == "FAR":
        require((x.squared()+y.squared()).a >= 4, "far boundary guard failed")
        require(rational(evidence["positive_lower"]) == 2, "far witness mismatch")
        require(evidence["method"] == "far_norm" and evidence["threshold_squared"] == "4", "far lemma changed")
        compare_stored_interval(x.squared()+y.squared(), evidence["radius_squared"], "far radius")
    elif kind in ("NEAR_1", "NEAR_2"):
        primary = 1 if kind == "NEAR_1" else 2
        u = x+m-(primary-1)
        require((u.squared()+y.squared()).b <= F(1, 256)**2, "near boundary guard failed")
        require(evidence["primary"] == primary and evidence["domain_puncture_removed"] is True,
                "missing primary puncture convention")
        require(rational(evidence["positive_lower"]) == F(2221, 625), "near witness mismatch")
        require(evidence["method"] == "near_primary" and evidence["delta"] == "1/256", "near lemma changed")
        compare_stored_interval(u.squared()+y.squared(), evidence["radius_squared"], "near radius")
    elif kind == "ROOT_TUBE":
        root_id = evidence["certificate_id"]
        require(root_id in root_boxes, "root leaf has no valid certificate")
        certified = root_boxes[root_id]
        require(all(box[i].inside(certified[i]) for i in range(3)), "root leaf outside certificate")
    elif kind == "SIGN":
        verify_sign(box, variant, evidence)
    elif kind in ("UNRESOLVED", "UNPROCESSED"):
        require(bool(evidence.get("reason")), "undecided box needs a reason")
    else:
        raise InvalidCertificate("unknown terminal kind: " + str(kind))


def iter_jsonl(path, tick):
    try:
        handle = path.open(encoding="utf-8")
    except FileNotFoundError as exc:
        raise IncompleteCertificate("missing " + path.name) from exc
    with handle:
        for number, line in enumerate(handle, 1):
            tick()
            try:
                if not line.endswith("\n"):
                    raise IncompleteCertificate("%s:%d: torn final JSONL row" % (path.name, number))
                require(bool(line.strip()), "empty JSONL row")
                row = json.loads(line)
                require(isinstance(row, dict), "JSONL row is not an object")
                yield row
            except (json.JSONDecodeError, KeyError, TypeError, ValueError, InvalidCertificate) as exc:
                raise InvalidCertificate("%s:%d: %s" % (path.name, number, exc)) from exc


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise IncompleteCertificate("missing " + path.name) from exc
    except json.JSONDecodeError as exc:
        raise InvalidCertificate("invalid JSON: " + path.name) from exc


def file_sha(path, tick=lambda: None):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            tick()
            h.update(block)
    return h.hexdigest()


def verify_result_hashes(run_dir, tick=lambda: None):
    sums = run_dir / "RESULT_SHA256SUMS.txt"
    if not sums.is_file():
        raise IncompleteCertificate("missing RESULT_SHA256SUMS.txt")
    names = set()
    for line in sums.read_text().splitlines():
        tick()
        require("  " in line, "invalid checksum record")
        digest, name = line.split("  ", 1)
        require(len(digest) == 64 and all(c in "0123456789abcdef" for c in digest), "invalid SHA-256")
        p = Path(name)
        require(not p.is_absolute() and ".." not in p.parts and name not in names, "unsafe/duplicate result file")
        names.add(name)
        target = run_dir/p
        require(not target.is_symlink(), "symlink result file")
        if not target.is_file():
            raise IncompleteCertificate("missing manifest-listed result file: "+name)
        require(file_sha(target, tick) == digest, "result SHA-256 mismatch: " + name)
    require({"RUN.json", "RESULT.json", "SIGN_LEDGER.jsonl", "ROOT_CERTIFICATES.jsonl"}.issubset(names),
            "result hash list omits required files")


def check_ledger(path, slabs, variant, root_boxes, tick, leaf_reader=None, max_depth=72):
    # The optional callback is used only by artificial ledger unit checks.
    # Production CLI calls the fixed mathematical reader above.
    leaf_reader = verify_leaf if leaf_reader is None else leaf_reader
    stack = []
    for slab in reversed(range(len(slabs))):
        stack.append((slab, "", (R(-2, 2), R(-2, 2), slabs[slab])))
    counts = Counter(visited=0, total_rows=0, split=0, decided_positive=0, root_leaves=0,
                     unresolved=0, unprocessed=0, max_depth=0)
    volumes = Counter({k: F(0) for k in ("FAR", "NEAR_1", "NEAR_2", "ROOT_TUBE", "SIGN", "UNRESOLVED", "UNPROCESSED")})
    failed_root_slabs = set()
    draining = False
    for row in iter_jsonl(path, tick):
        require(bool(stack), "extra ledger cell")
        slab, node_path, expected = stack.pop()
        node_id = "slab%04d" % slab + ("/"+node_path if node_path else "")
        require(row["id"] == node_id and row["slab"] == slab and row["path"] == node_path,
                "ledger is not the fixed low-child-first tree")
        require(row["depth"] == len(node_path) and row["depth"] <= max_depth, "invalid depth")
        box = parse_box(row["box"])
        require(box_json(box) == box_json(expected), "box does not match exact tree partition")
        cpu, wall = row["cpu_seconds"], row["wall_seconds"]
        require(isinstance(cpu, (int, float)) and isinstance(wall, (int, float)) and
                math.isfinite(cpu) and math.isfinite(wall) and cpu >= 0 and wall >= 0,
                "invalid operation time")
        kind = row["kind"]
        require(not draining or kind == "UNPROCESSED", "mathematical work resumed after drain began")
        draining = draining or kind == "UNPROCESSED"
        counts["total_rows"] += 1
        counts["max_depth"] = max(counts["max_depth"], len(node_path))
        if kind != "UNPROCESSED":
            counts["visited"] += 1
        if kind == "SPLIT":
            require(len(node_path) < max_depth, "split past depth limit")
            axis = len(node_path) % 3
            require(row["axis"] == axis, "changed split axis")
            child_ids = ["slab%04d/" % slab + node_path + bit for bit in ("0", "1")]
            require(row["children"] == child_ids, "changed child order")
            midpoint = (box[axis].a+box[axis].b)/2
            lo, hi = list(box), list(box)
            lo[axis], hi[axis] = R(box[axis].a, midpoint), R(midpoint, box[axis].b)
            stack.append((slab, node_path+"1", tuple(hi)))
            stack.append((slab, node_path+"0", tuple(lo)))
            counts["split"] += 1
        else:
            if kind == "UNRESOLVED":
                reason = row["evidence"].get("reason")
                require((reason == "ROOT_CERTIFICATE_FAILURE" and node_path == "") or
                        (reason == "NO_STRICT_CERTIFICATE" and len(node_path) == max_depth),
                        "UNRESOLVED violates the frozen stop rules")
            leaf_reader(kind, box, row["evidence"], variant, root_boxes)
            volumes[kind] += volume(box)
            key = {"FAR": "decided_positive", "NEAR_1": "decided_positive", "NEAR_2": "decided_positive",
                   "SIGN": "decided_positive", "ROOT_TUBE": "root_leaves", "UNRESOLVED": "unresolved",
                   "UNPROCESSED": "unprocessed"}[kind]
            counts[key] += 1
            if kind == "UNRESOLVED" and row["evidence"].get("reason") == "ROOT_CERTIFICATE_FAILURE":
                failed_root_slabs.add(slab)
    if stack:
        raise IncompleteCertificate("ledger ends with %d unrecorded frontier boxes" % len(stack))
    exact_total = 16*sum((s.b-s.a for s in slabs), F(0))
    require(sum(volumes.values(), F(0)) == exact_total, "rational volume mismatch")
    return dict(counts), {k: str(v) for k, v in sorted(volumes.items())}, str(exact_total), failed_root_slabs


def verify_identity(run, result, inputs, bundle_dir):
    require(run["identity"] == result["identity"], "RUN/RESULT identity mismatch")
    require(run["approvals"] == result["approvals"], "RUN/RESULT approval mismatch")
    require(run["budget"] == result["budgets"] == inputs["budget"], "RUN/RESULT budget mismatch")
    require(run["evidence_grade"] == result["evidence_grade"] == "DIAGNOSTIC_ONLY", "wrong run evidence grade")
    approvals = run["approvals"]
    commit_names = ("bundle_commit", "chat_audit_commit", "judge_execution_commit")
    commits = [approvals[k] for k in commit_names]
    require(all(isinstance(v, str) and re.fullmatch("[0-9a-f]{40}", v) for v in commits)
            and len(set(commits)) == 3, "invalid approval record identifiers")
    require(isinstance(approvals["nonconcurrency_declaration"], str)
            and bool(approvals["nonconcurrency_declaration"].strip())
            and approvals["operator_checks_required"] is True, "missing operator approval/concurrency declaration")
    identity = run["identity"]
    require(identity["production_run"] is True and result["production_run"] is True, "artificial fixture is not a production proof")
    require(identity["scope_commit"] == inputs["scope_commit"], "scope commit mismatch")
    require(identity["manifest_sha256"] == file_sha(bundle_dir/"SHA256SUMS.txt"), "bundle manifest digest mismatch")
    receipt = identity["build_receipt"]
    receipt_bytes = (json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True)+"\n").encode()
    require(hashlib.sha256(receipt_bytes).hexdigest() == identity["build_receipt_sha256"], "build receipt identity mismatch")
    require(receipt["status"] == "PASS" and receipt["role"] == "INDEPENDENT_CHECK"
            and receipt["local_validation"] == "ARTIFICIAL_ONLY" and receipt["production_evaluations"] == 0,
            "invalid build receipt")
    require(receipt["input_sha256"] == identity["input_sha256"]
            and receipt["manifest_sha256"] == identity["manifest_sha256"]
            and receipt["manifest_json_sha256"] == file_sha(bundle_dir/"MANIFEST.json"), "build manifest mismatch")
    sources = receipt["source_sha256"]
    mandatory = {"run_case.py", "run_comparison.py", "verify_certificate.py", "synthetic_checks.py",
                 "build_bundle.py", "build.sh", "src/problem.py", "src/intervals.py", "src/certificates.py", "src/ledger.py"}
    require(mandatory.issubset(sources), "build receipt omits sources")
    for name, expected in sources.items():
        relative = Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts, "unsafe build source path")
        require(file_sha(bundle_dir/relative) == expected, "source identity mismatch: "+name)
    expected_lemmas = {"far_radius": inputs["far_radius"], "near_radius": inputs["near_radius"],
                       **inputs["analytic_positive_witnesses"]}
    require(identity["analytic_lemmas"] == expected_lemmas, "analytic lemma identity mismatch")


def verify_budget_record(result, counts, closed_failed_slabs):
    budget, state = result["budgets"], result["status"]
    fields = ("cpu_seconds", "wall_seconds", "root_preparation_cpu_seconds", "root_preparation_wall_seconds", "drain_seconds")
    for key in fields:
        value = result[key]
        require(type(value) in (int, float) and math.isfinite(value) and value >= 0, "invalid duration: "+key)
    require(result["root_preparation_cpu_seconds"] <= result["cpu_seconds"]
            and result["root_preparation_wall_seconds"] <= result["wall_seconds"], "root time exceeds total")
    require(result["drain_limit_seconds"] == budget["drain_seconds"], "drain limit changed")
    if state != "PARTIAL":
        require(result["drain_seconds"] < budget["drain_seconds"], "drain deadline exceeded without PARTIAL")
    if state in ("COVERED", "UNRESOLVED"):
        require(result["cpu_seconds"] < budget["cpu_seconds"] and result["wall_seconds"] < budget["wall_seconds"],
                "completed result exceeded the frozen scientific budget")
    for key, value in result["counts"].items():
        require(type(value) is int and value >= 0, "invalid count: "+key)
    evaluated = result["counts"]["evaluated_boxes"]
    completed = counts["visited"]-len(closed_failed_slabs)
    stop = result.get("stop_detail")
    may_have_unrecorded_attempt = (counts["unprocessed"] > 0 and isinstance(stop, dict)
                                    and stop.get("phase") == "classification")
    require(evaluated == completed or (may_have_unrecorded_attempt and evaluated == completed+1),
            "evaluated-box count does not match processed ledger nodes")
    require(evaluated <= budget["max_evaluated_boxes"], "evaluated-box budget exceeded")
    if state == "BUDGET":
        reasons = {"CPU budget reached": result["cpu_seconds"] >= budget["cpu_seconds"],
                   "wall-clock budget reached": result["wall_seconds"] >= budget["wall_seconds"],
                   "evaluated-box budget reached": evaluated == budget["max_evaluated_boxes"]}
        require(result["reason"] in reasons and reasons[result["reason"]], "budget stop does not match measured limit")


def verify_run(run_dir, bundle_dir, tick):
    inputs = read_json(bundle_dir/"PLAN_INPUTS.json")
    slabs = validate_inputs(inputs)
    verify_result_hashes(run_dir, tick)
    run, result = read_json(run_dir/"RUN.json"), read_json(run_dir/"RESULT.json")
    variant = result["variant"]
    require(variant == run["variant"] and variant in inputs["variants"], "variant mismatch")
    expected_sha = file_sha(bundle_dir/"PLAN_INPUTS.json")
    require(run["identity"]["input_sha256"] == result["identity"]["input_sha256"] == expected_sha, "input digest mismatch")
    require(run["role"] == result["role"] == "INDEPENDENT_CHECK", "run role mismatch")
    require(result["budgets"] == inputs["budget"], "run used different budgets")
    require(result["status"] in inputs["status_priority"], "unknown outcome status")
    verify_identity(run, result, inputs, bundle_dir)
    if result["status"] == "INCONSISTENT":
        raise InvalidCertificate("producer reported INCONSISTENT: "+str(result.get("reason", "")))
    records, root_boxes, certified_per_slab = {}, {}, Counter()
    failed_slabs = set()
    for rec in iter_jsonl(run_dir/"ROOT_CERTIFICATES.jsonl", tick):
        require(rec["id"] not in records, "duplicate root certificate")
        records[rec["id"]] = rec
        box = verify_root_record(rec, slabs)
        if box is None:
            failed_slabs.add(rec["slab"])
        else:
            root_boxes[rec["id"]] = box
            certified_per_slab[rec["slab"]] += 1
    # Pairwise separation of the five physical guide boxes is checked exactly.
    for slab, m in enumerate(slabs):
        guides = [expected_guide(label, m) for label in ("L1", "L2", "L3", "L4", "L5")]
        for i in range(5):
            for j in range(i):
                require(any(guides[i][k].b < guides[j][k].a or guides[j][k].b < guides[i][k].a for k in range(2)),
                        "root guides are not separated")
    counts, volumes, total, closed_failed_slabs = check_ledger(run_dir/"SIGN_LEDGER.jsonl", slabs, variant, root_boxes, tick)
    for key, value in counts.items():
        require(result["counts"][key] == value, "summary counter mismatch: " + key)
    require(result["counts"]["root_certificates"] == len(records), "root count mismatch")
    require(result["counts"]["certified_roots"] == len(root_boxes), "certified root count mismatch")
    require(closed_failed_slabs.issubset(failed_slabs), "failed slab has no failed root record")
    require(result["counts"]["root_failed_slabs"] == len(closed_failed_slabs), "failed slab count mismatch")
    require(result["counts"]["certified_slabs"] == sum(certified_per_slab[i] == 5 for i in range(len(slabs))),
            "certified slab count mismatch")
    require(result["counts"]["interrupted_roots"] == sum(rec.get("interrupted") is True for rec in records.values()),
            "interrupted-root count mismatch")
    require(result["volumes_by_kind"] == volumes, "volume classification mismatch")
    require(result["compact_volume"] == result["terminal_volume"] == total, "summary volume mismatch")
    require(result["coverage_accounting_complete"] is True, "coverage flag mismatch")
    all_roots = all(certified_per_slab[i] == 5 for i in range(len(slabs)))
    require(result["all_slabs_certified"] is all_roots, "root coverage flag mismatch")
    state = result["status"]
    mathematical_coverage = all_roots and counts["unprocessed"] == counts["unresolved"] == 0
    if state == "COVERED":
        require(mathematical_coverage, "COVERED without five roots and complete certified cover")
    elif state == "UNRESOLVED":
        require(counts["unresolved"] > 0 and counts["unprocessed"] == 0, "UNRESOLVED state mismatch")
    elif state == "BUDGET":
        require(bool(result.get("reason")), "budget stop without reason")
    verify_budget_record(result, counts, closed_failed_slabs)
    return {"variant": variant, "producer_status": state, "certificate_status": "VERIFIED",
            "mathematical_coverage": mathematical_coverage and state == "COVERED",
            "counts": counts, "verified_roots": len(root_boxes), "slab_count": len(slabs),
            "volumes_by_kind": volumes, "exact_compact_volume": total,
            "completed_root_protocols_replayed": True, "budget_record_checked": True,
            "unfinished_root_records_not_used_as_certificates": [key for key, rec in records.items() if "K" not in rec],
            "approval_contents_require_external_audit": True,
            "input_sha256": expected_sha, "producer_result_sha256": file_sha(run_dir/"RESULT.json")}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory", type=Path)
    args = parser.parse_args(argv)
    run_dir, bundle_dir = args.run_directory.resolve(), Path(__file__).resolve().parent
    if not run_dir.is_dir():
        parser.error("existing run directory is required")
    destination = run_dir/"INDEPENDENT_CHECK.json"
    if destination.exists():
        parser.error("independent check already exists; preserve it and use an unchanged copy of the result")
    start_wall, start_cpu = time.monotonic(), time.process_time()
    def interrupted(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    def tick():
        if time.monotonic()-start_wall >= 7200:
            raise VerificationBudget("fixed independent-check wall budget reached")
    report = {"schema": 1, "role": "INDEPENDENT_CHECK", "evidence_grade": "DIAGNOSTIC_ONLY",
              "reader": "separate_exact_rational_code", "sqrt_grid_bits": 192,
              "reader_sha256": file_sha(Path(__file__)), "judge_adoption": "NOT_DECIDED"}
    code = 2
    try:
        report.update(verify_run(run_dir, bundle_dir, tick))
        code = 0 if report["mathematical_coverage"] else 1
    except IncompleteCertificate as exc:
        report.update(certificate_status="PARTIAL", mathematical_coverage=False, reason=str(exc))
    except VerificationBudget as exc:
        report.update(certificate_status="BUDGET", mathematical_coverage=False, reason=str(exc))
    except (InvalidCertificate, KeyError, TypeError, ValueError, IndexError, ArithmeticError, OSError) as exc:
        report.update(certificate_status="INCONSISTENT", mathematical_coverage=False, reason=str(exc))
    except KeyboardInterrupt:
        report.update(certificate_status="PARTIAL", mathematical_coverage=False, reason="operator interruption")
    report.update(cpu_seconds=time.process_time()-start_cpu, wall_seconds=time.monotonic()-start_wall)
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)+"\n")
    (run_dir/"INDEPENDENT_CHECK_SHA256SUMS.txt").write_text(file_sha(destination)+"  INDEPENDENT_CHECK.json\n")
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
