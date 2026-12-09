"""Independent scalar Gauss integration on half panels with integer endpoints."""
import json
from fractions import Fraction as F
from functools import lru_cache
from math import isqrt
from pathlib import Path
from arithmetic import V,K,ceildiv
DEN=1<<100
RULE=json.loads(Path(__file__).with_name("nodes.json").read_text())
def mul(a,b,upper):return ceildiv(a*b,DEN) if upper else a*b//DEN
def div(a,b,upper):return ceildiv(a*DEN,b) if upper else a*DEN//b
def root(a,upper):
    n=isqrt(a*DEN);return n+(upper and n*n!=a*DEN)
@lru_cache(maxsize=512)
def table(x):
    queue=[(F(0),F(1),0)];nodes=[];err=[F(0)]*4;panels=0
    while queue:
        a,b,depth=queue.pop();mid=(a+b)/2
        lower=lambda l,r:1-(1-x)*((l+r)/2+5*(r-l)/8)**2
        if lower(a,b)<(1-(1-x)*b*b)/2:
            if depth>=16:raise ValueError("reader panel limit")
            queue.extend(((a,mid,depth+1),(mid,b,depth+1)));continue
        for l,r in ((a,mid),(mid,b)):
            panels+=1;d=lower(l,r)
            for n in range(4):err[n]+=F(5120,4**32)*(r-l)/d**(2+n)
            L=int(l*DEN);length=int((r-l)*DEN)
            for zl,zu,wl,wu in RULE:
                # All these products are exact dyadics at 100 bits.
                tl=L+((2**48+zl)*length//2**49);tu=L+((2**48+zu)*length//2**49)
                nodes.append((mul(tl,tl,False),mul(tu,tu,True),wl*length//2**48,wu*length//2**48))
    return nodes,[(e*DEN).__ceil__() for e in err],panels
def evaluate(x,y,full=True):
    ns,err,npanel=table(F(x.l,K));order=[(0,0),(1,0),(0,1),(2,0),(1,1),(0,2)] if full else [(0,0)]
    def sums(upper):
        totals=[[0]*len(order) for _ in range(2)]
        xv=(x.l if upper else x.u)*(DEN//K);yv=(y.l if upper else y.u)*(DEN//K)
        for zl,zh,wl,wh in ns:
            z=zh if upper else zl
            # Upper moment uses lower denominator and upper numerator.
            dx=DEN-mul(DEN-xv,z,upper);dy=DEN-mul(DEN-yv,z,upper)
            prod=mul(dx,dy,not upper);base=div(DEN,root(prod,not upper),upper)
            value=mul(mul(2*z,DEN-(zl if upper else zh),upper),wh if upper else wl,upper)
            value=mul(value,div(base,dx,upper),upper)
            px,py=div(z,dx,upper),div(z,dy,upper)
            for m in (0,1):
                for n,(i,j) in enumerate(order):
                    v=value
                    for _ in range(i):v=mul(v,px,upper)
                    for _ in range(j):v=mul(v,py,upper)
                    totals[m][n]+=v
                value=div(value,dy,upper)
        return totals
    lo,hi=sums(False),sums(True);scale=DEN//K
    return [[V(max(0,lo[m][n]-err[m+i+j])//scale,ceildiv(hi[m][n]+err[m+i+j],scale))
             for n,(i,j) in enumerate(order)] for m in (0,1)],{"panels":npanel,"nodes":len(ns)}
