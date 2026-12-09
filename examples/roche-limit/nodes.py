"""Legendre isolation and mean weights. mpmath provides initial guesses only."""
from fractions import Fraction as F
import json
from math import comb
from pathlib import Path
N=32
def poly(cs,a,b):
    lo=hi=F(0)
    for c in reversed(cs):
        vs=(lo*a,lo*b,hi*a,hi*b);lo,hi=min(vs)+c,max(vs)+c
    return lo,hi
def generate():
    import mpmath as mp
    mp.mp.dps=75
    guesses,_=mp.gauss_quadrature(N,"legendre")
    cs=[F(0)]*(N+1)
    for j in range(N//2+1):cs[N-2*j]=F((-1)**j*comb(N,j)*comb(2*N-2*j,N),2**N)
    ds=[i*c for i,c in enumerate(cs) if i]
    unit=2**48;rows=[];last=-2
    for g in guesses:
        n=int(mp.floor(g*2**160));a,b=F(n,2**160),F(n+1,2**160)
        assert last<a and poly(cs,a,a)[0]*poly(cs,b,b)[0]<0;last=b
        dl,dh=poly(ds,a,b);assert dl*dh>0
        q=[(1-z*z)*d*d for z in (a,b) for d in (dl,dh)]
        wlo,whi=1/max(q),1/min(q)
        rows.append([(a*unit).__floor__(),(b*unit).__ceil__(),(wlo*unit).__floor__(),(whi*unit).__ceil__()])
    return rows
if __name__=="__main__":
    p=Path(__file__).with_name("nodes.json");s=json.dumps(generate(),separators=(",",":"))+"\n"
    if p.exists():assert p.read_text()==s
    else:p.write_text(s)
