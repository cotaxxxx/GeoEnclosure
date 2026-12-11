"""Affine charts, exact relabelling and closed subdivisions in turn units."""
from fractions import Fraction
from interval import CFG,S,exact


def delta(q,p,extra=0):
    return q[0]-p[0]+extra,tuple(a-b for a,b in zip(q[1],p[1]))


def affine(form,X):
    lo=hi=form[0]
    for a,(l,h) in zip(form[1],X):
        if a>0: lo+=a*l; hi+=a*h
        elif a<0: lo+=a*h; hi+=a*l
    return lo,hi


class Chart:
    def __init__(self,name,satellites,gap):
        self.name,self.N,self.gap=name,satellites,gap
        self.n = {'A':self.N-1, 'V':self.N//2-1, 'E':self.N//2, 'O':self.N//2}[name]
        zero=(0,(0,)*self.n)
        basis=[(0,tuple(int(i==j) for i in range(self.n))) for j in range(self.n)]
        mirror=[delta(zero,x,S) for x in reversed(basis)]
        self.pos={'A':[zero,*basis], 'V':[zero,*basis,(S//2,zero[1]),*mirror],
                  'E':[*basis,*mirror], 'O':[zero,*basis,*mirror]}[name]
        if len(self.pos)!=self.N: raise ValueError('wrong chart parity')
        first=int(name!='E')
        self.rows=tuple(range(first,first+self.n))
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
    N=profile['satellites']
    gap=Fraction(profile['gap_turns'])*S
    if gap.denominator!=1: raise ValueError('nonintegral gap')
    return {name:Chart(name,N,int(gap)) for name in ('AO' if N%2 else 'AVE')}


def lift(ch,X):
    return tuple(affine(f,X) for f in ch.aliases[0])


def subset(X,Y):
    return len(X)==len(Y) and all(l<=a<=b<=h for (a,b),(l,h) in zip(X,Y))


def physical(X,ch,whole=False):
    return all(affine(g,X)[0 if whole else 1]>=ch.gap for g in ch.gaps)


def midpoint(X):
    return tuple(exact((lo+hi)//2) for lo,hi in X)


def split(X):
    k=max(range(len(X)),key=lambda i:X[i][1]-X[i][0])
    lo,hi=X[k]; m=(lo+hi)//2
    if m==lo: raise ArithmeticError('fixed grid exhausted')
    return X[:k]+((lo,m),)+X[k+1:],X[:k]+((m,hi),)+X[k+1:]





def contained(ch,X,certs):
    gaps=[affine(g,X) for g in ch.gaps]
    minmax,maxmax=max(p[0] for p in gaps),max(p[1] for p in gaps)
    for label,cert in certs.items():
        if minmax>cert['max_gap'][1] or maxmax<cert['max_gap'][0]: continue
        for transform in ch.aliases:
            if all(a>=l and b<=h for (a,b),(l,h) in zip((affine(f,X) for f in transform),cert['X'])):
                return label
    return None
