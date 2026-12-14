"""Experiment 4-1. The interval side uses the public GeoEnclosure API only."""

from collections import Counter
from functools import lru_cache
from fractions import Fraction as Q

from geoenclosure import box, enclose as en, krawczyk as kr, read
from isolate import equation, isolate

CURVE_DEPTH, CURVE_LIMIT = 20, 4096
POLY_DEPTH, POLY_LIMIT = 64, 4096
RADIUS = Q(1, 2**24)
TYPES = ("minima", "saddles", "maxima")


class Unresolved(Exception):
    """Only a specified mathematical or budget stop may produce UNDECIDED."""


class EulerError(ArithmeticError):
    pass


def check_euler(counts, cell):
    a, b, c = counts
    if a-b+c != 0:
        raise EulerError(f"STOP: Euler mismatch at {cell}, counts={counts}")


class Calls:
    """Count direct application calls, never monkey-patch the package."""
    def __init__(self):
        self.totals = Counter()

    def __call__(self, fn, *args, **kw):
        self.totals[fn.__module__.split(".")[-1] + "." + fn.__qualname__] += 1
        return fn(*args, **kw)


class Model:
    def __init__(self, kappa, backend, calls):
        self.kappa, self.backend, self.call = kappa, backend, calls
        self.stats = Counter()
        # One cache per model and backend. No precomputation of a parameter grid.
        self.image = lru_cache(maxsize=32768)(self.curve_image)
        self.pt = lru_cache(maxsize=128)(lambda q: calls(en.point, str(q)))
        self.k = self.pt(kappa)
        self.one, self.two, self.six, self.twelve = map(self.pt, (1, 2, 6, 12))
        self.allowed = calls(en.interval, 0, 2)
        self.pi = self.pt(4)*calls(en.atan, self.one)

    def sq(self, x):
        return self.call(en.sq, x)

    def sign(self, x):
        status = self.call(read.sign, x)
        if status == read.Sign.POS:
            return 1
        if status == read.Sign.NEG:
            return -1
        return 0

    def need_sign(self, x, reason="SIGN"):
        value = self.sign(x)
        if not value:
            raise Unresolved(reason)
        return value

    def curve_image(self, kind, orientation, j, d):
        """None means impossible, () means refine, (U,V) encloses a critical image."""
        self.stats["curve_intervals_evaluated"] += 1
        x = self.call(en.interval, str(Q(2*j, 1 << d)-1), str(Q(2*j+2, 1 << d)-1))
        x2 = self.sq(x)
        a, b = self.one-x2, self.one+x2
        if kind == "normal":
            # c=x on the equal-cosine branch. k=0 is covered by the tangent test.
            sk = self.pt(orientation*self.kappa)
            num = self.twelve*x*a + sk*b
            if self.sign(num-self.pt(8)*self.call(en.interval, -1, 1)*a):
                return None
            if not self.sign(a):
                return ()
            twice_v = num/a
            D = -self.six*x2 - self.two*sk*x*x2/a
        else:
            z, w = self.pt(orientation)*a/b, self.two*x/b
            # |k/w| = |2v-6T| <= 20, since |T| <= 2.
            if self.sign(self.k-self.pt(20)*abs(w)) > 0:
                return None
            w2 = self.sq(w)
            M = self.six*self.k*self.sq(z)*z*w - self.pt(36)*self.sq(w2)
            N = self.sq(self.k*z) + self.twelve*self.k*z*w
            if self.sign(N-M*self.allowed):
                return None
            if not self.sign(M) or not self.sign(w):
                return ()
            L = self.call(en.clip, N/M, self.allowed)
            if L is None:
                return None
            T = z*L
            if self.sign(self.sq(T)-self.pt(4)*(L-self.one)) < 0:
                return None
            twice_v = self.six*T + self.k/w
            D = (self.one-L)*(self.six+self.k*z/w)
        return self.pt(3)-self.two*D, twice_v/self.two

    def exclude_curves(self, u, v):
        # Fixed orientation order, lower child first. All tests include the endpoints.
        for kind in ("normal", "off"):
            for orientation in (1, -1):
                stack = [(0, 0)]
                while stack:
                    self.curve_nodes += 1
                    if self.curve_nodes > CURVE_LIMIT:
                        raise Unresolved("INNER_LIMIT")
                    j, d = stack.pop()
                    self.stats["curve_nodes"] += 1
                    bounds = self.image(kind, orientation, j, d)
                    if bounds is None:
                        continue
                    if bounds and (self.call(en.clip, bounds[0], u) is None or
                                   self.call(en.clip, bounds[1], v) is None):
                        continue
                    if d == CURVE_DEPTH:
                        self.stats["unseparated_"+kind] += 1
                        raise Unresolved("BOUNDARY")
                    stack.extend(((2*j+1, d+1), (2*j, d+1)))

    def classify_hessian(self, a, b, cross):
        det = self.need_sign(a*b-self.sq(cross))
        if det < 0:
            return "saddles"
        return "minima" if self.need_sign(a) > 0 else "maxima"

    def regular_cell(self, tile):
        u, v = self.call(en.from_box, tile)
        D = (self.pt(3)-u)/self.two
        plus = D-self.six+self.two*v
        minus = self.six+self.two*v-D
        for diag in (plus, minus):
            self.need_sign(diag-self.k, "BOUNDARY")
            self.need_sign(diag+self.k, "BOUNDARY")
        self.need_sign(plus*minus-self.sq(self.k), "BOUNDARY")
        # D+(2v-sigma*k)^2/24=0 is the tangential double root condition.
        for s in (1, -1):
            delta = self.sq(self.two*v-self.pt(s*self.kappa)) + self.pt(24)*D
            self.need_sign(delta, "BOUNDARY")
        if self.kappa:
            self.exclude_curves(u, v)
        for a, b, multiplicity in ((plus, plus, 1), (minus, minus, 1), (plus, minus, 2)):
            self.counts[self.classify_hessian(a, b, self.k)] += multiplicity

    def interior(self, c):
        lower, upper = self.sign(c+self.one), self.sign(self.one-c)
        if lower < 0 or upper < 0:
            return False
        if not lower or not upper:
            raise Unresolved("BOUNDARY")
        return True

    def angle(self, c):
        # The argument here has already passed the strict interior check.
        t = self.call(en.sqrtp, (self.one-c)/(self.one+c))
        return self.two*self.call(en.atan, t)

    def trig(self, angles):
        return [(self.call(en.sin, x), self.call(en.cos, x)) for x in angles]

    def g(self, c):
        return self.D + self.two_v*c - self.six*self.sq(c)

    def gradient(self, angles):
        (s, c), (t, d) = self.trig(angles)
        return s*self.g(c)-self.k*c*t, t*self.g(d)-self.k*d*s

    def hessian(self, angles):
        (s, c), (t, d) = self.trig(angles)
        cross = -self.k*c*d
        coupling = self.k*s*t
        def diag(x, y):
            return y*self.g(y) + self.sq(x)*(self.twelve*y-self.two_v) + coupling
        return ((diag(s, c), cross), (cross, diag(t, d)))

    def certify(self, x, y, multiplicity):
        sides = []
        for angle in (x, y):
            lo, hi = (Q(str(q)) for q in self.call(en.Interval.bounds, angle))
            if hi-lo >= RADIUS:
                raise Unresolved("OVERLAP")
            mid = (lo+hi)/2
            sides.append((str(mid-RADIUS), str(mid+RADIUS)))
        lift = self.call(box.Box, sides, backend=self.backend)
        result = self.call(kr.test, lift, self.gradient, self.hessian)
        self.stats[result.status.name] += 1
        if result.status == kr.KStatus.NO_ROOT:
            raise ArithmeticError("Krawczyk exclusion contradicts constructed root")
        if result.status != kr.KStatus.UNIQUE_ROOT:
            raise Unresolved("KRAWCZYK")
        H = self.hessian(self.call(en.from_box, lift))
        self.counts[self.classify_hessian(H[0][0], H[1][1], H[0][1])] += multiplicity

    def diagonal_and_axes(self):
        for s in (1, -1):
            B = self.two_v - self.pt(s*self.kappa)
            delta = self.sq(B)+self.pt(24)*self.D
            if self.need_sign(delta) < 0:
                continue
            rad = self.call(en.sqrtp, delta)
            for c in ((B-rad)/self.twelve, (B+rad)/self.twelve):
                if self.interior(c):
                    x = self.angle(c)
                    self.certify(x, x if s == 1 else -x, 2)
                    if not self.kappa and s == 1:
                        # One fixed angle and one free angle, either order and either sign.
                        self.certify(self.pt(0), x, 4)
                        self.certify(self.pi, x, 4)

    def polynomial_tick(self):
        self.poly_nodes += 1
        if self.poly_nodes > POLY_LIMIT:
            raise Unresolved("INNER_LIMIT")
        self.stats["polynomial_nodes"] += 1

    def unequal(self, v, D):
        for chart in (1, -1):
            poly = equation(v, D, self.kappa, chart)
            for direction in (1, -1):
                roots = isolate(poly, direction, POLY_DEPTH, self.polynomial_tick)
                if roots is None:
                    raise Unresolved("DEPTH")
                for lo, hi in roots:
                    x = self.call(en.interval, str(lo), str(hi))
                    J = self.one + self.sq(x)
                    z, w = self.pt(chart)*(self.one-self.sq(x))/J, self.two*x/J
                    self.need_sign(z*w)
                    L = (self.two_v*w-self.k)/(self.six*z*w)
                    if self.sign(L) < 0 or self.sign(L-self.two) > 0:
                        continue
                    if self.need_sign(L) < 0:
                        raise ArithmeticError("unexpected negative L")
                    T, P = z*L, L-self.one
                    discr = self.sq(T)-self.pt(4)*P
                    if self.need_sign(discr) < 0:
                        continue
                    rad = self.call(en.sqrtp, discr)
                    c, d = (T+rad)/self.two, (T-rad)/self.two
                    if self.interior(c) and self.interior(d):
                        x, y = self.angle(c), self.angle(d)
                        self.certify(x, y if direction == 1 else -y, 4)

    def solve(self, tile, cell):
        self.curve_nodes = self.poly_nodes = 0
        self.counts = Counter()
        try:
            self.regular_cell(tile)
            u, v = (Q(str(q)) for q in self.call(box.Box.midpoint, tile))
            D = (3-u)/2
            self.D, self.two_v = self.pt(D), self.pt(2*v)
            self.diagonal_and_axes()
            self.unequal(v, D)
        except Unresolved as exc:
            return str(exc), None
        counts = tuple(self.counts[name] for name in TYPES)
        check_euler(counts, cell)
        return "", counts
