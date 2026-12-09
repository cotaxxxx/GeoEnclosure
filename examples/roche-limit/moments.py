"""Producer: positive Gauss sums with outward binary64 envelopes."""
import json
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
import numpy as np
from arithmetic import V,K,bounds
ROWS=json.loads(Path(__file__).with_name("nodes.json").read_text())
ORD=((0,0),(1,0),(0,1),(2,0),(1,1),(0,2))
def down(x):return np.nextafter(x,-np.inf)
def up(x):return np.nextafter(x,np.inf)
@lru_cache(maxsize=512)
def layout(x):
    todo=[(F(0),F(1),0)];out=[]
    while todo:
        l,r,n=todo.pop();c=(l+r)/2;a=(r-l)/2
        d=1-(1-x)*(c+5*a/4)**2
        if d<(1-(1-x)*r*r)/2:
            if n>=16:raise ValueError("angular depth")
            todo.extend([(c,r,n+1),(l,c,n+1)])
        else:out.append((l,r,d))
    return out
Z=np.array(ROWS,dtype=np.float64)/(2**48)
@lru_cache(maxsize=512)
def design(x):
    cells=layout(x);length=np.array([[float(r-l)] for l,r,d in cells]);left=np.array([[float(l)] for l,r,d in cells])
    # Nodes expressed using positive unit coordinates.
    tl=down(left+down(length*down((1+Z[:,0])/2)))
    th=up(left+up(length*up((1+Z[:,1])/2)))
    zz=(down(tl*tl),up(th*th))
    factor=(down(down(2*zz[0])*down(1-zz[1])),up(up(2*zz[1])*up(1-zz[0])))
    wt=(down(length*Z[:,2]),up(length*Z[:,3]))
    err=[sum((r-l)*8*640/F(4**32)/d**k for l,r,d in cells) for k in range(2,6)]
    return zz,factor,wt,err,len(cells)
def evaluate(x,y,full=True):
    z,fac,wt,err,count=design(F(x.l,K))
    def inv(v):
        # D=1-(1-v)t², reciprocal is positive; clamp real inputs to [0,1].
        low=max(0.,down(float(F(v.l,K))));high=min(1.,up(float(F(v.u,K))))
        dl=down(1-up(up(1-low)*z[1]));dh=up(1-down(down(1-high)*z[0]))
        if (dl<=0).any():raise ValueError("nonpositive numerical denominator")
        return down(1/dh),up(1/dl)
    ax,bx=inv(x);ay,by=inv(y)
    lo=down(down(wt[0]*fac[0])*down(ax*down(np.sqrt(down(ax*ay)))))
    hi=up(up(wt[1]*fac[1])*up(bx*up(np.sqrt(up(bx*by)))))
    lx,hx=down(z[0]*ax),up(z[1]*bx);ly,hy=down(z[0]*ay),up(z[1]*by)
    # A sum of positive doubles with at most n additions has relative
    # rounding bounded by gamma_n; 2*n*2^-52 dominates it in either direction.
    e=2*lo.size*2**-52
    result=[]
    for m in (0,1):
        arr=[]
        for i,j in ORD if full else [(0,0)]:
            l,h=lo,hi
            for _ in range(i):l,h=down(l*lx),up(h*hx)
            for _ in range(j):l,h=down(l*ly),up(h*hy)
            p=up(float(err[m+i+j]))
            a=down(down(np.sum(l)*(1-e))-p);b=up(up(np.sum(h)*(1+e))+p)
            arr.append(bounds(max(0.,float(a)),float(b)))
        result.append(arr)
        lo,hi=down(lo*ay),up(hi*by)
    return result,{"panels":count,"nodes":32*count}
