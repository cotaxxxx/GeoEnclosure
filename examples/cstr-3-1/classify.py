"""Uniform cell counts by directed crossings on the real temperature line."""

from fractions import Fraction

from geoenclosure import cover, enclose as en
from geoenclosure.read import Sign, sign

from problem import INTERPOLATE_FROM, MAX_DEPTH, MAX_VISITS, WIDTHS, extent


def _strict(z):
    s = sign(z)
    return 1 if s == Sign.POS else -1 if s == Sign.NEG else 0


class _Cell:
    def __init__(self, model, tile):
        self.top = extent(model)
        self.series = model == "series"
        self.t, beta = en.from_box(tile)
        self.one, self.two = en.point(1), en.point(2)
        self.fifteen, self.twenty = en.point(15), en.point(20)
        self.c = self.one + beta
        (tl, th), (bl, bh) = tile.bounds
        low_t, high_t = en.point(tl), en.point(th)
        low_c, high_c = self.one + en.point(bl), self.one + en.point(bh)
        self.corners = ((low_t, high_c), (high_t, low_c))
        self.anchor = (low_t, low_c)
        self.cache = {}
        self.trace = dict(visits=0, max_depth=0, corner_evals=0, strips=[], signs=[], blocked=None)

    def fractions(self, t, z):
        x = self.one / (self.one + en.exp(-(t + z)))
        if self.series:
            y = self.one / (self.one + self.twenty * en.exp(-(t + z / self.two)))
        else:
            y = en.point(0)
        return x, y

    def residual(self, corner, theta):
        t, c = corner
        z = en.point(str(theta))
        x, y = self.fractions(t, z)
        return self.fifteen * x * (self.one + self.two * y) - c * z

    def endpoint(self, side, theta):
        key = side, theta
        if key not in self.cache:
            self.cache[key] = self.residual(self.corners[side], theta)
            self.trace["corner_evals"] += 1
        return self.cache[key]

    def separated(self, a, b):
        # Interpolate only the two extremal parameter corners. See DESIGN §2.
        bound = 15 if self.series else Fraction(15, 4)
        error = en.point(str(bound * (b - a)**2 / 8))
        return (all(_strict(self.endpoint(0, z) - error) == 1 for z in (a, b)) or
                all(_strict(self.endpoint(1, z) + error) == -1 for z in (a, b)))

    def strip(self, a, b, depth):
        z = en.interval(str(a), str(b))
        x, y = self.fractions(self.t, z)
        w = self.c * z / self.fifteen
        x = en.clip(x, w / (self.one + self.two * y))
        if x is None:
            return "E"
        if self.series:
            y = en.clip(y, (w / x - self.one) / self.two)
            if y is None:
                return "E"
            x = en.clip(x, w / (self.one + self.two * y))
            if x is None:
                return "E"
        h = self.one - x
        if self.series:
            h = h + y * (self.one - y) / (self.one + self.two * y)
        direction = _strict(z * h - self.one)
        if direction:
            return "U" if direction > 0 else "D"
        if depth >= INTERPOLATE_FROM and self.separated(a, b):
            return "E"
        return None

    def solve(self):
        trace = self.trace
        pending = [(Fraction(0), Fraction(self.top), 0)]
        runs = []
        while pending:
            a, b, depth = pending.pop()
            if trace["visits"] >= MAX_VISITS:
                trace["blocked"] = [str(a), str(b)]
                return cover.UNDECIDED("INNER_LIMIT")
            trace["visits"] += 1
            trace["max_depth"] = max(depth, trace["max_depth"])
            tag = self.strip(a, b, depth)
            if tag is None:
                if depth == MAX_DEPTH:
                    trace["blocked"] = [str(a), str(b)]
                    return cover.UNDECIDED("DEPTH")
                m = (a + b) / 2
                pending.extend(((m, b, depth + 1), (a, m, depth + 1)))
                continue
            trace["strips"].append([depth, tag])
            if not runs or runs[-1][1] != tag:
                runs.append((a, tag))

        # At a change of tag no parameter in the connected cell admits a zero.
        # An interval evaluation at one corner then fixes the sign for everyone.
        signs = trace["signs"]
        signs.append(1)
        for a, _ in runs[1:]:
            value = _strict(self.residual(self.anchor, a))
            if not value:
                trace["blocked"] = [str(a), str(a)]
                return cover.UNDECIDED("SIGN")
            signs.append(value)
        signs.append(-1)
        count = 0
        for (_, tag), left, right in zip(runs, signs[:-1], signs[1:], strict=True):
            if left == right:
                continue
            if tag != ("U" if left < right else "D"):
                raise ArithmeticError("crossing contradicts the strip enclosure")
            count += 1
        if count <= 0 or not count % 2:
            raise ArithmeticError("inconsistent terminal signs")
        return cover.DECIDED(f"roots={count}")


def classify(model, tile, traces):
    """One outer call. Append a diagnostic trace only for a terminal grid cell."""
    for axis, ((a, b), width) in enumerate(zip(tile.bounds, WIDTHS, strict=True)):
        target = type(a)(width.numerator, width.denominator)
        if b - a > target:
            return cover.SPLIT(axis)
        if b - a != target:
            raise ValueError("unexpected grid width")
    cell = _Cell(model, tile)
    decision = cell.solve()
    traces.append(cell.trace)
    return decision
