"""Affine angle charts and all actions of the dihedral group on four cyclic gaps."""
from fractions import Fraction
from interval import CFG, GAP, S, exact, tick

# A form is an offset in ticks and integer coefficients of coordinates in ticks.
def delta(q, p, extra=0):
    return q[0]-p[0]+extra, tuple(a-b for a,b in zip(q[1],p[1]))


def affine(form, X):
    lo = hi = form[0]
    for a,(l,h) in zip(form[1], X):
        if a > 0:
            lo += a*l
            hi += a*h
        elif a < 0:
            lo += a*h
            hi += a*l
    return lo,hi


class Chart:
    def __init__(self, name):
        self.name = name
        self.n = {"A":3, "V":1, "E":2}[name]
        zero = (0, (0,)*self.n)
        basis = [(0, tuple(int(i==j) for i in range(self.n))) for j in range(self.n)]
        if name == "A":
            self.pos = [zero, *basis]
            self.rows = (1,2,3)
        elif name == "V":
            a, = basis
            self.pos = [zero,a,(S//2,zero[1]),delta(zero,a,S)]
            self.rows = (1,)
        else:
            self.pos = [*(delta(zero,p) for p in reversed(basis)), *basis]
            self.rows = (2,3)
        self.pairs = [(i,j,delta(self.pos[j],self.pos[i])) for i in range(len(self.pos)) for j in range(i+1,len(self.pos))]
        self.gaps = [delta(self.pos[(i+1)%len(self.pos)],self.pos[i],S if i==len(self.pos)-1 else 0) for i in range(len(self.pos))]
        self.aliases = []
        for direction in (1,-1):
            for start in range(len(self.pos)):
                transforms = []
                for k in range(1,len(self.pos)):
                    j = (start+direction*k)%len(self.pos)
                    if direction==1:
                        f = delta(self.pos[j],self.pos[start],S if j<start else 0)
                    else:
                        f = delta(self.pos[start],self.pos[j],S if j>start else 0)
                    transforms.append(f)
                self.aliases.append(transforms)
        self.initial = tuple((0,S if name=="A" else S//2) for _ in basis)


CHART = {name:Chart(name) for name in ("A","E","V")}


def physical(X, ch, whole=False):
    return all(affine(g,X)[0 if whole else 1] >= GAP for g in ch.gaps)


def midpoint(X):
    return tuple(exact((lo+hi)//2) for lo,hi in X)


def split(X):
    k = max(range(len(X)), key=lambda i:X[i][1]-X[i][0])
    lo,hi = X[k]
    m = (lo+hi)//2
    if m==lo:
        raise ArithmeticError("fixed grid exhausted")
    return X[:k]+((lo,m),)+X[k+1:], X[:k]+((m,hi),)+X[k+1:]


def candidates(toy):
    data = CFG["classes"][:1] if toy else CFG["classes"]
    for spec in data:
        acc = Fraction(0)
        c = []
        for s in spec["degree_gaps"][:-1]:
            acc += Fraction(s)/360
            c.append(tick(acc))
        yield spec["id"], tuple(c)


def contained(ch, X, certs):
    # A necessary maximum-gap condition avoids most of the eight coordinate changes.
    gaps = [affine(g,X) for g in ch.gaps]
    minmax, maxmax = max(p[0] for p in gaps), max(p[1] for p in gaps)
    for label, cert in certs.items():
        if minmax>cert["max_gap"][1] or maxmax<cert["max_gap"][0]:
            continue
        target = cert["X"]
        for transform in ch.aliases:
            for f,(l,h) in zip(transform,target):
                a,b=affine(f,X)
                if a<l or b>h:
                    break
            else:
                return label
    return None
