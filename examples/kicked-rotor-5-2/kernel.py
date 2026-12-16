"""One-dimensional uniform certificates. Run inside one public precision context."""
from fractions import Fraction as Q
from functools import lru_cache

from geoenclosure import enclose as en

from declarations import (BAND_CALLS, GRID, MAX_DEPTH, MIN_DEPTH, MODELS,
                          NAMES, PARAM_CALLS, PARAM_DEPTH)
from rules import (InvariantError, branches, classify_band, crossings, fixed_check,
                   invariant, pair, require, sign)


def packed(interval):
    a, b = interval.bounds()
    return [int(a.numerator)*GRID // int(a.denominator),
            -((-int(b.numerator)*GRID) // int(b.denominator))]


def clip(a, b):
    v = en.clip(a, b)
    if v is None:
        raise InvariantError("empty intersection of two unconditional enclosures")
    return v


def ratio(q):
    return Q(int(q.numerator), int(q.denominator))


def symmetric(v):
    return en.hull(v, -v)


class Geometry:
    """A cache belongs to exactly one model/backend/precision and one run."""
    def __init__(self, model):
        self.model = model
        self.c = MODELS[model]
        self.C, self.C2 = en.point(str(self.c)), en.point(str(2*self.c))
        self.one, self.two, self.four = map(en.point, (1, 2, 4))
        self.half = en.point("1/2")
        self.pi = self.four * en.atan(self.one)
        self.turn = self.pi * self.two
        self.arc = lru_cache(maxsize=4096)(self._arc)
        self.point = lru_cache(maxsize=4096)(self._point)

    def trig(self, x):
        s, t = en.sin(x), en.cos(x)
        if not self.c:
            return s, t, self.C, self.C
        return s, t, self.C2*s*t, self.C2*(en.sq(t)-en.sq(s))

    def _point(self, t):
        return self.trig(self.turn * en.point(str(t)))

    def _arc(self, depth, index):
        a, b = Q(index, 1 << depth), Q(index+1, 1 << depth)
        x = self.turn * en.interval(str(a), str(b))
        mid = (a+b)/2
        center = self.turn * en.point(str(mid))
        radius = self.turn * en.interval(str(a-mid), str(b-mid))
        seam = x if a == 0 else x-self.turn if b == 1 else None
        return x, self.trig(x), center, self.point(mid), radius, seam


class Attempt:
    def __init__(self, geo, domain):
        self.g = geo
        self.domain = domain
        self.K, self.L = en.from_box(domain)
        self.kc, self.lc = (en.point(q) for q in domain.midpoint())
        g, K, L = geo, self.K, self.L
        self.R2 = en.sq(K)+en.sq(L)
        R = en.sqrtp(self.R2)
        self.M = R + g.C
        self.Md = R + g.C2
        self.Bmin = en.point(str(4-2*g.c))-R
        self.D2 = R+en.point(str(4*g.c))
        self.d0 = K + g.C2
        self.boundP = self.D2*(g.two+self.Md)*(g.one+(g.two+self.Md)*g.half)
        # Exactly the expression order of the native seam probes.
        y = L/g.two
        s, t = en.sin(y), en.cos(y)
        p, d = K*s+L*t, K*t-L*s
        h, e = g.C*en.sin(L), g.C2*en.cos(L)
        self.seams = [(L+(h+p), (g.two+self.d0)*(g.two+(e+d))),
                      (L+(h-p), (g.two+self.d0)*(g.two+(e-d)))]
        self.native = [g.pi, R, self.M, self.Bmin, self.D2, L, self.d0,
                       *self.seams[0], *self.seams[1]]
        require(len(self.native) == len(NAMES), "probe count")
        require(sign(packed(g.turn-self.M)) == 1, "lift bound failed")
        self.omit = sign(packed(g.pi-self.M)) == 1
        self.first_limit = symmetric(R)
        self.source = {}
        self.images = {}

    def eval_kick(self, tr, k=0, center=False):
        s, t, h, e = tr
        K, L = (self.kc, self.lc) if center else (self.K, self.L)
        p, d = K*s+L*t, K*t-L*s
        if not center:
            p, d = clip(p, self.first_limit), clip(d, self.first_limit)
        return (h-p, e-d) if k else (h+p, e+d)

    def at_x(self, pos):
        if pos not in self.source:
            x, tr, xc, tc, delta, seam = self.g.arc(*pos)
            f, d = self.eval_kick(tr)
            if seam is not None:
                d = clip(d, self.d0 + symmetric(self.D2 * seam))
                f = clip(f, self.L + d*seam)
            fm, _ = self.eval_kick(tc)
            f = clip(f, fm+d*delta)
            self.source[pos] = (f, d, fm)
        return self.source[pos]

    def image(self, pos):
        if pos not in self.images:
            g = self.g
            x, _, xc, _, delta, _ = g.arc(*pos)
            f, d, fm = self.at_x(pos)
            u = clip(x+g.half*f, xc+g.half*fm+(g.one+g.half*d)*delta)
            self.images[pos] = g.trig(u)
        return self.images[pos]

    def centered(self, pos, k, e, P):
        """Mean value over (x,K,L) around an exact box centre."""
        g = self.g
        _, tr, xc, tc, delta, _ = g.arc(*pos)
        fc, _ = self.eval_kick(tc, center=True)
        yc = g.trig(xc+g.half*fc)
        gc, _ = self.eval_kick(yc, k, center=True)
        s, t = self.image(pos)[:2]
        factor = g.one+e*g.half
        sk = factor*tr[0] + (-s if k else s)
        sl = factor*tr[1] + (-t if k else t)
        return (fc+gc+(P-g.four)*g.half*delta
                + sk*(self.K-self.kc) + sl*(self.L-self.lc))

    def product_form(self, x, f):
        """Zero second harmonic only. Return S and an optional P at roots."""
        g = self.g
        z = f*g.half*g.half
        sz = en.sin(z)
        s, t, _, _ = g.trig(x+z)
        p, d = self.K*s+self.L*t, self.K*t-self.L*s
        S = -(g.two*sz*d)
        if sign(packed(d)):
            return S, g.four-self.R2
        if sign(packed(sz)):
            return S, en.sq(g.two+p*sz)
        return S, None

    def evaluate(self, branch, depth, index):
        """Return precisely the terminal witnesses or an inconclusive tuple."""
        g = self.g
        pos = depth, index
        if branch == "B" and sign(packed(self.Bmin)) > 0:
            return packed(g.four+symmetric(self.Md))
        f, d, _ = self.at_x(pos)
        fp = packed(f)
        if branch == "f":
            return fp if sign(fp) else fp+packed(d)

        B = None
        if branch == "B":
            B = g.four+d+symmetric(self.D2*abs(f)*g.half*g.half)
            B = clip(B, g.four+symmetric(self.Md))
            if sign(packed(B)):
                return packed(B)
            if not sign(fp):
                # A possible diagonal contact cannot certify a B-root.
                return packed(B)+packed((g.two+d)*(g.two+symmetric(self.Md)))+fp
            k, m = 0, 0
        else:
            k, m = map(int, branch.split(":"))
        shift = g.turn if m == 1 else -g.turn if m == -1 else None
        if m:
            outer = packed(f+symmetric(self.M)-shift)
            if sign(outer):
                return outer

        x, _, _, _, _, seam = g.arc(*pos)
        v, e = self.eval_kick(self.image(pos), k)
        S = f+v
        P = (g.two+d)*(g.two+e)
        if seam is not None:
            Ss, Ps = self.seams[k]
            P = clip(P, Ps+symmetric(self.boundP*seam))
            S = clip(S, Ss+(P-g.four)*g.half*seam)
        root_P = None
        if k == 1 and m == 0 and not g.c:
            product, root_P = self.product_form(x, f)
            S = clip(S, product)
        raw = S-shift if m else S
        # Only unconditional P can tighten S over an entire angle band.
        if depth >= 3 and not sign(packed(raw)):
            S = clip(S, self.centered(pos, k, e, P))
            raw = S-shift if m else S
        target = clip(B, g.two*S/f) if B is not None else raw
        values = packed(target)
        if sign(values):
            return values
        values += packed(P if root_P is None else root_P)
        if B is not None:
            values += fp
        return values


def circle(attempt, branch):
    leaves, tags = [], []
    calls = 0

    def visit(depth, index):
        nonlocal calls
        if calls == BAND_CALLS:
            return "INNER_LIMIT"
        calls += 1
        values = attempt.evaluate(branch, depth, index)
        tag = classify_band(branch, values)
        if type(tag) is int or (tag is not None and depth >= MIN_DEPTH):
            leaves.append([depth, index, *values])
            tags.append(tag)
            return None
        if depth == MAX_DEPTH:
            leaves.append([depth, index, *values])
            return "SIGN"
        return visit(depth+1, 2*index) or visit(depth+1, 2*index+1)

    reason = visit(0, 0)
    counts = None
    if reason is None:
        counts = crossings(tags)
        if counts is None:
            reason = "OVERLAP"
    return dict(branch=branch, calls=calls, bands=leaves,
                counts=counts, reason=reason or "ANSWER")


def solve(geo, domain):
    a = Attempt(geo, domain)
    observed = [packed(value) for value in a.native]
    record = dict(observed=observed, circles=[], counts=None, reason="BOUNDARY")
    if not geo.c and all(lo == 0 for lo, hi in domain.bounds):
        return record
    oriented = {}
    for name in branches(a.omit):
        trace = circle(a, name)
        record["circles"].append(trace)
        if trace["counts"] is None:
            record["reason"] = trace["reason"]
            return record
        oriented[name] = trace["counts"]
        if name == "f":
            fixed_check(oriented[name])
        elif name in ("B", "1:0"):
            require(all(v % 2 == 0 for v in oriented[name]), "odd m=0 count")
        elif name.startswith("1:"):
            require(oriented["0"+name[1:]] == oriented[name], "unmatched lifts")
    record.update(counts=pair(oriented), reason="ANSWER")
    return record


def certify(geo, domain):
    """Return a finite ordered transcript, keeping failed parent attempts."""
    attempts = []

    def visit(subdomain, path):
        require(len(attempts) < PARAM_CALLS, "parameter budget exceeded")
        part = solve(geo, subdomain)
        part["path"] = path
        attempts.append(part)
        if part["counts"] is not None or len(path) == PARAM_DEPTH:
            return part["counts"], part["reason"]
        if not geo.c and all(lo == 0 for lo, hi in subdomain.bounds):
            return None, "BOUNDARY"
        left, right = subdomain.split(len(path) % 2)
        first, reason = visit(left, path+"0")
        if first is None:
            return None, reason
        second, reason = visit(right, path+"1")
        if second is None:
            return None, reason
        if first != second:
            return None, "BOUNDARY"
        invariant(first)
        return first, "ANSWER"

    counts, reason = visit(domain, "")
    return dict(counts=counts, reason=reason, attempts=attempts)
