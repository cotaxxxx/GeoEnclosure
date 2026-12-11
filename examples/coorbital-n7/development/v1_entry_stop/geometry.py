"""Odd-satellite charts; rotation/reflection actions in exact affine arithmetic."""
from fractions import Fraction
from interval import CFG,GAP,S,exact,tick


def delta(q,p,extra=0):
    return q[0]-p[0]+extra,tuple(a-b for a,b in zip(q[1],p[1]))


def affine(form,X):
    lo=hi=form[0]
    for a,(l,h) in zip(form[1],X):
        if a>0: lo+=a*l; hi+=a*h
        elif a<0: lo+=a*h; hi+=a*l
    return lo,hi


class Chart:
    def __init__(self,name,satellites=7,gap=GAP):
        if satellites<3 or satellites%2!=1 or name not in ('A','O'):
            raise ValueError('odd-satellite A/O chart required')
        self.name,self.N,self.gap=name,satellites,gap
        self.n=satellites-1 if name=='A' else (satellites-1)//2
        zero=(0,(0,)*self.n)
        basis=[(0,tuple(int(i==j) for i in range(self.n))) for j in range(self.n)]
        self.pos=[zero,*basis] if name=='A' else [zero,*basis,*(delta(zero,p,S) for p in reversed(basis))]
        self.rows=tuple(range(1,self.n+1))
        self.pairs=[(i,j,delta(self.pos[j],self.pos[i])) for i in range(self.N) for j in range(i+1,self.N)]
        self.gaps=[delta(self.pos[(i+1)%self.N],self.pos[i],S if i==self.N-1 else 0) for i in range(self.N)]
        self.aliases=[]
        for direction in (1,-1):
            for start in range(self.N):
                forms=[]
                for k in range(1,self.N):
                    j=(start+direction*k)%self.N
                    form=(delta(self.pos[j],self.pos[start],S if j<start else 0) if direction==1 else
                          delta(self.pos[start],self.pos[j],S if j>start else 0))
                    forms.append(form)
                self.aliases.append(forms)
        self.initial=tuple((0,S if name=='A' else S//2) for _ in basis)


def charts(profile=CFG):
    gap=int(Fraction(profile['gap_turns'])*S)
    return {name:Chart(name,profile['satellites'],gap) for name in ('A','O')}


CHART=charts()


def physical(X,ch,whole=False):
    return all(affine(g,X)[0 if whole else 1]>=ch.gap for g in ch.gaps)


def midpoint(X):
    return tuple(exact((lo+hi)//2) for lo,hi in X)


def split(X):
    k=max(range(len(X)),key=lambda i:X[i][1]-X[i][0])
    lo,hi=X[k]; m=(lo+hi)//2
    if m==lo: raise ArithmeticError('fixed grid exhausted')
    return X[:k]+((lo,m),)+X[k+1:],X[:k]+((m,hi),)+X[k+1:]


def candidates(toy,profile=CFG):
    for spec in (profile['classes'][:1] if toy else profile['classes']):
        acc=Fraction(0); center=[]
        for s in spec['degree_gaps'][:-1]:
            acc+=Fraction(s)/360; center.append(tick(acc))
        yield spec['id'],tuple(center)


def contained(ch,X,certs):
    gaps=[affine(g,X) for g in ch.gaps]
    minmax,maxmax=max(p[0] for p in gaps),max(p[1] for p in gaps)
    for label,cert in certs.items():
        if minmax>cert['max_gap'][1] or maxmax<cert['max_gap'][0]: continue
        for transform in ch.aliases:
            if all(a>=l and b<=h for (a,b),(l,h) in zip((affine(f,X) for f in transform),cert['X'])):
                return label
    return None
