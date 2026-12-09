"""Closed intervals on the 2^-68 grid, stored as Python integers."""
from fractions import Fraction as F
from math import isqrt
B=68
K=1<<B
def ceildiv(a,b):return -((-a)//b)
def gridlo(x):return (F(x)*K).__floor__()
def gridhi(x):return (F(x)*K).__ceil__()
class V:
    __slots__=("l","u")
    def __init__(self,l,u=None):
        if u is None:self.l,self.u=gridlo(l),gridhi(l)
        else:self.l,self.u=l,u
        if self.l>self.u:raise ValueError("empty interval")
    def __neg__(self):return V(-self.u,-self.l)
    def __add__(self,b):
        b=iv(b);return V(self.l+b.l,self.u+b.u)
    __radd__=__add__
    def __sub__(self,b):return self+-iv(b)
    def __rsub__(self,b):return iv(b)+-self
    def __mul__(self,b):
        b=iv(b);v=[a*c for a in (self.l,self.u) for c in (b.l,b.u)]
        return V(min(v)//K,ceildiv(max(v),K))
    __rmul__=__mul__
    def __truediv__(self,b):
        b=iv(b)
        if b.l<=0<=b.u:raise ValueError("division by interval containing zero")
        return self*V(K*K//b.u,ceildiv(K*K,b.l))
    def __rtruediv__(self,b):return iv(b)/self
    def root(self,n):
        if self.l<0:raise ValueError("negative root")
        def floor(q):
            if n==2:return isqrt(q*K)
            target=q*K*K;lo=0;hi=1<<((target.bit_length()+2)//3)
            while hi-lo>1:
                m=(hi+lo)//2
                if m**3<=target:lo=m
                else:hi=m
            return hi if hi**3==target else lo
        a,b=floor(self.l),floor(self.u)
        return V(a,b+(b**n<self.u*K**(n-1)))
    def clip(self,b):
        b=iv(b);return V(max(self.l,b.l),min(self.u,b.u))
    def pack(self):return [str(F(self.l,K)),str(F(self.u,K))]
    def mid(self):return V((self.l+self.u)//2,(self.l+self.u)//2)
    def sign(self):return 1 if self.l>0 else -1 if self.u<0 else 0
def iv(a):return a if isinstance(a,V) else V(a)
def bounds(l,u):return V(gridlo(l),gridhi(u))
def unpack(p):return bounds(*map(F,p))
