"""Manufactured inputs only. No physical Roche integral is evaluated."""
from fractions import Fraction as F
from unittest.mock import patch
import json
import fields,reader_fields
from arithmetic import V,K,iv,bounds
from pathlib import Path
def mock(x,y,full=True):
    # Manufactured affine integrals, not ellipsoidal coefficients.
    rows=[]
    for m,b in [(0,iv(1)/2),(1,iv(3)/2)]:
        a=1+m-(x+y)/64
        rows.append([a,iv(1)/96,1/(64*b),iv(0),iv(0),iv(0)] if full else [a])
    return rows,{"nodes":0,"panels":0}
def main():
    with patch.object(fields.moments,"evaluate",mock),patch.object(reader_fields.reader_moments,"evaluate",mock):
        for x,h in [(V("1/2"),V(0)),(V("1/3"),V("1/2")),(bounds(F(1,4),F(1,3)),bounds(F(1,4),F(1,2)))]:
            a,_=fields.evaluate(x,h);b,_=reader_fields.evaluate(x,h)
            for k in a:a[k].clip(b[k])
    for n in (2,3):
        for t in (F(0),F(1,11),F(8),F(43)):
            a=iv(t).root(n);assert F(a.l,K)**n<=t<=F(a.u,K)**n
    table=json.loads(Path(__file__).with_name("nodes.json").read_text());N=2**48
    for k in range(12):
        val=V(0)
        for l,u,a,b in table:
            z=bounds(F(l,N),F(u,N));p=V(1)
            for _ in range(k):p=p*z
            val=val+bounds(F(a,N),F(b,N))*p
        val.clip(V(0 if k%2 else F(1,k+1)))
    print("PASS: manufactured derivatives in two coordinates, integer roots, 12 polynomial moments")
if __name__=="__main__":main()
